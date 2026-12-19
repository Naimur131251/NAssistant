<p align="center">
  <img src="og-banner.png" alt="NAssistant — তোমার নিজের PC assistant, 100% local, free" width="100%">
</p>

<p align="center">🌐 <strong>বাংলা</strong> | <a href="README.en.md">English</a></p>

<h1 align="center">NAssistant</h1>

<p align="center">
  <strong>তোমার নিজের PC assistant — 100% local, free</strong><br>
  কোনো cloud নেই। কোনো API key নেই। কোনো data তোমার PC ছেড়ে যায় না।
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-38e1ff.svg" alt="MIT License"></a>
  <img src="https://img.shields.io/badge/platform-Windows%2010%2F11-0a66c2.svg" alt="Windows 10/11">
  <img src="https://img.shields.io/badge/python-3.10%2B-3776ab.svg" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/cloud-none-5fe8ae.svg" alt="No cloud">
</p>

NAssistant তোমার **নিজের Windows PC-র ভেতরেই** থাকে। বাসার WiFi দিয়ে
phone থেকে কথা বলো, বা PC-তে command লেখো — **বাংলা, Banglish বা
English**-এ — আর সে তোমার আসল PC-র কাজ করে দেয়: app, website আর
project খোলে, volume নিয়ন্ত্রণ করে, screenshot নেয়, note আর reminder
রাখে, RAM/disk-এর খবর দেয়, আরও অনেক কিছু।

কথা বোঝা (faster-whisper) আর voice উত্তর — দুটোই local-এ চলে।
ঐচ্ছিক AI brain হলো Ollama দিয়ে চলা ছোট একটা local model। Internet
শুধু দুই জায়গায় লাগে: setup-এর সময় একবারের download, আর তুমি
command দিয়ে যে website খুলতে বলো।

<p align="center">
  <img src="docs/screenshot.png" alt="NAssistant clean chatbot interface" width="760">
</p>

## নিরাপদ কিনা?

**হ্যাঁ — ভয় ছাড়া ব্যবহার করতে পারো।** NAssistant তোমার নিজের PC-র
ভেতরে চলে, তোমার data কোথাও পাঠায় না, আর বিপজ্জনক কাজ হয় অনুমতি
চেয়ে করে, নয়তো একদমই করে না।

| | কী হয় |
|---|---|
| 🟢 **Green** | সাধারণ কাজ সরাসরি হয় — app/website খোলা, volume, note, reminder, screenshot |
| 🟡 **Yellow** | আগে তোমাকে জিজ্ঞেস করে — shutdown, restart, app বন্ধ, dev server |
| 🔴 **Red** | কখনোই করে না — file delete, format, password/OTP, payment/bank/bKash, registry |

- **তোমার data PC ছেড়ে যায় না:** কোনো cloud, account, API key বা
  telemetry নেই। Setup-এর পর internet ছাড়াই সব command চলে — নিজে
  internet বন্ধ করে যাচাই করে দেখতে পারো।
- **Phone mode default বন্ধ;** চালু করলে PIN + HTTPS লাগে।
- **⛔ Emergency Stop** যেকোনো সময় সব থামিয়ে দেয়।
- **পুরোপুরি open source** — code নিজে পড়ে যাচাই করতে পারো। পছন্দ
  না হলে folder delete করলেই সব শেষ, কিছু থাকে না।

বিস্তারিত: [SECURITY.md](SECURITY.md) — কী পারে, কী কখনো পারবে না,
data কোথায় থাকে, কীভাবে পুরোপুরি মুছবে, সব লেখা আছে।

## যা যা পারে

- 💬 **Clean এক-page chatbot UI** — animated N logo, conversation
  flow, কোনো ঘিজিমিজি নেই; menu, settings, safety আর log popup হয়ে আসে
- 🎙️ **Voice command** — phone থেকে push-to-talk; কথা বলার সময় mic
  তোমার গলার আওয়াজ অনুযায়ী equalizer animation করে
- 🗣️ **বাংলা / Banglish / English** — তিন ভাষাতেই command চলে,
  লিখে হোক বা বলে (`vs code kholo`, `সময় কত`, `open chrome`)
- 🌐 **Language toggle** — interface বাংলা বা English-এ,
  ⚙️ settings popup থেকে
- 🌙 **Dark / Light theme** — তোমার পছন্দ save থাকে, PC আর phone-এ
  একই দেখায়
- 🖥️ **আসল PC-র কাজ** — app, website, project (VS Code + dev
  server), folder/drive, volume, screenshot, PC lock, clipboard
- 📝 **Note ও reminder** — local SQLite-এ থাকে, restart-এর পরও থাকে
- 📊 **PC status** — RAM, disk-এর জায়গা, বেশি memory খাওয়া app
- 🛡️ **Safety level** — green সরাসরি, yellow আগে জিজ্ঞেস করে,
  red কখনোই না
- 🔐 **Private phone mode** — PIN + local HTTPS (mkcert),
  default বন্ধ
