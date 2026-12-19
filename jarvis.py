"""NAssistant Phase 4+5 — PC work, reminders, backup, phone Bangla voice, remote-ready.

Default: binds to 127.0.0.1 only, nothing outside this PC can reach it.
Phone mode (config lan.enabled) binds the home WiFi with HTTPS and a
PIN for every non-localhost API request. No telemetry, no cloud calls:
speech-to-text (faster-whisper), voice reply (Windows SAPI) and the
AI brain (Ollama + a small local model) all run on this PC. The only
internet touches are the one-time model/pip downloads and opening a
website in your browser when you command it.

Run:  python jarvis.py
Test: JARVIS_DRY_RUN=1 python jarvis.py
"""
import hmac
import json
import os
import socket
import ssl
import sys
import threading
import time
import urllib.request
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

from actions import ActionExecutor
from core import JarvisCore
from storage import Storage

BASE_DIR = Path(__file__).resolve().parent

# Safe defaults so an old config.json works unchanged and a fresh
# download works out of the box: LAN stays OFF until the owner turns
# it on and sets their own PIN, the optional AI brain stays OFF until
# Ollama is installed, and the only default project is a generic
# example you point at your own folder in config.json.
DEFAULT_PROJECTS = {
    "my-project": {
        "label": "My Project",
        "path": "~/Documents/my-project",
        "aliases": ["my project", "amar project", "আমার প্রজেক্ট"],
        "dev_command": "npm run dev",
    },
}

CONFIG_DEFAULTS = {
    "ui": {"theme": "dark", "language": "bn"},
    "voice": {"model": "base", "language": "auto", "beam_size": 3,
              "max_audio_mb": 10},
    "tts": {"mode": "sapi", "voice": "", "rate": 0,
            "speak_typed_commands": False, "phone_voice": True},
    "projects": DEFAULT_PROJECTS,
    "routine": {"apps": ["vscode", "chrome"], "sites": ["github"],
                "close_apps": ["chrome"]},
    "tray": {"enabled": False},
    "backup": {"folder": "~/Documents/NAssistantBackup"},
    "lan": {"enabled": False, "pin": "CHANGE-ME",
            "cert_file": "certs/jarvis.pem", "key_file": "certs/jarvis-key.pem"},
    "ai": {"enabled": False, "model": "qwen2.5:3b",
           "url": "http://127.0.0.1:11434", "max_tokens": 220,
           "temperature": 0.4, "timeout_seconds": 180,
           "history_turns": 6, "keep_alive": "30m"},
}
BLOCKED_PINS = {"", "CHANGE-ME", "1234", "0000", "1111", "password"}


def ensure_config(base_dir=None):
    """Create config.json on first run; never overwrite an existing one.

    Copies config.example.json when present, otherwise writes the safe
    built-in defaults. Returns (path, created_bool).
    """
    base = Path(base_dir) if base_dir else BASE_DIR
    target = base / "config.json"
    if target.is_file():
        return target, False
    example = base / "config.example.json"
    if example.is_file():
        target.write_bytes(example.read_bytes())
    else:
        minimal = {"owner_name": "", "port": 8765,
                   "apps": {}, "websites": {}}
        for section, defaults in CONFIG_DEFAULTS.items():
            minimal[section] = json.loads(json.dumps(defaults))
        target.write_text(json.dumps(minimal, ensure_ascii=False, indent=2),
                          encoding="utf-8")
    print("NAssistant first run: config.json তৈরি করে দিলাম।")
    print("Desktop-এর NAssistant icon বা start.bat দিয়ে চালাও, তারপর "
          "http://127.0.0.1:8765 খোলো।")
    print("Phone voice চাইলে setup.bat আবার চালিয়ে phone mode বেছে নাও, "
          "বা NOTE.txt দেখো।")
    return target, True


