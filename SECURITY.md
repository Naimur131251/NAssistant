# নিরাপত্তা / Security — NAssistant কি নিরাপদ?

**সংক্ষেপে: হ্যাঁ।** NAssistant তোমার নিজের PC-র ভেতরে চলে, কোনো
data বাইরে পাঠায় না, আর বিপজ্জনক কাজ হয় তোমার অনুমতি ছাড়া করে
না, নয়তো একদমই করে না। নিচে ঠিক কী পারে আর কী কখনো পারবে না,
সব পরিষ্কার করে লেখা আছে — অতিরঞ্জন ছাড়া।

**In short: yes.** NAssistant runs inside your own PC, sends no data
anywhere, and dangerous actions either need your permission first or
are never done at all. Below is exactly what it can and cannot do —
no overclaiming.

---

## NAssistant যা করতে পারে / What NAssistant can do

শুধু তুমি command দিলে, তোমার PC-তেই:

- App, website, folder আর project খোলা (VS Code-এ project, dev
  server চালানো — dev server-এর আগে অনুমতি চায়)
- Volume বাড়ানো/কমানো/নির্দিষ্ট করা, mute
- Screenshot নেওয়া (তোমার Pictures folder-এ থাকে)
- Note আর reminder রাখা, সময় হলে মুখে বলা
- RAM/disk-এর খবর দেওয়া, file খোঁজা ও খোলা
- Clipboard পড়া/লেখা (clipboard-এর লেখা log-এ লেখা হয় না)
- PC lock করা, shutdown/restart/sleep — **আগে অনুমতি চেয়ে**
- Phone থেকে voice command (তুমি চালু করলে তবেই, PIN + HTTPS দিয়ে)

Only when you command it, on your PC: open apps/websites/folders/
projects, volume, screenshots, notes, reminders, RAM/disk status,
file search, clipboard, lock, and shutdown/restart/sleep **after
asking you first**. Phone voice only if you enable it (PIN + HTTPS).

## NAssistant যা কখনো করবে না / What NAssistant will NEVER do

🔴 **Red zone — সবসময় বন্ধ, অনুমতি দিলেও না:**

- File/folder **delete** করা, drive **format** করা
- **Password, OTP** পড়া, বলা বা কোথাও পাঠানো
- **Payment / bank / bKash** — টাকা-পয়সার কোনো কাজই না
- Registry বা Windows-এর system file বদলানো
- তোমার অজান্তে কিছু upload করা, কারো কাছে message পাঠানো
- Secret file খোলা বা খোঁজা (`.env`, keystore, credential,
  password, token জাতীয় নামের file সবসময় আটকানো থাকে)

Red zone — always blocked, even with permission: deleting files,
formatting, passwords/OTPs, payments/banking/bKash, registry or
system-file changes, uploading anything, messaging anyone, and
opening secret-like files (`.env`, keystores, credentials — always
blocklisted).

## অনুমতি ছাড়া যা হবে না / What needs your permission first

🟡 **Yellow zone — আগে জিজ্ঞেস করে, তুমি "হ্যাঁ" বললেই করে:**

- Shutdown, restart, sleep, shutdown timer
- কোনো app বন্ধ করা
- Dev server বা terminal command চালানো
- "Kaj sesh" routine (app বন্ধ করে বলে)

আর যেকোনো সময় **⛔ Emergency Stop** button বা `stop` command
দিলে NAssistant সব কাজ থামিয়ে দেয়, `resume` না দেওয়া পর্যন্ত
কিছুই করে না।

Yellow zone — asks first, runs only if you say yes: shutdown/
restart/sleep/timer, closing apps, dev servers, terminal commands.
The **Emergency Stop** button (or `stop`) halts everything until
you say `resume`.

🟢 বাকি সাধারণ কাজ (app খোলা, volume, note, reminder) সরাসরি হয় —
ওগুলোতে ক্ষতির কিছু নেই।

## তোমার data কোথায় থাকে / Where your data stays

- **100% local.** কোনো cloud নেই, কোনো account লাগে না, কোনো
  API key নেই, কোনো telemetry (লুকিয়ে খবর পাঠানো) নেই।
- Setup-এর পর internet ছাড়াই সব command চলে। Internet লাগে
  শুধু একবারের download-এ (voice package/model) আর তুমি নিজে
  কোনো website খুলতে বললে।
