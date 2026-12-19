# NAssistant — তোমার নিজের PC assistant (100% local, free)

*Formerly Jarvis — same assistant, new name.*

NAssistant is a free personal assistant that lives **inside your own Windows
PC**. Talk to it in **Bangla, Banglish or English** — type commands on
the PC, or speak from your phone over your home WiFi — and it does PC
work for you: opens apps, websites and projects, controls volume,
takes screenshots, keeps notes and reminders, reports RAM/disk, and
more.

**No cloud AI. No API key. No telemetry. No data leaves your PC.**
Speech-to-text (faster-whisper) and voice replies run locally; the
optional AI brain is a small local model via Ollama. The only internet
touches are one-time downloads during setup and websites *you* command
NAssistant to open.

> 📸 Screenshot: add your own screenshot of the NAssistant page here
> (`docs/screenshot.png`) — placeholder until then.

## নিরাপদ কিনা? / Is it safe?

**হ্যাঁ — ভয় ছাড়া ব্যবহার করতে পারো।** NAssistant তোমার নিজের
PC-র ভেতরে চলে, তোমার data কোথাও পাঠায় না, আর বিপজ্জনক কাজ
হয় অনুমতি চেয়ে করে, নয়তো একদমই করে না।

**Yes — use it without fear.** NAssistant lives inside your own
PC, sends your data nowhere, and dangerous actions either ask
your permission first or never happen at all.

| | কী হয় / What happens |
|---|---|
| 🟢 **Green** | সাধারণ কাজ সরাসরি হয় — app/website খোলা, volume, note, reminder, screenshot |
| 🟡 **Yellow** | আগে তোমাকে জিজ্ঞেস করে — shutdown, restart, app বন্ধ, dev server |
| 🔴 **Red** | কখনোই করে না — file delete, format, password/OTP, payment/bank/bKash, registry |

- **তোমার data PC ছেড়ে যায় না:** কোনো cloud, account, API key
  বা telemetry নেই। Setup-এর পর internet ছাড়াই সব command চলে —
  নিজে internet বন্ধ করে যাচাই করে দেখতে পারো।
- **Phone mode default বন্ধ;** চালু করলে PIN + HTTPS লাগে।
- **⛔ Emergency Stop** button যেকোনো সময় সব থামিয়ে দেয়।
- **পুরোপুরি open source** — code নিজে পড়ে যাচাই করতে পারো,
  আর পছন্দ না হলে folder delete করলেই সব শেষ, কিছু থাকে না।

বিস্তারিত: [SECURITY.md](SECURITY.md) — কী পারে, কী কখনো পারবে
না, data কোথায় থাকে, কীভাবে পুরোপুরি মুছবে, সব লেখা আছে।

## Quick Start (Windows, ~5 minutes)

