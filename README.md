<p align="center">
  <img src="og-banner.png" alt="NAssistant — your own PC assistant, 100% local, free" width="100%">
</p>

<p align="center">🌐 <strong>English</strong> | <a href="README.bn.md">বাংলা</a></p>

<h1 align="center">NAssistant</h1>

<p align="center">
  <strong>Your own PC assistant — 100% local, free</strong><br>
  No cloud. No API key. No data leaves your PC.
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-38e1ff.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0a66c2.svg" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/cloud-none-5fe8ae.svg" alt="No cloud">
</p>

NAssistant lives **inside your own Windows PC**. Type a command, or speak
from your phone over your home WiFi, in **Bangla, Banglish or English** —
and it does real PC work for you: opens apps, websites and projects,
controls volume, takes screenshots, keeps notes and reminders, reports
RAM/disk, and more.

Speech recognition (faster-whisper) and voice replies run locally. The
optional AI brain is a small local model through Ollama. The only internet
touches are one-time downloads during setup and websites *you* command
NAssistant to open.

<<<<<<< HEAD
=======

>>>>>>> 01657c951d9948f557e93b84bc9153873c3323ef
## Is it safe?

**Yes — use it without fear.** NAssistant lives inside your own PC,
sends your data nowhere, and dangerous actions either ask your
permission first or never happen at all.

| | What happens |
|---|---|
| 🟢 **Green** | Everyday actions run directly — opening apps/websites, volume, notes, reminders, screenshots |
| 🟡 **Yellow** | Asks you first — shutdown, restart, closing apps, dev server |
| 🔴 **Red** | Never happens — file delete, format, password/OTP, payment/bank/bKash, registry |

- **Your data never leaves your PC:** no cloud, account, API key or
  telemetry. After setup every command works without internet — turn
  your internet off and check for yourself.
- **Phone mode is off by default;** turning it on needs a PIN + HTTPS.
- **⛔ Emergency Stop** stops everything at any time.
- **Fully open source** — read the code and verify it yourself. If you
  don't like it, delete the folder and everything is gone, nothing remains.

Details: [SECURITY.md](SECURITY.md) — what it can do, what it can never
do, where your data lives, and how to remove it completely.

## Features

- 💬 **Clean one-page chatbot UI** — animated N logo, conversation flow,
  no clutter; menu, settings, safety and logs open as popups
- 🎙️ **Voice commands** — push-to-talk from your phone; while you speak,
  the mic animates with an equalizer that follows your voice
- 🗣️ **Bangla / Banglish / English** — commands work in all three,
  typed or spoken (`vs code kholo`, `সময় কত`, `open chrome`)
- 🌐 **Language toggle** — interface in বাংলা or English, from the
  ⚙️ settings popup
- 🌙 **Dark / Light theme** — your choice is saved and shared between
  PC and phone
- 🖥️ **Real PC work** — apps, websites, projects (VS Code + dev server),
  folders/drives, volume, screenshot, PC lock, clipboard
- 📝 **Notes & reminders** — stored locally in SQLite, survive restarts
- 📊 **PC status** — RAM, disk space, top memory-hungry apps
- 🛡️ **Safety levels** — green runs, yellow asks first, red never happens
- 🔐 **Private phone mode** — PIN + local HTTPS (mkcert), off by default
- 🧠 **Optional local AI brain** — answers general questions via Ollama,
  off by default, never executes PC actions
- 🌍 **Optional remote access** — Tailscale tunnel + RustDesk direct IP,
  no router port forwarding

## Full usage guide (step by step)

### 1. Install Python

