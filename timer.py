#!/usr/bin/env python3
"""TenMinuteTimer — a perfectly ordinary countdown timer."""

from __future__ import annotations

import json
import mimetypes
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HOST = "127.0.0.1"
PORT = 8765
START_SECONDS = 10 * 60
BASE_DIR = Path(__file__).resolve().parent

_lock = threading.RLock()
_state = {
    "remaining": START_SECONDS,
    "running": False,
    "second_length": 1.0,
    "freeze_until": 0.0,
    "bee_until": 0.0,
    "bee_event_id": 0,
    "bonus_until": 0.0,
    "bonus_event_id": 0,
    "move_event_id": 0,
    "swap_units": False,
}
_next_tick = 0.0


def start() -> None:
    global _next_tick
    with _lock:
        if _state["remaining"] <= 0:
            _state["remaining"] = START_SECONDS
        _state["running"] = True
        _next_tick = time.monotonic() + _state["second_length"]


def pause() -> None:
    with _lock:
        _state["running"] = False


def reset() -> None:
    global _next_tick
    with _lock:
        _state["remaining"] = START_SECONDS
        _state["running"] = False
        _state["freeze_until"] = 0.0
        _state["bee_until"] = 0.0
        _state["bonus_until"] = 0.0
        _state["swap_units"] = False
        _next_tick = 0.0


def roll_events(now: float) -> None:
    """Each listed chance is an independent roll. Yes, the total is 104%."""
    # Ordinary countdown tick: 83% chance.
    if random.random() < 0.83:
        _state["remaining"] -= 1

    # The remaining rolls are independent, so more than one can happen.
    if random.random() < 0.05:
        _state["remaining"] += 1
    if random.random() < 0.01:
        _state["remaining"] += 60
    if random.random() < 0.01:
        _state["remaining"] -= 60
    if random.random() < 0.05:
        _state["freeze_until"] = max(
            _state["freeze_until"], now + 5 * _state["second_length"]
        )
    if random.random() < 0.01:
        _state["remaining"] *= 2
    if random.random() < 0.01:
        _state["remaining"] //= 2
    if random.random() < 0.01:
        _state["bee_until"] = now + _state["second_length"]
        _state["bee_event_id"] += 1
    if random.random() < 0.01:
        _state["swap_units"] = not _state["swap_units"]
    if random.random() < 0.01:
        _state["remaining"] = max(0, ((max(0, _state["remaining"]) + 30) // 60) * 60)
    if random.random() < 0.01:
        _state["move_event_id"] += 1
    if random.random() < 0.01:
        _state["second_length"] = max(0.01, _state["second_length"] / 2)
    if random.random() < 0.01:
        _state["second_length"] *= 2
    if random.random() < 0.01:
        _state["bonus_until"] = now + _state["second_length"]
        _state["bonus_event_id"] += 1

    _state["remaining"] = max(0, _state["remaining"])
    if _state["remaining"] == 0:
        _state["running"] = False


def engine() -> None:
    global _next_tick
    while True:
        now = time.monotonic()
        with _lock:
            if _state["running"] and now >= _next_tick:
                if now < _state["freeze_until"]:
                    # The timer is frozen, but its custom seconds keep passing.
                    _next_tick = now + _state["second_length"]
                else:
                    roll_events(now)
                    _next_tick = now + _state["second_length"]
        time.sleep(0.005)


def snapshot() -> dict:
    now = time.monotonic()
    with _lock:
        return {
            "remaining": _state["remaining"],
            "running": _state["running"],
            "bee_active": now < _state["bee_until"],
            "bee_event_id": _state["bee_event_id"],
            "bonus_active": now < _state["bonus_until"],
            "bonus_event_id": _state["bonus_event_id"],
            "move_event_id": _state["move_event_id"],
            "swap_units": _state["swap_units"],
        }


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path == "/api/state":
            payload = json.dumps(snapshot()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return

        requested = "overlay.html" if self.path in ("/", "/overlay") else self.path.lstrip("/")
        target = (BASE_DIR / requested).resolve()
        if BASE_DIR not in target.parents or not target.is_file():
            self.send_error(404)
            return
        content_type = "text/html; charset=utf-8" if target.suffix == ".html" else (mimetypes.guess_type(target.name)[0] or "application/octet-stream")
        data = target.read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self) -> None:
        actions = {"/api/start": start, "/api/pause": pause, "/api/reset": reset}
        action = actions.get(self.path)
        if action is None:
            self.send_error(404)
            return
        action()
        self.send_response(204)
        self.end_headers()

    def log_message(self, *_args) -> None:
        pass


def console() -> None:
    print("Commands: start, pause, reset, quit")
    while True:
        try:
            command = input("timer> ").strip().lower()
        except EOFError:
            return
        if command == "start":
            start()
        elif command == "pause":
            pause()
        elif command == "reset":
            reset()
        elif command in {"quit", "exit"}:
            return
        elif command:
            print("Unknown command.")


if __name__ == "__main__":
    threading.Thread(target=engine, daemon=True).start()
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Timer overlay: http://{HOST}:{PORT}/")
    print("Add that URL as an OBS Browser Source (1920×1080 recommended).")
    try:
        threading.Thread(target=console, daemon=True).start()
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
