# TenMinuteTimer

A simple countdown timer.

## Requirements

- Python 3.10 or newer
- OBS Studio with WebSocket server enabled

Install the Python dependencies:

```bash
python -m pip install -r requirements.txt
```

## OBS setup

Add these sources to the scene you want to use:

- **Timer** — Browser Source, URL: `http://127.0.0.1:8765/`
- **Bee** — Image Source, using `bee.png`
- **Bee Audio** — Media Source, using `bee.flac`
- **Bonus** — Text source, containing `BONUS MODE ACTIVATED`

Keep the Bee, Bee Audio, and Bonus sources hidden initially. The timer source should be visible.

Enable the OBS WebSocket server in **Tools → WebSocket Server Settings**. The default connection is `127.0.0.1:4455`. If you use a password, set the `OBS_PASSWORD` environment variable before starting the timer.

## Usage

Run:

```bash
python timer.py
```

Control the timer from the terminal with `start`, `pause`, and `reset`.