Download Python 3.10 or newer from
[python.org/downloads](https://www.python.org/downloads/) and run the
installer. On the first installer screen, tick
**"Add python.exe to PATH"**, then click **Install Now**.
Already have Python? Check in a terminal: `py --version`.

### 2. Download NAssistant

- **ZIP (easiest):** on the GitHub repo page click the green **Code**
  button → **Download ZIP**, then unzip it anywhere, for example
  `Documents\NAssistant`.
- **Or clone:** `git clone https://github.com/Naimur131251/NAssistant.git`

### 3. Run setup

Double-click **`setup.bat`** inside the folder. It checks Python,
creates your `config.json`, installs the voice package
(faster-whisper), puts an **NAssistant icon on your Desktop**, and asks
whether you want phone voice mode. It is safe to re-run any time; it
never overwrites your settings, PIN or notes.

### 4. Start NAssistant

Double-click the **Desktop NAssistant icon**. Your browser opens
<http://127.0.0.1:8765>. First time, a safety popup explains what
NAssistant can and cannot do — read it and tap **"Got it"**.

Try your first commands (type them, or tap a quick command in the
☰ menu):

```text
help
chrome kholo
somoy koto
ram koto free
note rakho kalke deploy
volume 50 koro
```

To stop NAssistant, close its terminal window or press **Ctrl+C** in it.
Starting it again is just the Desktop icon.

### 5. The interface

Everything fits on **one page** — no scrolling. The animated logo and
name sit at the top, the conversation flows in the middle, and the
input bar (mic + send) stays pinned at the bottom.

- **☰ menu popup** (top corner) — quick commands, recent log, Safety,
  Voice test, Resume and ⛔ Emergency Stop
- **⚙️ settings popup** — 🌐 language toggle (বাংলা ↔ English) and
  ☀️ Light / 🌙 Dark theme
- Your language/theme choice is saved in `config.json`
  (`ui.language` / `ui.theme`), so PC and phone always match. Commands
  work in Bangla, Banglish and English whatever the interface language.
- **Emergency Stop** (☰ menu) pauses everything instantly; type
  `resume` or tap Resume to start again.

### 6. Phone voice mode (optional)

Speak commands from your phone on the same WiFi:

1. Run `setup.bat` again and answer **y** to the phone question
   (or run `py scripts\setup_wizard.py`).
2. The wizard asks your name, lets you set a **PIN** (or generates
   one — write it down), detects your PC's WiFi address, installs
   mkcert, and creates a local HTTPS certificate in `certs\`.
3. Send **`rootCA.pem`** to your phone (the wizard prints where it
   is). ⚠️ Never send `rootCA-key.pem` to anyone — that file is the
   private key and stays on your PC.
4. On the Android phone, install the CA certificate:
   **Settings → search `credentials` → Encryption & credentials →
   Install from storage → CA certificate → Install anyway** →
   choose `rootCA.pem`. It must say **"Installed for VPN and apps"**.
   Installing it only for Wi-Fi is **not** enough — the mic will stay
   blocked.
5. Restart NAssistant. If Windows Firewall asks, allow
   **Private networks only** (uncheck Public).
6. On the phone (same WiFi) open `https://<your-pc-ip>:8765` — the
   wizard prints the exact address. Enter your PIN, allow the mic,
   tap the mic button and talk. While you speak, the equalizer bars
   move with your voice. Replies can be spoken by your phone's local
   Bengali voice when available; cloud voices are never used, so reply
   text never leaves your phone.

Why HTTPS + PIN? Browsers only allow the microphone on secure pages,
and the PIN keeps everyone else on your WiFi out of your PC.

Stuck? See [Troubleshooting](#troubleshooting) below.

## Commands (examples — Bangla / Banglish / English all work)



| Task | Example |
|---|---|
| Open app | `vs code kholo`, `chrome kholo`, `open chrome` |
| Website | `youtube kholo`, `github kholo`, `facebook kholo` |
| Search | `google e react search koro`, `youtube e gan chalao` |
| Volume | `volume baraw`, `volume 50 koro`, `volume koto ache`, `mute koro` |
| PC | `screenshot nao`, `pc lock koro`, `ram koto free`, `disk e jayga koto` |
| Time/date | `somoy koto`, `সময় কত`, `ajke tarikh koto` |
| Note | `note rakho kalke deploy`, `note dekhao` |
| Reminder | `10 minute por mone koriye dao cha khao`, `kal sokal 9 tay reminder dao …`, `reminder dekhao` |
| Folder | `downloads kholo`, `documents kholo`, `g drive kholo` |
| Project | `my project kholo` (VS Code), `my project run koro` (dev server) |
| File | `file khujo report`, then `prothom file ta kholo` |
| Routine | `kaj suru koro`, `kaj sesh` |
| Clipboard | `clipboard e ki ache`, `clipboard e rakho <text>` |
| Backup | `backup nao` |
| Stop | `stop` … `resume` |

Add your own apps, websites and projects in `config.json`
(`apps`, `websites`, `projects` — see the `my-project` example; point
its `path` at your real folder). Your `config.json`, notes, reminders,
PIN and certificates never leave your PC and are gitignored.

## Safety levels — full control, safely

- 🟢 **Green** — runs directly: open app/site/project/folder, volume,
  screenshot, notes, reminders, backup…
- 🟡 **Yellow** — asks you first: shutdown/restart/sleep, shutdown
  timer, closing an app, running a dev server or terminal command.
- 🔴 **Red** — always blocked: permanent delete, format,
  password/OTP, payment/bank/bKash, registry/system changes.

Plus: an Emergency Stop button (in the ☰ menu), a local activity log
(SQLite, on your PC only), a secret-file blocklist (`.env`, keystores
and credentials are never searched or opened), PIN rate-limiting for
phone mode, and no admin rights needed. The AI brain, when enabled,
only *answers* — it can never execute PC actions.

Full details: [SECURITY.md](SECURITY.md).

## Optional AI brain (general questions)

NAssistant's commands don't need AI. If you also want answers to general
questions (`react ki`, `আজকে কী রান্না করা যায়`) from a small local model:

```bat
winget install Ollama.Ollama
ollama pull qwen2.5:3b
```

Then set `"ai": {"enabled": true}` in `config.json`, restart NAssistant,
and type `brain test`. Honest note: it's a ~2 GB download, uses ~2 GB
RAM, answers on CPU can take seconds, and a 3B model's Bangla is
imperfect. It is off by default; `ai bondho` / `ai chalu` toggles it
anytime. Known commands never go to the brain — they run directly.

## Remote access from outside (optional, advanced)

With your PC left on at home you can reach NAssistant from anywhere.
Two free tools do this: **Tailscale** makes a private encrypted
tunnel between your phone and PC (the road), and **RustDesk** shows
your full desktop over that tunnel (optional). No router port
forwarding, ever.

> ⚠️ Before going out: PC on, NAssistant running, Tailscale connected
> on **both** PC and phone, and PC **sleep turned off**
> (Settings → System → Power → Sleep → Never) — a sleeping PC cannot
> be reached.

### Step 1 — Install Tailscale on the PC

- Download: **[tailscale.com/download/windows](https://tailscale.com/download/windows)**
- Or with winget in a terminal:

```bat
winget install Tailscale.Tailscale
```

Open Tailscale from the system tray and log in (Google/GitHub/email).
Use a strong account password + 2-step verification — this account is
the key to your PC.

### Step 2 — Install Tailscale on the phone

- Android: **[Tailscale on Google Play](https://play.google.com/store/apps/details?id=com.tailscale.ipn)**
  (or [tailscale.com/download/android](https://tailscale.com/download/android))
- iPhone: search **Tailscale** in the App Store.

Log in with the **same account** as the PC, allow the VPN permission,
and tap **Connect**. (No account on the phone? In the Tailscale admin
console you can generate an **auth key** — Settings → Keys → Generate
auth key — and use "Use an auth key" in the phone app instead. Never
share that key or screenshot it.)

### Step 3 — Find your PC's Tailscale IP

In the Tailscale app (phone or PC tray) your PC shows an address like
`100.x.x.x`. That is its private tunnel address — it works from
anywhere, unlike your home `192.168.x.x` WiFi address.

### Step 4 — Re-issue the HTTPS certificate for the Tailscale IP

Phone voice needs HTTPS, so the certificate must include the
Tailscale IP. In a terminal inside your NAssistant folder:

```bat
cd certs
mkcert -cert-file jarvis.pem -key-file jarvis-key.pem 192.168.1.103 100.x.x.x localhost 127.0.0.1
cd ..
```

Replace `192.168.1.103` with your PC's WiFi IP and `100.x.x.x` with
your PC's Tailscale IP. If `mkcert` is not recognized, the wizard
installed it via winget — use its full path under
`%LOCALAPPDATA%\Microsoft\WinGet\Packages\FiloSottile.mkcert_...\mkcert.exe`.
Then restart NAssistant. (Your phone already trusts the CA from the
phone-mode setup, so no new phone step is needed.)

### Step 5 — Open NAssistant from outside

Turn phone WiFi off (mobile data), make sure Tailscale shows
**Connected**, then open in the phone browser:

```text
https://100.x.x.x:8765
```

Enter your PIN and talk or type as usual. It may feel slower than at
home — that is mobile-data latency; typed commands are fastest.

### Step 6 — Full desktop with RustDesk (optional)

Download RustDesk **only from official sources**:

- **Windows:** [rustdesk.com/download](https://rustdesk.com/download)
  or the [official GitHub releases](https://github.com/rustdesk/rustdesk/releases)
  (Windows x86_64 `.exe`; click **Install** so it starts with the PC)
- **Android:** RustDesk is **not on Google Play** (they removed it
  because of scams) — ⚠️ ignore fake "RustDesk" copies in the Play
  Store. Get the official app from
  [F-Droid](https://f-droid.org/packages/com.carriez.flutter_hbb/) or
  the [official GitHub releases](https://github.com/rustdesk/rustdesk/releases)
  (universal APK; allow install from this source once).

Then set it up for private direct access over Tailscale:

1. On the PC open RustDesk → **Settings → Security** → tick
   **Enable direct IP access** (port `21118`) → **Apply**. If settings
   are locked, click the unlock icon first and allow the Windows
   prompt.
2. In the same Security page, **Set permanent password** — choose a
   strong one and keep it secret.
3. On the phone, make sure **Tailscale is Connected**, open RustDesk,
   and enter this address (your PC's Tailscale IP + port):

```text
100.x.x.x:21118
```

4. Enter the permanent password — you now see and control your full
   desktop from anywhere, with the screen travelling only through
   your private Tailscale tunnel, not RustDesk's public servers.

Full Bangla guide in [NOTE.txt](NOTE.txt).

## Requirements



- Windows 10/11
- Python 3.10+ (python.org, "Add to PATH" ticked)
- ~500 MB free for the voice model (downloads once, first voice use)
- A phone on the same WiFi for voice mode (optional)
- No GPU needed; a modest CPU is fine

## Troubleshooting

- **`python` / `pip` not recognized** — reinstall Python with
  "Add python.exe to PATH", or use `py` instead:
  `py -m pip install -r requirements.txt`, `py jarvis.py`.
- **Windows Firewall popup** — allow **Private networks only**
  (uncheck Public). Needed only for phone mode.
- **Phone page says "connection is not private" / mic blocked** — the
  mkcert CA isn't trusted on the phone yet; redo the wizard's phone
  steps (Settings → search `credentials` → Encryption & credentials →
  Install from storage → **CA certificate**). Installing it for Wi-Fi
  only is not enough.
- **Voice command fails with `metadata_errors`** — PyAV version clash;
  `py -m pip install "av<19"` (already pinned in `requirements.txt`).
- **Port 8765 busy** — NAssistant is probably already running; open
  <http://127.0.0.1:8765>. Otherwise change `port` in `config.json`.
- **Project folder not found** — edit that project's `path` in
  `config.json` to your real folder, restart NAssistant.
- **Old UI/logo still showing after an update** — restart NAssistant and
  hard-refresh the browser with **Ctrl+F5**.

## Privacy

Everything runs on your PC/phone: commands, speech recognition, voice
replies, notes, reminders, logs. No accounts, no cloud, no telemetry,
no API keys. Your PIN, notes and certificates stay in gitignored local
files (`config.json`, `data/`, `certs/`).

## Development

```bat
py -m unittest discover -s tests
```

Dry-run/mocked tests only — nothing real opens, speaks or shuts down.

## License

[MIT](LICENSE) © MD Naimur Rahman. Free to use, modify and share.

---

<p align="center">
  <img src="logo.png" alt="NAssistant logo" width="72"><br>
  <sub>Made by <a href="https://github.com/Naimur131251">MD Naimur Rahman</a> · Formerly Jarvis — same assistant, new name.</sub>
</p>
