from __future__ import annotations

import json
import logging
import os
import random
import re
import secrets
import sys
import time
from pathlib import Path
from typing import Any

import requests
from pypresence import Presence
from pypresence.exceptions import DiscordNotFound, PipeClosed, PyPresenceException

ROOT = Path(__file__).resolve().parent
if getattr(sys, "frozen", False):
    CONFIG_DIR = Path(os.environ.get("APPDATA", Path.home())) / "MtaBusRpc"
else:
    CONFIG_DIR = ROOT
CONFIG_PATH = CONFIG_DIR / "config.json"
DEFAULT_CONFIG = {
    "discord_app_id": "1550983619089006752",
    "api_base_url": "https://mta-bus-time-info.onrender.com",
}
POLL_SECONDS = 25
COMMAND_POLL_SECONDS = 5
LOG = logging.getLogger("mta-rpc")


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(json.dumps(DEFAULT_CONFIG, indent=2) + "\n", encoding="utf-8")
        LOG.info("Created default configuration at %s", CONFIG_PATH)
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    for key in ("discord_app_id", "api_base_url"):
        if not str(config.get(key, "")).strip():
            raise ValueError(f"config.json is missing '{key}'.")
    config["discord_app_id"] = str(config["discord_app_id"]).strip()
    config["api_base_url"] = str(config["api_base_url"]).rstrip("/")
    return config


def asset_key(route: str) -> str:
    return re.sub(r"[^a-z0-9]", "", route.lower())


def post_json(url: str, payload: dict[str, Any], timeout: int = 12) -> dict[str, Any]:
    response = requests.post(url, json=payload, timeout=timeout)
    response.raise_for_status()
    result = response.json()
    if not isinstance(result, dict):
        raise ValueError("The RPC service returned an unexpected response.")
    return result


def fetch_route(api_base_url: str, route: str) -> dict[str, Any]:
    response = requests.get(f"{api_base_url}/api/bus/{route}", timeout=20,
                            headers={"User-Agent": "MTA-Bus-Time-Discord-RPC/1.0"})
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("The MTA API returned an unexpected response.")
    return payload


def fetch_patterns(api_base_url: str, route: str) -> list[dict[str, Any]]:
    response = requests.get(f"{api_base_url}/api/route-stops/{route}", timeout=35)
    response.raise_for_status()
    payload = response.json()
    patterns = payload.get("patterns", [])
    return patterns if isinstance(patterns, list) else []


def vehicle_number(vehicle: dict[str, Any]) -> str | None:
    match = re.search(r"(\d+)$", str(vehicle.get("vehicle") or ""))
    return match.group(1) if match else None


def find_vehicle(payload: dict[str, Any], number: int | str | None) -> dict[str, Any] | None:
    vehicles = payload.get("vehicles")
    if not isinstance(vehicles, list):
        return None
    for vehicle in vehicles:
        if isinstance(vehicle, dict) and vehicle_number(vehicle) == str(number):
            return vehicle
    return None


def build_presence(route: str, vehicle: dict[str, Any] | None,
                   last_stop: str | None = None, progress: str | None = None,
                   started: float | None = None) -> dict[str, Any]:
    image = asset_key(route)
    if not vehicle:
        parts = ["Waiting for selected bus"]
        if last_stop:
            parts.append(f"Current Stop: {last_stop}")
        if progress:
            parts.append(progress)
        presence = {"details": f"Checking {route} bus service", "state": " • ".join(parts)[:128],
                    "large_image": image, "large_text": f"MTA {route}"[:128]}
    else:
        destination = str(vehicle.get("destination") or "Destination unavailable")
        stop = str(vehicle.get("stop") or "").strip()
        if not stop or stop.lower() in {"location unavailable", "unknown"}:
            stop = last_stop or ""
        number = vehicle_number(vehicle)
        status = str(vehicle.get("status") or vehicle.get("proximity") or "In service")
        parts = [f"Bus {number}"] if number else []
        if stop:
            parts.append(f"Current Stop: {stop}")
        if progress:
            parts.append(progress)
        state = " • ".join(parts) or status
        if status and len(state) + len(status) + 3 <= 128:
            state = f"{state} • {status}" if state else status
        presence = {"details": f"MTA {route} • {destination}"[:128], "state": state[:128],
                    "large_image": image, "large_text": f"MTA {route}"[:128]}
    if started is not None:
        presence["start"] = int(started)
    return presence


