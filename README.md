# Jarvis — Phase 2

A free, 100% local personal assistant for Windows. Typed or phone
voice commands (Bangla / English / Banglish) control the PC.
Speech-to-text (faster-whisper, CPU) and voice replies (Windows SAPI)
run on the PC itself. No cloud AI, no API keys, no telemetry.

## Run

```bash
pip install -r requirements.txt   # one time, voice only
python jarvis.py
```

Then open http://127.0.0.1:8765 — by default the server binds to
localhost only. Phone voice mode (home WiFi + HTTPS + PIN) is
opt-in via `config.json` → `lan`; see `NOTE.txt` (Bangla) for the
full mkcert/PIN setup. LAN mode refuses to start with a default PIN.

## Safety levels

- **Green** — runs directly (open app/site, volume, screenshot, notes…)
- **Yellow** — asks for confirmation in the UI first (shutdown, restart,
  sleep, close app, allowlisted terminal commands)
- **Red** — always blocked (permanent delete, format, password/OTP,
  payment, registry/system changes)

Emergency stop pauses all commands (and stops speaking) until
`resume`. Every command, level, result and confirmation is logged to
local SQLite (`data/jarvis.db`). Voice audio temp files are deleted
immediately after transcription.

## Layout

- `jarvis.py` — HTTP server, LAN/PIN/HTTPS, voice endpoint
- `core.py` — command parser, safety levels, confirmation, voice flow
- `voice.py` — faster-whisper transcription + SAPI voice reply
- `actions.py` — Windows PC actions, dry-run support
- `storage.py` — SQLite notes + command log
- `ui.html` — dark Jarvis UI with push-to-talk mic, no external resources
- `config.json` — apps, websites, folders, port, voice/tts/lan settings
- `NOTE.txt` — Bangla setup + first voice test checklist

## Test

```bash
python -m unittest discover -s tests -v
```

Tests run dry-run/mocked: nothing is opened, locked, shut down, or
transcribed with a real model.