- তোমার সবকিছু তোমার PC-র NAssistant folder-এই থাকে:
  - `config.json` — তোমার setting আর phone PIN
  - `data/` — note, reminder, activity log
  - `certs/` — phone-এর HTTPS certificate
  এই তিনটেই `.gitignore`-এ আছে, মানে GitHub-এ কখনো উঠবে না।
- Voice command-এর audio PC-তেই লেখায় বদলায়, কাজ শেষেই
  মুছে যায়। কথা কোথাও পাঠানো হয় না।
- AI brain (Ollama) সম্পূর্ণ ঐচ্ছিক আর default বন্ধ। চালু করলেও
  model তোমার PC-তেই চলে, আর brain শুধু প্রশ্নের উত্তর দেয় —
  PC-তে কোনো কাজ নিজে করতে পারে না।

100% local: no cloud, no account, no API keys, no telemetry.
Works offline after setup. Your settings/PIN (`config.json`),
notes/reminders/log (`data/`) and certificates (`certs/`) stay in
the NAssistant folder on your PC and are gitignored. Voice audio is
transcribed on your PC and deleted right after. The optional AI
brain is off by default, runs locally if enabled, and can only
answer questions — never act.

## Phone mode-এর নিরাপত্তা / Phone-mode safety

- Phone mode **default বন্ধ**। তুমি setup wizard-এ চালু করলেই
  কেবল চালু হয়।
- চালু থাকলে phone থেকে ঢুকতে **PIN** লাগে, আর connection
  **HTTPS** (তোমার নিজের বানানো certificate)। ভুল PIN বারবার
  দিলে কিছুক্ষণের জন্য আটকে যায়।
- Windows Firewall জিজ্ঞেস করলে শুধু **Private networks** allow
  করো, Public নয়।
- Router-এ কোনো port খুলতে হয় না, খুলবেও না। বাইরে থেকে
  চালাতে চাইলে Tailscale-এর গোপন সুড়ঙ্গ ব্যবহার হয় (NOTE.txt-এ
  guide আছে) — সরাসরি internet-এ NAssistant কখনো খোলা থাকে না।

Phone mode is **off by default**; you enable it in the wizard.
It requires a PIN over HTTPS, wrong PINs get rate-limited, the
firewall should allow Private networks only, and no router port
is ever opened. Outside access goes through a Tailscale tunnel,
never the open internet.

## নিজে যাচাই করো / Verify it yourself

NAssistant পুরোপুরি open source (MIT license)। বিশ্বাস না হলে
নিজে দেখে নাও:

- সব code এই repo-তেই আছে — `core.py`-তে command আর safety
  level, `actions.py`-তে PC-র কাজ, `jarvis.py`-তে server/PIN।
- Code-এ কোনো cloud ঠিকানা, API key বা telemetry নেই — খুঁজে
  দেখতে পারো।
- Internet বন্ধ করে চালিয়ে দেখো: command সব চলবে।
- প্রতিটা command-এর log তুমি নিজে দেখতে পারো (page-এর নিচে
  "সাম্প্রতিক log") — NAssistant কী করেছে সব লেখা থাকে।

Fully open source (MIT). Read the code, search it for cloud
endpoints (there are none), run it with the internet off, and
check the activity log on the page — everything NAssistant did is
written there.

## পুরোপুরি মুছে ফেলা / Uninstall completely

কোনো বাঁধন নেই, যেকোনো সময় মুছে ফেলতে পারো:

1. NAssistant folder-টা delete করো (config, note, certificate
   সবসহ যাবে)।
2. Desktop-এর NAssistant icon delete করো।
3. Auto-start বসিয়ে থাকলে আগে
   `py scripts\setup_autostart.py --remove` চালাও।
4. Phone-এ certificate বসিয়ে থাকলে phone-এর Settings →
   credentials থেকে mkcert CA মুছে দাও (ইচ্ছে হলে)।
5. Ollama বসিয়ে থাকলে Windows Settings → Apps থেকে uninstall
   করে `%USERPROFILE%\.ollama` folder মুছে দাও।

ব্যস — PC-তে আর কিছু থাকবে না।

No lock-in: delete the NAssistant folder and Desktop icon, remove
auto-start if you set it, optionally remove the phone CA and
Ollama. Nothing remains.

## সমস্যা জানাও / Reporting issues

কিছু ভুল মনে হলে বা নিরাপত্তা নিয়ে প্রশ্ন থাকলে GitHub repo-তে
issue খোলো: https://github.com/Naimur131251/NAssistant/issues

Questions or concerns: open an issue on the GitHub repo.