def load_config(base_dir=None):
    path, _created = ensure_config(base_dir)
    with open(path, encoding="utf-8") as f:
        config = json.load(f)
    config.setdefault("owner_name", "")
    config.setdefault("apps", {})
    config.setdefault("websites", {})
    for section, defaults in CONFIG_DEFAULTS.items():
        merged = dict(defaults)
        merged.update(config.get(section) or {})
        config[section] = merged
    # UI choices: only known values, anything else falls back safely.
    if config["ui"].get("theme") not in ("dark", "light"):
        config["ui"]["theme"] = "dark"
    if config["ui"].get("language") not in ("bn", "en", "banglish"):
        config["ui"]["language"] = "bn"
    # Environment overrides (handy for tests / one-off runs).
    if os.environ.get("JARVIS_LAN") == "1":
        config["lan"]["enabled"] = True
    if os.environ.get("JARVIS_PIN"):
        config["lan"]["pin"] = os.environ["JARVIS_PIN"]
    return config


def save_ui_settings(config, theme=None, language=None, base_dir=None):
    """Persist UI theme/language to config.json; returns the ui dict.

    Only the ui section is touched — PIN, projects and every other
    setting stay exactly as they were. Invalid values are ignored.
    """
    ui = config.setdefault("ui", {"theme": "dark", "language": "bn"})
    if theme in ("dark", "light"):
        ui["theme"] = theme
    if language in ("bn", "en", "banglish"):
        ui["language"] = language
    base = Path(base_dir) if base_dir else BASE_DIR
    path = base / "config.json"
    try:
        saved = json.loads(path.read_text(encoding="utf-8")) \
            if path.is_file() else {}
    except (ValueError, UnicodeDecodeError):
        saved = {}
    saved_ui = dict(saved.get("ui") or {})
    saved_ui.update(ui)
    saved["ui"] = saved_ui
    path.write_text(json.dumps(saved, ensure_ascii=False, indent=2) + "\n",
                    encoding="utf-8")
    return ui


def lan_problem(config):
    """Return a Bangla problem string if LAN mode is unsafe, else None."""
    lan = config.get("lan", {})
    if not lan.get("enabled"):
        return None
    pin = str(lan.get("pin", ""))
    if pin in BLOCKED_PINS or len(pin) < 4:
        return (
            "Phone mode (LAN) চালু করা যাচ্ছে না: config.json-এ lan.pin-এ "
            "নিজের একটা PIN বসাও (কমপক্ষে 4 সংখ্যা, 1234 চলবে না)। "
            "PIN ছাড়া বাসার WiFi-তে NAssistant খুলে দেওয়া নিরাপদ নয়।"
        )
    return None


class PinLimiter:
    """Per-IP failed-PIN rate limit: 5 fails -> 60s lock."""

    def __init__(self, max_fails=5, lock_seconds=60):
        self.max_fails = max_fails
        self.lock_seconds = lock_seconds
        self._fails = {}  # ip -> (count, locked_until)
        self._lock = threading.Lock()

    def check(self, ip, provided, expected):
        """Return 'ok', 'wrong', or 'locked'."""
        now = time.time()
        with self._lock:
            count, locked_until = self._fails.get(ip, (0, 0))
            if locked_until > now:
                return "locked"
            if provided and hmac.compare_digest(str(provided), str(expected)):
                self._fails.pop(ip, None)
                return "ok"
            count += 1
            if count >= self.max_fails:
                self._fails[ip] = (0, now + self.lock_seconds)
                return "locked"
            self._fails[ip] = (count, 0)
            return "wrong"


def is_localhost(ip):
    return ip in ("127.0.0.1", "::1", "localhost")


def make_core(config=None, db_path=None, dry_run=False, transcriber=None,
              speaker=None, brain=None):
    config = config or load_config()
    storage = Storage(db_path or (BASE_DIR / "data" / "jarvis.db"))
    executor = ActionExecutor(config, dry_run=dry_run, base_dir=BASE_DIR)
    return JarvisCore(config, storage, executor,
                      transcriber=transcriber, speaker=speaker, brain=brain)


AUDIO_SUFFIXES = {
    "audio/webm": ".webm", "audio/ogg": ".ogg", "audio/mp4": ".mp4",
    "audio/x-m4a": ".m4a", "audio/mpeg": ".mp3", "audio/wav": ".wav",
    "audio/x-wav": ".wav",
}