def progress_text(stops: list[str], index: int | None) -> str | None:
    if not stops or index is None or len(stops) < 2 or not 0 <= index < len(stops):
        return None
    completion = round(index / (len(stops) - 1) * 100)
    remaining = max(len(stops) - index - 1, 0)
    return f"{completion}% complete · {remaining} stops left"


def stop_index(patterns: list[dict[str, Any]], vehicle: dict[str, Any]) -> tuple[list[str], int | None]:
    stop = str(vehicle.get("stop") or "").strip().lower()
    destination = str(vehicle.get("destination") or "").strip().lower()
    stop_id = str(vehicle.get("stop_id") or "").strip()
    direction = str(vehicle.get("direction_ref") or "")
    candidates = []
    for pattern in patterns:
        ids = pattern.get("stop_ids") or []
        names = pattern.get("stops") or []
        index = ids.index(stop_id) if stop_id and stop_id in ids else None
        if index is None and stop:
            index = next((i for i, name in enumerate(names)
                          if str(name).strip().lower() == stop
                          or str(name).strip().lower() in stop
                          or stop in str(name).strip().lower()), None)
        if index is None:
            continue
        headsign = str(pattern.get("headsign") or "").lower()
        score = 2 if destination and (destination in headsign or headsign in destination) else 0
        if direction and str(pattern.get("direction_id") or "") == direction:
            score += 1
        candidates.append((score, names, index))
    if not candidates:
        return [], None
    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1], candidates[0][2]


def register_companion(api_base_url: str) -> str:
    code = secrets.token_hex(12)
    attempt = 0
    while True:
        try:
            post_json(f"{api_base_url}/rpc/register", {"code": code})
            LOG.warning("Temporary pairing code: %s (enter it with /rpc-pair in Discord)", code)
            return code
        except requests.RequestException as exc:
            response = getattr(exc, "response", None)
            status = getattr(response, "status_code", None)
            if status is not None and status < 500 and status != 429:
                raise
            delay = min(5 * (2 ** min(attempt, 4)), 60)
            attempt += 1
            LOG.warning("Could not register with the RPC service (%s). Retrying in %ss.", exc, delay)
            time.sleep(delay)


def poll_command(api_base_url: str, code: str) -> dict[str, Any]:
    return post_json(f"{api_base_url}/rpc/poll", {"code": code})


def apply_command(command: dict[str, Any], state: dict[str, Any]) -> None:
    action = command.get("action")
    if action == "track":
        state["route"] = str(command.get("route") or "").upper()
        state["bus_number"] = str(command.get("bus_number") or "")
        state["last_stop"] = None
        state["last_progress"] = None
        state["started"] = time.time()
        state["last_terminal_bus"] = None
        LOG.info("Now tracking fleet #%s on %s", state["bus_number"], state["route"])
    elif action == "stop":
        state["route"] = None
        state["bus_number"] = None
        state["last_stop"] = None
        state["last_progress"] = None
        state["random_bus_enabled"] = False
        state["started"] = None
        LOG.info("RPC tracking stopped by Discord command.")
    elif action == "set_random_bus":
        state["random_bus_enabled"] = bool(command.get("enabled"))
        LOG.info("Automatic same-route bus switching %s",
                 "enabled" if state["random_bus_enabled"] else "disabled")


