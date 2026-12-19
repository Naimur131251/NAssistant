"""NAssistant first-run setup wizard (Bangla + English).

Run by setup.bat, or directly:  py scripts/setup_wizard.py
Asks your name, and optionally sets up phone voice mode: PIN, LAN on,
mkcert HTTPS certificate for your LAN IP, and the exact steps to trust
the certificate on your phone. Every step is skippable; nothing here
touches the internet except the optional one-time mkcert download
(winget). Writes only config.json and certs/ (both gitignored).
"""
import getpass
import json
import secrets
import shutil
import socket
import subprocess
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
BLOCKED_PINS = {"", "CHANGE-ME", "1234", "0000", "1111", "password"}


# ---------------------------------------------------------------- helpers
def detect_lan_ip():
    """Best-effort home-WiFi IP of this PC (no packet is sent)."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))
            return sock.getsockname()[0]
    except OSError:
        return None


def valid_pin(pin):
    pin = str(pin or "").strip()
    return pin not in BLOCKED_PINS and len(pin) >= 4


def generate_pin():
    while True:
        pin = "".join(secrets.choice("0123456789") for _ in range(6))
        if valid_pin(pin):
            return pin


def apply_settings(config, owner_name=None, pin=None, enable_lan=None,
                   ui_language=None, ui_theme=None):
    """Pure: return a copy of config with the wizard's choices applied."""
    config = json.loads(json.dumps(config))
    if owner_name is not None:
        config["owner_name"] = str(owner_name).strip()
    ui = config.setdefault("ui", {})
    if ui_language in ("bn", "en", "banglish"):
        ui["language"] = ui_language
    if ui_theme in ("dark", "light"):
        ui["theme"] = ui_theme
    ui.setdefault("language", "bn")
    ui.setdefault("theme", "dark")
    lan = config.setdefault("lan", {})
    if pin is not None:
        lan["pin"] = str(pin).strip()
    if enable_lan is not None:
        lan["enabled"] = bool(enable_lan)
    lan.setdefault("cert_file", "certs/jarvis.pem")
    lan.setdefault("key_file", "certs/jarvis-key.pem")
    return config


def load_or_create_config(base_dir=None):
    base = Path(base_dir) if base_dir else BASE_DIR
    target = base / "config.json"
    if not target.is_file():
        example = base / "config.example.json"
        if example.is_file():
            target.write_bytes(example.read_bytes())
        else:
            target.write_text("{}", encoding="utf-8")
    return json.loads(target.read_text(encoding="utf-8"))


def write_config(config, base_dir=None):
    base = Path(base_dir) if base_dir else BASE_DIR
    target = base / "config.json"
    target.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n",
                      encoding="utf-8")
    return target


def mkcert_command(mkcert_exe, lan_ip, certs_dir):
    return [str(mkcert_exe),
            "-cert-file", str(Path(certs_dir) / "jarvis.pem"),
            "-key-file", str(Path(certs_dir) / "jarvis-key.pem"),
            lan_ip, "localhost", "127.0.0.1"]


def find_mkcert():
    found = shutil.which("mkcert")
    if found:
        return found
    # winget's portable alias often is not on PATH in old terminals.
    packages = Path.home() / "AppData/Local/Microsoft/WinGet/Packages"
    if packages.is_dir():
        for exe in packages.glob("FiloSottile.mkcert*/mkcert.exe"):
            return str(exe)
    return None


def phone_ca_steps(caroot, lan_ip, port=8765):
    return (
        "\nPhone-এ certificate বিশ্বাস করানো (একবারই):\n"
        f"1) PC থেকে এই file-টা phone-এ পাঠাও: {caroot}\\rootCA.pem\n"
        "   (সাবধান: rootCA-key.pem কখনো পাঠাবে না — ওটা গোপন চাবি!)\n"
        "2) Phone-এ Settings-এ 'credentials' search করো ->\n"
        "   Encryption & credentials -> Install from storage ->\n"
        "   CA certificate -> Install anyway -> rootCA.pem বেছে নাও\n"
        "   (.pem ধূসর দেখালে copy-টার নাম rootCA.crt করে নাও)\n"
        "3) একই WiFi-তে থেকে phone-এর browser-এ যাও:\n"
        f"   https://{lan_ip}:{port}\n"
        "4) তোমার PIN দাও, mic-এর অনুমতি দাও — হয়ে গেল!\n"
        "   Windows Firewall জিজ্ঞেস করলে শুধু Private networks Allow করো।"
    )


# ---------------------------------------------------------------- wizard
def ask(prompt, default=""):
    try:
        answer = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return default
    return answer or default


def ask_yes(prompt, default=False):
    suffix = " [Y/n] " if default else " [y/N] "
    answer = ask(prompt + suffix).lower()
    if not answer:
        return default
    return answer in ("y", "yes", "হ্যাঁ", "ha", "hya")