def make_handler(core, config=None, pin_limiter=None, test_client_ip=None):
    config = config or core.config
    limiter = pin_limiter or PinLimiter()
    # UI + logo are read fresh on every request and sent no-cache:
    # replacing ui.html/logo files must show immediately, never a
    # browser-cached old version (that once kept a black-bg logo
    # on screen for a day via a long max-age).
    logo_types = {"/logo.png": "image/png",
                  "/logo.svg": "image/svg+xml",
                  "/logo-animated.svg": "image/svg+xml"}
    max_audio = int(config.get("voice", {}).get("max_audio_mb", 10)) * 1024 * 1024

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep console clean; log lives in SQLite
            pass

        def _client_ip(self):
            return test_client_ip or self.client_address[0]

        def _source(self):
            """LAN/Tailscale client = phone; localhost = PC."""
            return "pc" if is_localhost(self._client_ip()) else "phone"

        def _phone_voice_ok(self):
            # UI sets this only when a LOCAL Bengali voice exists on the
            # phone, so reply text never goes to a cloud TTS voice.
            return self.headers.get("X-Jarvis-Phone-Voice", "") == "1"

        def _authorized(self):
            """Localhost is PIN-free; LAN clients need the PIN header."""
            if not config.get("lan", {}).get("enabled"):
                return True
            ip = self._client_ip()
            if is_localhost(ip):
                return True
            result = limiter.check(
                ip, self.headers.get("X-Jarvis-Pin", ""),
                config["lan"].get("pin", ""),
            )
            if result == "ok":
                return True
            if result == "locked":
                self._send_json(
                    {"ok": False, "message": "অনেকবার ভুল PIN দেওয়া হয়েছে। "
                                             "1 মিনিট পর আবার চেষ্টা করো।"}, 429)
            else:
                self._send_json(
                    {"ok": False, "message": "PIN লাগবে। NAssistant-এর PIN দাও।"}, 401)
            return False

        def _send_json(self, payload, status=200):
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self):
            length = int(self.headers.get("Content-Length") or 0)
            if not length:
                return {}
            try:
                return json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                return {}

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = (BASE_DIR / "ui.html").read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path in logo_types:
                _path = BASE_DIR / parsed.path.lstrip("/")
                if not _path.exists():
                    self.send_response(404)
                    self.end_headers()
                    return
                body = _path.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", logo_types[parsed.path])
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path.startswith("/api/"):
                if not self._authorized():
                    return
                if parsed.path == "/api/status":
                    status = core.status()
                    status["lan_enabled"] = bool(
                        config.get("lan", {}).get("enabled"))
                    status["lan_ip"] = _lan_ip()
                    status["tailscale_ip"] = _tailscale_ip()
                    self._send_json(status)
                elif parsed.path == "/api/logs":
                    limit = int(parse_qs(parsed.query).get("limit", ["50"])[0])
                    self._send_json(core.storage.list_logs(max(1, min(limit, 200))))
                elif parsed.path == "/api/notes":
                    self._send_json(core.storage.list_notes())
                else:
                    self._send_json({"ok": False, "message": "পাওয়া যায়নি"}, 404)
            else:
                self._send_json({"ok": False, "message": "পাওয়া যায়নি"}, 404)

        def do_POST(self):
            parsed = urlparse(self.path)
            if not parsed.path.startswith("/api/"):
                self._send_json({"ok": False, "message": "পাওয়া যায়নি"}, 404)
                return
            if not self._authorized():
                return
            if parsed.path == "/api/voice":
                self._handle_voice()
                return
            data = self._read_json()
            if parsed.path == "/api/command":
                self._send_json(core.handle(
                    str(data.get("text", "")), source=self._source(),
                    phone_voice_ok=self._phone_voice_ok()))
            elif parsed.path == "/api/settings":
                ui = save_ui_settings(config, theme=data.get("theme"),
                                      language=data.get("language"))
                self._send_json({"ok": True, "ui": ui})
            elif parsed.path == "/api/confirm":
                self._send_json(core.confirm(str(data.get("id", "")), bool(data.get("accept"))))
            elif parsed.path == "/api/stop":
                self._send_json(core.stop())
            elif parsed.path == "/api/resume":
                self._send_json(core.handle("resume"))
            else:
                self._send_json({"ok": False, "message": "পাওয়া যায়নি"}, 404)

        def _handle_voice(self):
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0:
                self._send_json({"ok": False, "transcript": "",
                                 "message": "কোনো voice পেলাম না। আবার বলো।"}, 400)
                return
            if length > max_audio:
                # Drain the body first so the client gets the 413
                # instead of a broken pipe while still sending.
                remaining = length
                while remaining > 0:
                    chunk = self.rfile.read(min(65536, remaining))
                    if not chunk:
                        break
                    remaining -= len(chunk)
                self._send_json(
                    {"ok": False, "transcript": "",
                     "message": "Voice-টা অনেক বড়। 60 সেকেন্ডের মধ্যে "
                                "ছোট করে বলো।"}, 413)
                return
            audio = self.rfile.read(length)
            content_type = (self.headers.get("Content-Type") or "").split(";")[0].strip()
            suffix = AUDIO_SUFFIXES.get(content_type, ".webm")
            self._send_json(core.handle_voice(
                audio, suffix, phone_voice_ok=self._phone_voice_ok()))

    return Handler