def run() -> None:
    config = load_config()
    app_id, api_base_url = config["discord_app_id"], config["api_base_url"]
    rpc: Presence | None = None
    state: dict[str, Any] = {
        "route": None, "bus_number": None, "last_stop": None, "last_progress": None,
        "random_bus_enabled": False, "started": None, "last_terminal_bus": None,
    }
    pairing_code = register_companion(api_base_url)
    next_command_poll = 0.0
    next_bus_refresh = 0.0
    route_payload: dict[str, Any] | None = None
    patterns: list[dict[str, Any]] = []

    LOG.info("Keep Discord desktop open and signed in while this companion runs.")
    while True:
        now = time.monotonic()
        try:
            if now >= next_command_poll:
                try:
                    result = poll_command(api_base_url, pairing_code)
                    command = result.get("command")
                    if isinstance(command, dict):
                        apply_command(command, state)
                        route_payload, patterns = None, []
                        next_bus_refresh = 0
                    next_command_poll = now + COMMAND_POLL_SECONDS
                except requests.HTTPError as exc:
                    if exc.response is not None and exc.response.status_code == 404:
                        LOG.warning("The Render session reset. Registering a fresh pairing code.")
                        pairing_code = register_companion(api_base_url)
                        state.update({"route": None, "bus_number": None, "last_stop": None, "last_progress": None, "random_bus_enabled": False, "started": None, "last_terminal_bus": None})
                        if rpc is not None:
                            try:
                                rpc.clear()
                                rpc.close()
                            except Exception:
                                pass
                            rpc = None
                        route_payload, patterns = None, []
                        next_bus_refresh = 0
                    else:
                        raise

            if state["route"] and now >= next_bus_refresh:
                route_payload = fetch_route(api_base_url, state["route"])
                next_bus_refresh = now + POLL_SECONDS
                if not patterns:
                    try:
                        patterns = fetch_patterns(api_base_url, state["route"])
                    except requests.RequestException as exc:
                        LOG.warning("Could not refresh route stop patterns: %s", exc)

                vehicle = find_vehicle(route_payload, state["bus_number"])
                names, index = ([], None)
                if vehicle:
                    observed = str(vehicle.get("stop") or "").strip()
                    if observed and observed.lower() not in {"location unavailable", "unknown"}:
                        state["last_stop"] = observed
                    names, index = stop_index(patterns, vehicle)
                    if (state["random_bus_enabled"] and names and index is not None
                            and index >= len(names) - 1
                            and state["last_terminal_bus"] != state["bus_number"]):
                        candidates = [v for v in route_payload.get("vehicles", [])
                                      if isinstance(v, dict) and vehicle_number(v)
                                      and vehicle_number(v) != str(state["bus_number"])]
                        if candidates:
                            previous_bus = str(state["bus_number"])
                            chosen = random.choice(candidates)  # either direction is allowed
                            state["last_terminal_bus"] = previous_bus
                            state["bus_number"] = vehicle_number(chosen)
                            vehicle = chosen
                            observed = str(vehicle.get("stop") or "").strip()
                            state["last_stop"] = observed or None
                            names, index = stop_index(patterns, vehicle)
                            LOG.info("Reached terminal; switched to fleet #%s on the same route %s.",
                                     state["bus_number"], state["route"])
                    current_progress = progress_text(names, index)
                    if current_progress:
                        state["last_progress"] = current_progress
                if rpc is None:
                    rpc = Presence(app_id)
                    rpc.connect()
                rpc.update(**build_presence(state["route"], vehicle, state["last_stop"],
                                             state["last_progress"], state["started"]))
            elif not state["route"] and rpc is not None:
                rpc.clear()
                rpc.close()
                rpc = None

        except (DiscordNotFound, PipeClosed, PyPresenceException, OSError) as exc:
            LOG.warning("Discord RPC is unavailable: %s", exc)
            if rpc is not None:
                try:
                    rpc.close()
                except Exception:
                    pass
            rpc = None
        except requests.RequestException as exc:
            LOG.warning("Could not reach the MTA/RPC service: %s", exc)
        except (ValueError, KeyError, TypeError) as exc:
            LOG.exception("Invalid MTA/RPC response: %s", exc)

        try:
            time.sleep(1)
        except KeyboardInterrupt:
            break

    if rpc is not None:
        try:
            rpc.clear()
            rpc.close()
        except Exception:
            pass
    LOG.info("MTA Discord RPC stopped.")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO,
                        format="%(asctime)s [%(levelname)s] %(message)s",
                        stream=sys.stdout)
    try:
        run()
    except KeyboardInterrupt:
        pass
    except Exception:
        LOG.exception("The companion could not start.")
        raise