1. **Install Python 3.10+** from [python.org](https://www.python.org)
   if you don't have it — tick **"Add python.exe to PATH"** during
   install.
2. **Download NAssistant**: on GitHub, click **Code → Download ZIP**,
   unzip it anywhere (e.g. `Documents\NAssistant`). Or clone:
   `git clone https://github.com/Naimur131251/NAssistant.git`
3. **Double-click `setup.bat`** inside the folder. It checks Python,
   creates your `config.json`, installs the voice package, puts a
   **NAssistant icon on your Desktop**, and asks if you want phone voice
   mode. Safe to re-run; it never overwrites your settings.
4. **Double-click the Desktop NAssistant icon.** Your browser opens
   <http://127.0.0.1:8765>. Type `help` to see everything NAssistant can
   do, or try `chrome kholo`, `somoy koto`, `ram koto free`.

That's it — typed commands work immediately, fully offline.

**Language & theme:** use the selector at the top of the NAssistant page
to switch the interface between **বাংলা / English / Banglish** and
**Dark / Light** theme. Your choice is saved in `config.json`
(`ui.language` / `ui.theme`), so PC and phone match. Commands always
work in Bangla, Banglish and English, whatever the interface language.

## Phone voice mode (optional)

Speak commands from your phone on the same WiFi. Run `setup.bat`
again and answer **y** to the phone question (or run
`py scripts\setup_wizard.py`). The wizard asks your name, sets a PIN,
detects your PC's WiFi address, installs mkcert, creates a local HTTPS
certificate, and prints the exact steps to trust it on your phone
(one-time). Then open `https://<your-pc-ip>:8765` on the phone, enter
the PIN, allow the mic, and talk. Replies can be spoken by your
phone's local Bengali voice when available.

Why HTTPS + PIN? Browsers only allow the microphone on secure pages,
and the PIN keeps everyone else on your WiFi out of your PC.

## Commands (examples — Bangla / Banglish / English all work)

| কাজ | উদাহরণ |
|---|---|
| App খোলা | `vs code kholo`, `chrome kholo`, `open chrome` |
| Website | `youtube kholo`, `github kholo`, `facebook kholo` |
| Search | `google e react search koro`, `youtube e gan chalao` |
| Volume | `volume baraw`, `volume 50 koro`, `volume koto ache`, `mute koro` |
| PC | `screenshot nao`, `pc lock koro`, `ram koto free`, `disk e jayga koto` |
| সময়/তারিখ | `somoy koto`, `সময় কত`, `ajke tarikh koto` |
| Note | `note rakho kalke deploy`, `note dekhao` |
| Reminder | `10 minute por mone koriye dao cha khao`, `kal sokal 9 tay reminder dao …`, `reminder dekhao` |
| Folder | `downloads kholo`, `documents kholo`, `g drive kholo` |
| Project | `my project kholo` (VS Code), `my project run koro` (dev server) |
| File | `file khujo report`, তারপর `prothom file ta kholo` |
| Routine | `kaj suru koro`, `kaj sesh` |
| Clipboard | `clipboard e ki ache`, `clipboard e rakho <লেখা>` |
| Backup | `backup nao` |
| থামানো | `stop` … `resume` |

Add your own apps, websites and projects in `config.json`
(`apps`, `websites`, `projects` — see the `my-project` example;
point its `path` at your real folder). Your `config.json`, notes,
reminders, PIN and certificates never leave your PC and are
gitignored.

## Safety levels — full control, safely

- 🟢 **Green** — runs directly: open app/site/project/folder, volume,
  screenshot, notes, reminders, backup…
- 🟡 **Yellow** — asks you first: shutdown/restart/sleep, shutdown
  timer, closing an app, running a dev server or terminal command.
- 🔴 **Red** — always blocked: permanent delete, format,
  password/OTP, payment/bank/bKash, registry/system changes.

Plus: an emergency **Stop** button, a local activity log (SQLite, on
your PC only), secret-file blocklist (`.env`, keystores, credentials
are never searched or opened), PIN rate-limiting for phone mode, and
no admin rights needed. The AI brain, when enabled, only *answers* —
it can never execute PC actions.

## Optional AI brain (general questions)

NAssistant's commands don't need AI. If you also want answers to general
questions (`react ki`, `আজকে কী রান্না করা যায়`) from a small local
model:

```bat
winget install Ollama.Ollama
ollama pull qwen2.5:3b
```

Then set `"ai": {"enabled": true}` in `config.json`, restart NAssistant,
and type `brain test`. Honest note: it's a ~2 GB download, uses
~2 GB RAM, answers on CPU can take seconds, and a 3B model's Bangla
is imperfect. `ai bondho` / `ai chalu` toggles it anytime.

## Remote access from outside (optional, advanced)

With your PC left on at home you can reach NAssistant from anywhere:
install [Tailscale](https://tailscale.com) on PC + phone (same
account or an auth key), re-issue the mkcert certificate including
your Tailscale `100.x` address, and open
`https://<tailscale-ip>:8765` with your PIN. For the full desktop,
add RustDesk with direct-IP access over the same Tailscale tunnel.
No router port forwarding, ever. Full Bangla guide in `NOTE.txt`.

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
- **Phone page says "connection is not private" / mic blocked** —
  the mkcert CA isn't trusted on the phone yet; redo the wizard's
  phone steps (Settings → search `credentials` → Encryption &
  credentials → Install from storage → **CA certificate**).
  Installing it for Wi-Fi only is not enough.
- **Voice command fails with `metadata_errors`** — PyAV version
  clash; `py -m pip install "av<19"` (already pinned in
  `requirements.txt`).
- **Port 8765 busy** — NAssistant is probably already running; open
  <http://127.0.0.1:8765>. Otherwise change `port` in `config.json`.
- **Project folder not found** — edit that project's `path` in
  `config.json` to your real folder, restart NAssistant.

## Privacy

Everything runs on your PC/phone: commands, speech recognition,
voice replies, notes, reminders, logs. No accounts, no cloud, no
telemetry, no API keys. Your PIN, notes and certificates stay in
gitignored local files (`config.json`, `data/`, `certs/`).

## Development

```bat
py -m unittest discover -s tests
```

Dry-run/mocked tests only — nothing real opens, speaks or shuts down.

## License

[MIT](LICENSE) © MD Naimur Rahman. Free to use, modify and share.