- 🧠 **ঐচ্ছিক local AI brain** — Ollama দিয়ে সাধারণ প্রশ্নের উত্তর,
  default বন্ধ, PC-র কাজ কখনো নিজে চালায় না
- 🌍 **ঐচ্ছিক বাইরে থেকে access** — Tailscale tunnel + RustDesk
  direct IP, router port forwarding ছাড়াই

## শুরু করো (Windows, ~৫ মিনিট)

1. **Python 3.10+ install করো** [python.org](https://www.python.org)
   থেকে, যদি না থাকে — install-এর সময় **"Add python.exe to PATH"**
   tick দাও।
2. **NAssistant download করো** — GitHub-এ **Code → Download ZIP**
   চেপে যেকোনো জায়গায় unzip করো (যেমন `Documents\NAssistant`)।
   অথবা clone করো:
   `git clone https://github.com/Naimur131251/NAssistant.git`
3. Folder-এর ভিতরে **`setup.bat` double-click করো**। সে Python
   যাচাই করে, তোমার `config.json` বানায়, voice package install করে,
   **Desktop-এ NAssistant icon** বসায়, আর phone voice mode চাও কিনা
   জিজ্ঞেস করে। আবার চালানো নিরাপদ; তোমার setting কখনো মুছবে না।
4. **Desktop-এর NAssistant icon double-click করো।** Browser-এ
   <http://127.0.0.1:8765> খুলবে। `help` লেখো, বা চেষ্টা করো
   `chrome kholo`, `somoy koto`, `ram koto free`।

ব্যস — লেখা command সঙ্গে সঙ্গে চলবে, পুরোপুরি offline।

### Interface

সবকিছু **এক page-এই** থাকে — scroll করা লাগে না। Animated logo আর
নাম উপরে, conversation মাঝখানে, input bar (mic + send) নিচে আটকানো।

- **☰ menu popup** — quick command, সাম্প্রতিক log, Safety,
  Voice test, Resume আর Emergency Stop
- **⚙️ settings popup** — 🌐 language toggle (বাংলা ↔ English) আর
  ☀️ Light / 🌙 Dark theme
- তোমার language/theme পছন্দ `config.json`-এ save থাকে
  (`ui.language` / `ui.theme`), তাই PC আর phone সবসময় একই দেখায়।
  Interface যেই ভাষাতেই থাকুক, command বাংলা, Banglish আর
  English — তিনটাতেই চলে।

## Phone voice mode (ঐচ্ছিক)

একই WiFi-তে থাকা phone থেকে কথা বলে command দাও। `setup.bat` আবার
চালিয়ে phone-এর প্রশ্নে **y** উত্তর দাও (অথবা চালাও
`py scripts\setup_wizard.py`)। Wizard তোমার নাম জিজ্ঞেস করে, PIN
বসায়, PC-র WiFi address খুঁজে বের করে, mkcert install করে, local
HTTPS certificate বানায়, আর phone-এ সেটা trust করার exact ধাপ
ছাপিয়ে দেয় (একবারের কাজ)।

তারপর phone-এ `https://<তোমার-pc-ip>:8765` খোলো, PIN দাও, mic
allow করো, mic button চেপে কথা বলো — কথা বলার সময় equalizer bar
গুলো তোমার গলা অনুযায়ী নড়বে। উত্তর phone-এর local বাংলা voice-এ
শোনা যেতে পারে; cloud voice কখনো ব্যবহার হয় না, তাই উত্তরের লেখা
phone ছেড়ে কোথাও যায় না।

HTTPS + PIN কেন? Browser শুধু secure page-এই mic allow করে, আর PIN
তোমার WiFi-র বাকি সবাইকে তোমার PC থেকে দূরে রাখে।

## Command (উদাহরণ — বাংলা / Banglish / English সব চলে)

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

নিজের app, website আর project `config.json`-এ যোগ করো
(`apps`, `websites`, `projects` — `my-project` উদাহরণটা দেখো; তার
`path`-এ তোমার আসল folder বসাও)। তোমার `config.json`, note,
reminder, PIN আর certificate কখনো PC ছেড়ে যায় না, gitignored থাকে।

## Safety level — পুরো control, নিরাপদে

- 🟢 **Green** — সরাসরি চলে: app/site/project/folder খোলা, volume,
  screenshot, note, reminder, backup…
- 🟡 **Yellow** — আগে তোমাকে জিজ্ঞেস করে: shutdown/restart/sleep,
  shutdown timer, app বন্ধ করা, dev server বা terminal command চালানো।
- 🔴 **Red** — সবসময় বন্ধ: permanent delete, format,
  password/OTP, payment/bank/bKash, registry/system বদল।

আরও আছে: Emergency Stop button (☰ menu-তে), local activity log
(SQLite, শুধু তোমার PC-তে), secret-file blocklist (`.env`, keystore
আর credential কখনো search বা খোলা হয় না), phone mode-এ PIN
rate-limiting, আর admin rights লাগে না। AI brain চালু থাকলেও সে
শুধু *উত্তর* দেয় — PC-র কাজ কখনো চালাতে পারে না।

পুরো বিস্তারিত: [SECURITY.md](SECURITY.md)।

## ঐচ্ছিক AI brain (সাধারণ প্রশ্ন)

NAssistant-এর command-এর জন্য AI লাগে না। ছোট local model থেকে
সাধারণ প্রশ্নের (`react ki`, `আজকে কী রান্না করা যায়`) উত্তরও চাইলে:

```bat
winget install Ollama.Ollama
ollama pull qwen2.5:3b
```

তারপর `config.json`-এ `"ai": {"enabled": true}` বসাও, NAssistant
restart করো, আর `brain test` লেখো। সৎ কথা: এটা ~2 GB download,
~2 GB RAM নেয়, CPU-তে উত্তর আসতে কয়েক সেকেন্ড লাগতে পারে, আর 3B
model-এর বাংলা নিখুঁত না। Default বন্ধ থাকে; `ai bondho` / `ai chalu`
দিয়ে যেকোনো সময় বদলানো যায়। চেনা command কখনো brain-এর কাছে
যায় না — সরাসরি চলে।

## বাইরে থেকে access (ঐচ্ছিক, advanced)

PC বাসায় চালু রেখে গেলে যেকোনো জায়গা থেকে NAssistant-এ ঢুকতে পারো:
PC + phone দুটোতেই [Tailscale](https://tailscale.com) install করো
(একই account বা auth key), mkcert certificate আবার বানাও Tailscale
`100.x` address সহ, আর PIN দিয়ে `https://<tailscale-ip>:8765`
খোলো। পুরো desktop-এর জন্য একই Tailscale tunnel-এর উপর RustDesk
direct-IP যোগ করো। Router port forwarding কখনোই না।
পুরো বাংলা guide [NOTE.txt](NOTE.txt)-তে আছে।

## যা যা লাগবে

- Windows 10/11
- Python 3.10+ (python.org, "Add to PATH" tick সহ)
- Voice model-এর জন্য ~500 MB ফাঁকা জায়গা (একবার download হয়,
  প্রথম voice ব্যবহারে)
- Voice mode-এর জন্য একই WiFi-তে একটা phone (ঐচ্ছিক)
- GPU লাগবে না; সাধারণ CPU-ই যথেষ্ট

## সমস্যা হলে

- **`python` / `pip` not recognized** — "Add python.exe to PATH" সহ
  Python আবার install করো, অথবা `py` ব্যবহার করো:
  `py -m pip install -r requirements.txt`, `py jarvis.py`।
- **Windows Firewall popup** — **Private networks only** allow করো
  (Public-এর tick তুলে দাও)। শুধু phone mode-এর জন্য লাগে।
- **Phone page-এ "connection is not private" / mic বন্ধ** — mkcert
  CA এখনো phone-এ trusted না; wizard-এর phone ধাপগুলো আবার করো
  (Settings → search `credentials` → Encryption & credentials →
  Install from storage → **CA certificate**)। শুধু Wi-Fi-র জন্য
  install করলে হবে না।
- **Voice command-এ `metadata_errors`** — PyAV version-এর গণ্ডগোল;
  `py -m pip install "av<19"` (ইতিমধ্যে `requirements.txt`-এ pinned)।
- **Port 8765 ব্যস্ত** — NAssistant সম্ভবত ইতিমধ্যে চলছে;
  <http://127.0.0.1:8765> খোলো। নাহলে `config.json`-এ `port` বদলাও।
- **Project folder পাওয়া যাচ্ছে না** — ওই project-এর `path`
  `config.json`-এ তোমার আসল folder করে দাও, NAssistant restart করো।
- **Update-এর পর পুরোনো UI/logo দেখাচ্ছে** — NAssistant restart করে
  browser-এ **Ctrl+F5** দিয়ে hard-refresh করো।

## Privacy

সবকিছু তোমার PC/phone-এই চলে: command, কথা বোঝা, voice উত্তর,
note, reminder, log। কোনো account নেই, cloud নেই, telemetry নেই,
API key নেই। তোমার PIN, note আর certificate gitignored local
file-এ থাকে (`config.json`, `data/`, `certs/`)।

## Development

```bat
py -m unittest discover -s tests
```

শুধু dry-run/mocked test — আসলে কিছু খোলে না, বলে না, বন্ধও হয় না।

## License

[MIT](LICENSE) © MD Naimur Rahman. ব্যবহার, বদল আর share — সব free।

---

<p align="center">
  <img src="logo.png" alt="NAssistant logo" width="72"><br>
  <sub>বানিয়েছেন <a href="https://github.com/Naimur131251">MD Naimur Rahman</a> · আগে নাম ছিল Jarvis — একই assistant, নতুন নাম।</sub>
</p>
