# Jarvis — Phase 4 + 5

A free, 100% local personal assistant for Windows. Typed or phone
voice commands (Bangla / English / Banglish) control the PC, and
general questions are answered by a small local AI brain.
Speech-to-text (faster-whisper, CPU), voice replies (Windows SAPI,
or the phone's local Bengali voice) and the brain (Ollama +
`qwen2.5:3b`, CPU) all run on the PC/phone itself.
No cloud AI, no API keys, no telemetry.

## Run

```bash
pip install -r requirements.txt   # one time, voice only
winget install Ollama.Ollama      # one time, AI brain
ollama pull qwen2.5:3b            # one time, ~2 GB model download
python jarvis.py
```

Then open http://127.0.0.1:8765 — by default the server binds to
localhost only. Phone voice mode (home WiFi + HTTPS + PIN) is
opt-in via `config.json` → `lan`; see `NOTE.txt` (Bangla) for the
full mkcert/PIN setup. LAN mode refuses to start with a default PIN.

## Phase 4 — PC work

Known commands run instantly without the AI:

- Projects (`config.json` → `projects`, defaults under `G:\PH\Test`):
  `niconhub project kholo` (VS Code), `niconhub folder kholo`
  (Explorer), `niconhub run koro` (dev server in a new terminal,
  yellow/confirm). Missing folder → Bangla error with the path.
- Folders: `downloads kholo`, `documents kholo`, `desktop kholo`,
  `pictures/videos/music kholo`, `g drive kholo`.
- Volume: `volume 50 koro`, `volume koto ache` (Core Audio via
  ctypes, media-key fallback), plus the old baraw/komaw/mute.
- Reminders (SQLite, survive restart, background checker every 20s,
  spoken on the PC + logged): `10 minute por mone koriye dao <text>`,
  `1 ghonta por reminder dao <text>`, `kal sokal 9 tay reminder dao
  <text>`, `reminder dekhao`, `reminder batil koro`.
- Shutdown timer: `30 minute por pc off koro` (yellow),
  `shutdown batil koro`.
- Routine (`config.json` → `routine`): `kaj suru koro` opens the
  configured apps+sites; `kaj sesh` closes the configured apps
  (yellow).
- Clipboard: `clipboard e ki ache`, `clipboard e rakho <text>`
  (text travels via environment variable; clipboard content is
  never written to the log).
- PC status: `ram koto free`, `disk e jayga koto` (RAM, C/G disk,
  top RAM processes).
- After `file khujo <name>`: `prothom file ta kholo` opens the
  first result (secret-file blocklist still applies).

Anything else goes to the local brain, which only answers — it
never executes PC actions. `brain test` checks Ollama and the
model; `ai bondho` / `ai chalu` toggles the brain.

## Phase 5 — polish + remote prep

- Auto-start: `python scripts/setup_autostart.py` (per-user Startup
  launcher, pythonw, no admin; `--remove` / `--status` too).
- Tray icon: `config.json` → `tray.enabled: true` (stdlib ctypes
  `Shell_NotifyIcon`, menu Open/Stop/Resume/Exit; guarded — failure
  never breaks Jarvis). Off by default.
- Backup: `backup nao` copies `config.json` + `data/jarvis.db` +
  `certs/` to `~/Documents/JarvisBackup/<date>/` on this PC only.
  It contains the PIN and certificate key — never share/upload it.
- Phone Bengali voice: when a command comes from the phone and the
  phone has a **local** Bengali `speechSynthesis` voice, the reply
  returns as `speak_text` and the phone speaks real Bangla; the PC
  speaker stays quiet. Network/cloud voices are never used (reply
  text must not leave the phone); without a local bn voice the PC
  SAPI voice answers as before. `config.json` → `tts.phone_voice`.
- Remote access (guide in `NOTE.txt`): Tailscale private tunnel for
  the Jarvis panel (existing PIN; re-issue the mkcert cert with the
  Tailscale IP/hostname so phone mic HTTPS keeps working) and
  RustDesk direct-IP over Tailscale for the full desktop. No port
  forwarding, ever. `/api/status` reports `lan_ip`/`tailscale_ip`
  hints when detectable.

## Safety levels

- **Green** — runs directly (open app/site/project/folder, volume,
  screenshot, notes, reminders, backup…)
- **Yellow** — asks for confirmation in the UI first (shutdown,
  restart, sleep, shutdown timer, close app, routine end, project
  dev server, allowlisted terminal commands)
- **Red** — always blocked (permanent delete, format, password/OTP,
  payment/bank/bKash, registry/system changes)

Emergency stop pauses all commands (and stops speaking) until
`resume`. Every command, level, result and confirmation is logged
to local SQLite (`data/jarvis.db`); clipboard content is redacted
from the log. Voice audio temp files are deleted immediately after
transcription. User text reaches PowerShell only via environment
variables, and every subprocess uses argv lists (no `shell=True`).

## Layout

- `jarvis.py` — HTTP server, LAN/PIN/HTTPS, voice endpoint, config defaults
- `core.py` — command parser, safety levels, confirmation, reminders, voice flow
- `brain.py` — local AI brain via Ollama (answers only, never acts)
- `voice.py` — faster-whisper transcription + SAPI voice reply
- `actions.py` — Windows PC actions, dry-run support
- `storage.py` — SQLite notes + reminders + command log
- `tray.py` — optional tray icon (ctypes, guarded, off by default)
- `scripts/setup_autostart.py` — per-user auto-start launcher setup
- `ui.html` — dark Jarvis UI with push-to-talk mic + phone Bangla voice
- `config.json` — apps, websites, projects, routine, folders, port,
  voice/tts/lan/ai/tray/backup settings (local only, gitignored;
  copy `config.example.json` on a fresh clone)
- `NOTE.txt` — Bangla setup, commands, remote-access guide, troubleshooting

## Test

```bash
python -m unittest discover -s tests
```

Dry-run/mocked only: nothing real opens, speaks, or shuts down.
