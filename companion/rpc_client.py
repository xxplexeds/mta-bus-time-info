from __future__ import annotations

import json
import logging
import os
import re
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
    "route": "Q44",
}
POLL_SECONDS = 25
LOG = logging.getLogger("mta-rpc")


def load_config() -> dict[str, Any]:
    if not CONFIG_PATH.exists():
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(DEFAULT_CONFIG, indent=2) + "\n",
            encoding="utf-8",
        )
        LOG.info("Created default configuration at %s", CONFIG_PATH)
    config = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    for key in ("discord_app_id", "api_base_url", "route"):
        if not str(config.get(key, "")).strip():
            raise ValueError(f"config.json is missing '{key}'.")
    config["discord_app_id"] = str(config["discord_app_id"]).strip()
    config["api_base_url"] = str(config["api_base_url"]).rstrip("/")
    config["route"] = str(config["route"]).strip().upper()
    if not re.fullmatch(r"[A-Z0-9]{1,8}", config["route"]):
        raise ValueError("route must be an MTA route such as Q44 or BXM1.")
    return config


def asset_key(route: str) -> str:
    """Q44+ -> q44, BxM1 -> bxm1; matches the uploaded Discord asset keys."""
    return re.sub(r"[^a-z0-9]", "", route.lower())


def fetch_route(api_base_url: str, route: str) -> dict[str, Any]:
    response = requests.get(
        f"{api_base_url}/api/bus/{route}",
        timeout=20,
        headers={"User-Agent": "MTA-Bus-Time-Discord-RPC/1.0"},
    )
    response.raise_for_status()
    payload = response.json()
    if not isinstance(payload, dict):
        raise ValueError("The MTA API returned an unexpected response.")
    return payload


def first_vehicle(payload: dict[str, Any]) -> dict[str, Any] | None:
    vehicles = payload.get("vehicles")
    if not isinstance(vehicles, list):
        return None
    for vehicle in vehicles:
        if isinstance(vehicle, dict):
            return vehicle
    return None


def vehicle_number(vehicle: dict[str, Any]) -> str | None:
    raw = str(vehicle.get("vehicle") or "")
    match = re.search(r"(\d+)$", raw)
    return match.group(1) if match else None


def build_presence(
    route: str,
    payload: dict[str, Any],
    last_stop: str | None = None,
) -> dict[str, Any]:
    vehicle = first_vehicle(payload)
    image = asset_key(route)
    if not vehicle:
        state = "No live buses detected"
        if last_stop:
            state += f" • Current Stop: {last_stop}"
        return {
            "details": f"Checking {route} bus service",
            "state": state[:128],
            "large_image": image,
            "large_text": f"MTA {route}",
        }

    destination = str(vehicle.get("destination") or "Destination unavailable")
    stop = str(vehicle.get("stop") or "").strip()
    if not stop or stop.lower() in {"location unavailable", "unknown"}:
        stop = last_stop or ""
    status = str(vehicle.get("status") or vehicle.get("proximity") or "In service")
    number = vehicle_number(vehicle)

    details = f"MTA {route} • {destination}"
    state_parts = []
    if number:
        state_parts.append(f"Bus {number}")
    if stop:
        state_parts.append(f"Current Stop: {stop}"[:100])
    state = " • ".join(state_parts)
    if status and len(state) + len(status) + 3 <= 128:
        state = f"{state} • {status}" if state else status

    return {
        "details": details[:128],
        "state": state[:128],
        "large_image": image,
        "large_text": f"MTA {route}"[:128],
    }


def connect_rpc(app_id: str) -> Presence:
    rpc = Presence(app_id)
    rpc.connect()
    return rpc


def run() -> None:
    config = load_config()
    route = config["route"]
    app_id = config["discord_app_id"]
    api_base_url = config["api_base_url"]
    rpc: Presence | None = None
    last_stop: str | None = None

    LOG.info("Starting MTA Discord RPC for route %s", route)
    LOG.info("Polling %s every %s seconds", api_base_url, POLL_SECONDS)
    LOG.info("Keep the Discord desktop app open while this companion runs.")

    while True:
        try:
            if rpc is None:
                rpc = connect_rpc(app_id)
                LOG.info("Connected to Discord Rich Presence.")

            payload = fetch_route(api_base_url, route)
            vehicle = first_vehicle(payload)
            if vehicle:
                observed_stop = str(vehicle.get("stop") or "").strip()
                if observed_stop and observed_stop.lower() not in {"location unavailable", "unknown"}:
                    last_stop = observed_stop

            presence = build_presence(route, payload, last_stop=last_stop)
            rpc.update(**presence)
            LOG.info("Presence refreshed for %s.", route)

        except (DiscordNotFound, PipeClosed, PyPresenceException, OSError) as exc:
            LOG.warning("Discord RPC is unavailable: %s", exc)
            if rpc is not None:
                try:
                    rpc.close()
                except Exception:
                    pass
            rpc = None
        except requests.RequestException as exc:
            LOG.warning("Could not reach the MTA API: %s", exc)
        except (ValueError, KeyError, TypeError) as exc:
            LOG.exception("Invalid MTA API response or configuration: %s", exc)

        try:
            time.sleep(POLL_SECONDS)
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
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(message)s",
        stream=sys.stdout,
    )
    try:
        run()
    except KeyboardInterrupt:
        pass
    except Exception:
        LOG.exception("The companion could not start.")
        raise
