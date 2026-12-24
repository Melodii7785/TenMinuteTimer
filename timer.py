#!/usr/bin/env python3
"""TenMinuteTimer — a perfectly ordinary countdown timer."""

from __future__ import annotations

import json
import os
import random
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import obsws_python as obs

HOST = "127.0.0.1"
PORT = 8765
START_SECONDS = 10 * 60
BASE_DIR = Path(__file__).resolve().parent

OBS_HOST = os.getenv("OBS_HOST", "127.0.0.1")
OBS_PORT = int(os.getenv("OBS_PORT", "4455"))
OBS_PASSWORD = os.getenv("OBS_PASSWORD", "")
TIMER_SOURCE = os.getenv("OBS_TIMER_SOURCE", "Timer")
BEE_SOURCE = os.getenv("OBS_BEE_SOURCE", "Bee")
BEE_AUDIO_SOURCE = os.getenv("OBS_BEE_AUDIO_SOURCE", "Bee Audio")
BONUS_SOURCE = os.getenv("OBS_BONUS_SOURCE", "Bonus")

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
    if random.random() < 0.83:
        _state["remaining"] -= 1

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
        _state["remaining"] = max(
            0, ((max(0, _state["remaining"]) + 30) // 60) * 60
        )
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
                    _next_tick = now + _state["second_length"]
                else:
                    roll_events(now)
                    _next_tick = now + _state["second_length"]
        time.sleep(0.005)


def snapshot() -> dict:
    with _lock:
        return {
            "remaining": _state["remaining"],
            "swap_units": _state["swap_units"],
        }


class ObsController:
    def __init__(self) -> None:
        self.client = None
        self.scene_name = ""
        self.items: dict[str, int] = {}
        self.video_width = 1920
        self.video_height = 1080
        self.timer_transform: dict | None = None

    def connect(self) -> None:
        self.client = obs.ReqClient(
            host=OBS_HOST, port=OBS_PORT, password=OBS_PASSWORD, timeout=3
        )
        self.refresh_scene()
        print(f"Connected to OBS scene: {self.scene_name}")

    def refresh_scene(self) -> None:
        current = self.client.get_current_program_scene()
        scene = current.current_program_scene_name
        if scene == self.scene_name:
            return

        self.scene_name = scene
        self.items.clear()
        for key, source_name in (
            ("timer", TIMER_SOURCE),
            ("bee", BEE_SOURCE),
            ("audio", BEE_AUDIO_SOURCE),
            ("bonus", BONUS_SOURCE),
        ):
            try:
                result = self.client.get_scene_item_id(scene, source_name)
                self.items[key] = result.scene_item_id
            except Exception:
                print(f'OBS source "{source_name}" was not found in "{scene}".')

        try:
            video = self.client.get_video_settings()
            self.video_width = video.base_width
            self.video_height = video.base_height
        except Exception:
            self.video_width, self.video_height = 1920, 1080

        self.timer_transform = None
        if "timer" in self.items:
            try:
                result = self.client.get_scene_item_transform(
                    scene, self.items["timer"]
                )
                self.timer_transform = dict(result.scene_item_transform)
            except Exception:
                pass

        self.set_visible("bee", False)
        self.set_visible("bonus", False)
        self.stop_bee_audio()

    def set_visible(self, key: str, visible: bool) -> None:
        item_id = self.items.get(key)
        if item_id is not None:
            self.client.set_scene_item_enabled(self.scene_name, item_id, visible)

    def restart_bee_audio(self) -> None:
        self.set_visible("audio", True)
        self.client.send(
            "TriggerMediaInputAction",
            {
                "inputName": BEE_AUDIO_SOURCE,
                "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_RESTART",
            },
        )

    def stop_bee_audio(self) -> None:
        try:
            self.client.send(
                "TriggerMediaInputAction",
                {
                    "inputName": BEE_AUDIO_SOURCE,
                    "mediaAction": "OBS_WEBSOCKET_MEDIA_INPUT_ACTION_STOP",
                },
            )
        except Exception:
            pass
        try:
            self.set_visible("audio", False)
        except Exception:
            pass

    def move_timer(self) -> None:
        if self.timer_transform is None or "timer" not in self.items:
            return
        transform = dict(self.timer_transform)
        transform["positionX"] = random.uniform(
            80, max(81, self.video_width - 500)
        )
        transform["positionY"] = random.uniform(
            80, max(81, self.video_height - 160)
        )
        self.client.set_scene_item_transform(
            self.scene_name, self.items["timer"], transform
        )

    def close(self) -> None:
        if self.client is not None:
            try:
                self.stop_bee_audio()
            except Exception:
                pass
            try:
                self.client.disconnect()
            except Exception:
                pass


def obs_events() -> None:
    controller = ObsController()
    connected = False
    bee_event_seen = 0
    bonus_event_seen = 0
    bee_was_active = False
    bonus_was_active = False
    move_event_seen = 0
    next_scene_check = 0.0
    retry_at = 0.0

    while True:
        now = time.monotonic()
        with _lock:
            bee_active = now < _state["bee_until"]
            bonus_active = now < _state["bonus_until"]
            bee_event_id = _state["bee_event_id"]
            bonus_event_id = _state["bonus_event_id"]
            move_event_id = _state["move_event_id"]

        if not connected and now >= retry_at:
            try:
                controller.connect()
                connected = True
                bee_was_active = False
                bonus_was_active = False
            except Exception as error:
                print(f"OBS connection unavailable: {error}")
                controller.close()
                controller = ObsController()
                retry_at = now + 5

        if connected:
            try:
                if now >= next_scene_check:
                    controller.refresh_scene()
                    next_scene_check = now + 1

                if bee_event_id != bee_event_seen:
                    bee_event_seen = bee_event_id
                    controller.set_visible("bee", True)
                    controller.restart_bee_audio()
                    bee_was_active = True
                if bee_was_active and not bee_active:
                    controller.set_visible("bee", False)
                    controller.stop_bee_audio()
                    bee_was_active = False

                if bonus_event_id != bonus_event_seen:
                    bonus_event_seen = bonus_event_id
                    controller.set_visible("bonus", True)
                    bonus_was_active = True
                if bonus_was_active and not bonus_active:
                    controller.set_visible("bonus", False)
                    bonus_was_active = False

                if move_event_id != move_event_seen:
                    move_event_seen = move_event_id
                    controller.move_timer()
            except Exception as error:
                print(f"OBS connection lost: {error}")
                controller.close()
                controller = ObsController()
                connected = False
                retry_at = time.monotonic() + 5

        time.sleep(0.02)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/api/state":
            self.send_error(404)
            return
        payload = json.dumps(snapshot()).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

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
    threading.Thread(target=obs_events, daemon=True).start()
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
