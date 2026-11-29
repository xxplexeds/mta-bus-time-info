"""Volatile, single-process RPC companion pairing and command queue.

All records intentionally live only in memory. A Render process restart clears
pairings and queued commands; companions must pair again.
"""
import re
import threading
from typing import Any

_lock = threading.RLock()
_clients: dict[str, dict[str, Any]] = {}


def register(code: str) -> bool:
    code = str(code or "").strip().lower()
    if not re.fullmatch(r"[a-f0-9]{24}", code):
        return False
    with _lock:
        _clients[code] = {"user_id": None, "command": None}
    return True


def pair(code: str, user_id: int) -> bool:
    code = str(code or "").strip().lower()
    with _lock:
        client = _clients.get(code)
        if client is None:
            return False
        # One companion code can belong to one Discord account only.
        client["user_id"] = int(user_id)
        client["command"] = {"action": "paired"}
        return True


def enqueue(user_id: int, command: dict[str, Any]) -> int:
    queued = 0
    with _lock:
        for client in _clients.values():
            if client.get("user_id") == int(user_id):
                client["command"] = dict(command)
                queued += 1
    return queued


def poll(code: str) -> dict[str, Any] | None:
    code = str(code or "").strip().lower()
    with _lock:
        client = _clients.get(code)
        if client is None:
            return None
        command = client.get("command")
        client["command"] = None
        return {"paired": client.get("user_id") is not None, "command": command}


def reset() -> None:
    """Test helper; production restarts naturally reset this module state."""
    with _lock:
        _clients.clear()
