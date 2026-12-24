# TenMinuteTimer

This is simply a ten-minute timer. There is nothing strange going on.

## Running it

1. Install Python 3.10 or newer.
2. Run `python timer.py`.
3. In OBS, add a **Browser Source** with this URL: `http://127.0.0.1:8765/`.
4. Set the Browser Source dimensions to your stream canvas (for example, 1920 × 1080).
5. Use the terminal commands `start`, `pause`, and `reset` to control the timer.

The overlay itself displays only the timer, except when something unusual happens.

## Optional bee assets

Place these files in an `assets` folder:

- `assets/bee.png` — the full-screen bee image.
- `assets/bee.wav` — the buzzing sound.

The event chances are intentionally independent and are kept exactly as specified, even though they add up to 104%. Multiple events can happen on the same custom-second roll.

## Current implementation

The first version includes the countdown, custom-second timing, independent random event rolls, unit swapping, the bee overlay, bonus mode, and random on-canvas timer repositioning. OBS source-level repositioning and further polish can come next.
