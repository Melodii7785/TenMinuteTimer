# TenMinuteTimer

A simple countdown timer. Very normal. Very timer.

## Requirements

- Python 3.10 or newer
- OBS Studio

Install the Python dependencies:

```bash
python -m pip install -r requirements.txt
```

## Usage

Run the application:

```bash
python timer.py
```

Add a Browser Source in OBS and set its URL to:

```
http://127.0.0.1:8765/
```

Set the source dimensions to match your canvas.

The timer can be controlled from the terminal with:

- `start`
- `pause`
- `reset`

## OBS display integration

The local display integration uses OBS's built-in WebSocket interface to keep the timer components in sync and correctly functioning.

Enable the WebSocket server in **Tools → WebSocket Server Settings**. The default connection is `127.0.0.1:4455`. If a password is configured, provide it through the `OBS_PASSWORD` environment variable before starting the application.

Add the following supporting sources to the same OBS scene:

- **Timer** — Browser Source pointing to the local URL above.
- **Bee** — Image Source using `bee.png`.
- **Bee Audio** — Media Source using `bee.flac`.
- **Bonus** — Text source containing `BONUS MODE ACTIVATED`.

Keep the supporting media and text sources hidden initially. The Timer source should remain visible.

The source names can be changed with the `OBS_TIMER_SOURCE`, `OBS_BEE_SOURCE`, `OBS_BEE_AUDIO_SOURCE`, and `OBS_BONUS_SOURCE` environment variables.

This is very normal stuff. It is critical *normal*
timer stuff. Do not fear the chance of this being a weird timer. Why would we do that?

Why would I deceive you?