def main():
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    print("=" * 60)
    print("NAssistant setup wizard — প্রথমবারের সাজানো")
    print("ভয় নেই: এই wizard শুধু তোমার PC-তেই কাজ করে, কিছু upload")
    print("হয় না, admin permission লাগে না, আর সব ধাপই বাদ দেওয়া যায়")
    print("(Enter চাপলেই হবে)। পছন্দ না হলে folder delete করলেই সব শেষ।")
    print("No fear: everything stays on your PC, nothing is uploaded,")
    print("no admin needed, every step is skippable. See SECURITY.md.")
    print("=" * 60)
    config = load_or_create_config()

    name = ask(f"\nতোমার নাম কী? NAssistant ওই নামেই ডাকবে "
               f"[{config.get('owner_name') or 'বাদ দিতে Enter'}]: ",
               config.get("owner_name") or "")
    config = apply_settings(config, owner_name=name)

    lang_answer = ask(
        "\nInterface-এর ভাষা / UI language: 1) বাংলা  2) English  "
        "3) Banglish [1]: ", "1")
    ui_language = {"1": "bn", "2": "en", "3": "banglish",
                   "bn": "bn", "en": "en",
                   "banglish": "banglish"}.get(lang_answer.lower(), "bn")
    theme_answer = ask(
        "Theme: 1) Dark (কালো)  2) Light (সাদা) [1]: ", "1")
    ui_theme = "light" if theme_answer.lower() in ("2", "light") else "dark"
    config = apply_settings(config, ui_language=ui_language,
                            ui_theme=ui_theme)
    print("পরে NAssistant-এর উপরের button দিয়েও ভাষা/theme বদলানো যাবে।")

    if ask_yes("\nPhone দিয়ে voice command দিতে চাও? "
               "(একই WiFi, PIN + HTTPS লাগবে)"):
        config = _phone_mode(config)
    else:
        print("ঠিক আছে, phone mode বন্ধ থাকলো। পরে setup.bat আবার "
              "চালালেই চালু করা যাবে।")

    write_config(config)
    print("\n✅ Setup শেষ! Desktop-এর NAssistant icon-এ double-click করো,")
    print("   বা start.bat চালাও, তারপর http://127.0.0.1:8765 খোলো।")
    print("   Command-এর list দেখতে NAssistant-এ 'help' লেখো।")
    return 0


def _phone_mode(config):
    # PIN: keep an existing good one unless the user wants a new one.
    current = str((config.get("lan") or {}).get("pin") or "")
    pin = current if valid_pin(current) else None
    if pin and not ask_yes("আগের PIN-টাই থাকবে? (নতুন বসাতে n)", default=True):
        pin = None
    if not pin:
        if ask_yes("NAssistant নিজে একটা 6-সংখ্যার PIN বানিয়ে দেবে?"):
            pin = generate_pin()
            print(f"\n🔐 তোমার PIN: {pin}")
            print("   এটা লিখে রাখো — phone থেকে ঢুকতে লাগবে, "
                  "আর দেখানো হবে না।")
        else:
            while True:
                try:
                    pin = getpass.getpass("নিজের PIN দাও (কমপক্ষে 4 সংখ্যা, "
                                          "1234 চলবে না): ").strip()
                    again = getpass.getpass("আবার একই PIN দাও: ").strip()
                except (EOFError, KeyboardInterrupt):
                    pin = ""
                    break
                if valid_pin(pin) and pin == again:
                    break
                print("PIN মেলেনি বা খুব সহজ। আবার চেষ্টা করো।")
    if not pin:
        print("PIN ছাড়া phone mode চালু করা নিরাপদ নয়, বাদ দিলাম।")
        return config
    config = apply_settings(config, pin=pin, enable_lan=True)

    lan_ip = detect_lan_ip()
    if not lan_ip:
        print("তোমার WiFi-র IP বুঝতে পারলাম না। ipconfig চালিয়ে "
              "IPv4 address দেখে NOTE.txt-র mkcert ধাপগুলো করো।")
        return config
    print(f"\nতোমার PC-র WiFi ঠিকানা: {lan_ip}")

    mkcert = find_mkcert()
    if not mkcert and ask_yes("HTTPS certificate-এর জন্য mkcert install "
                              "করবো? (winget, একবারই)", default=True):
        print("winget install FiloSottile.mkcert চলছে...")
        subprocess.run(["winget", "install", "--id",
                        "FiloSottile.mkcert", "-e",
                        "--accept-source-agreements",
                        "--accept-package-agreements"], check=False)
        mkcert = find_mkcert()
    if not mkcert:
        print("mkcert পেলাম না — certificate ছাড়া phone-এর mic চলবে না "
              "(typed command চলবে)। পরে NOTE.txt ধরে করে নিও।")
        return config

    print("Local certificate authority বসাচ্ছি (mkcert -install)...")
    subprocess.run([mkcert, "-install"], check=False)
    certs_dir = BASE_DIR / "certs"
    certs_dir.mkdir(exist_ok=True)
    result = subprocess.run(mkcert_command(mkcert, lan_ip, certs_dir),
                            check=False)
    if result.returncode != 0:
        print("Certificate বানানো গেল না। NOTE.txt-র mkcert ধাপগুলো দেখো।")
        return config
    caroot = subprocess.run([mkcert, "-CAROOT"], capture_output=True,
                            text=True, check=False).stdout.strip()
    print(phone_ca_steps(caroot or "%LOCALAPPDATA%\\mkcert", lan_ip,
                         int(config.get("port", 8765))))
    return config


if __name__ == "__main__":
    raise SystemExit(main())