def _tailscale_ip():
    """Tailscale assigns 100.64.0.0/10 addresses; hint only, no network."""
    try:
        for info in socket.getaddrinfo(socket.gethostname(), None,
                                       socket.AF_INET):
            ip = info[4][0]
            first, second = ip.split(".")[:2]
            if first == "100" and 64 <= int(second) <= 127:
                return ip
    except (OSError, ValueError):
        pass
    return None


def _lan_ip():
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.connect(("8.8.8.8", 80))  # no packet sent; picks LAN iface
            return sock.getsockname()[0]
    except OSError:
        return None


def main():
    # Bat chara terminal theke chalaleo Bangla lekha jeno na bhenge jay.
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    config = load_config()
    problem = lan_problem(config)
    if problem:
        print(problem)
        return
    port = int(os.environ.get("JARVIS_PORT") or config.get("port", 8765))
    lan_enabled = bool(config.get("lan", {}).get("enabled"))
    bind_host = "0.0.0.0" if lan_enabled else "127.0.0.1"

    cert_file = BASE_DIR / config["lan"].get("cert_file", "")
    key_file = BASE_DIR / config["lan"].get("key_file", "")
    use_https = lan_enabled and cert_file.is_file() and key_file.is_file()
    scheme = "https" if use_https else "http"
    url = f"{scheme}://127.0.0.1:{port}"

    core = make_core(config)
    try:
        server = ThreadingHTTPServer((bind_host, port), make_handler(core, config))
    except OSError:
        # Port busy: NAssistant already running thakle setai khule dao,
        # onno kichu thakle porishkar kore bolo, traceback na.
        try:
            ctx = ssl._create_unverified_context() if use_https else None
            with urllib.request.urlopen(url + "/api/status", timeout=1,
                                        context=ctx) as resp:
                already = resp.status == 200
        except Exception:
            already = False
        if already:
            print(f"NAssistant আগেই চালু আছে: {url}")
            if os.environ.get("JARVIS_NO_BROWSER") != "1":
                webbrowser.open(url)
        else:
            print(f"Port {port} অন্য কিছু ব্যবহার করছে।")
            print("config.json-এ port বদলে দাও (যেমন 8766), তারপর আবার চালাও।")
        return

    if use_https:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(certfile=cert_file, keyfile=key_file)
        server.socket = context.wrap_socket(server.socket, server_side=True)

    print(f"NAssistant চালু হয়েছে: {url}")
    if lan_enabled:
        ip = _lan_ip()
        if ip:
            print(f"Phone থেকে (একই WiFi): {scheme}://{ip}:{port}  — PIN লাগবে")
        if not use_https:
            print("সতর্কতা: HTTPS certificate পাইনি, তাই phone-এর mic চলবে না "
                  "(typed command চলবে)। NOTE.txt-র mkcert ধাপগুলো করো।")
    core.start_reminder_thread()
    if (config.get("tray") or {}).get("enabled"):
        try:
            from tray import start_tray
            if start_tray(core, url):
                print("Tray icon চালু হয়েছে (ঘড়ির পাশে)।")
            else:
                print("Tray icon চালু করা গেল না, NAssistant এমনিতেই চলবে।")
        except Exception:
            print("Tray icon চালু করা গেল না, NAssistant এমনিতেই চলবে।")
    print("বন্ধ করতে এই window-তে Ctrl+C চাপো।")
    if os.environ.get("JARVIS_NO_BROWSER") != "1":
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nNAssistant বন্ধ হলো।")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
