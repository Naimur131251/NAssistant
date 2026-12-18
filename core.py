"""Jarvis core: command parser (Bangla / English / Banglish),
safety levels (green / yellow / red), confirmation flow, emergency stop.

Phase 2: phone voice feeds transcribed text into JarvisCore.handle()
through handle_voice(), and replies are spoken on the PC speaker.
Phase 3 local AI will handle unknown commands; remote access will
call the same API through a private tunnel.
"""
import os
import re
import secrets
import tempfile
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from voice import Speaker, Transcriber, VoiceUnavailable

GREEN, YELLOW, RED = "green", "yellow", "red"

RED_PATTERNS = [
    ("delete", "স্থায়ীভাবে file delete করা"),
    ("muche", "স্থায়ীভাবে file delete করা"),
    ("মুছে", "স্থায়ীভাবে file delete করা"),
    ("ডিলিট", "স্থায়ীভাবে file delete করা"),
    ("format", "Drive format করা"),
    ("ফরম্যাট", "Drive format করা"),
    ("password", "Password নিয়ে কাজ করা"),
    ("পাসওয়ার্ড", "Password নিয়ে কাজ করা"),
    ("otp", "OTP নিয়ে কাজ করা"),
    ("ওটিপি", "OTP নিয়ে কাজ করা"),
    ("bkash", "bKash/payment-এর কাজ"),
    ("বিকাশ", "bKash/payment-এর কাজ"),
    ("payment", "Payment-এর কাজ"),
    ("পেমেন্ট", "Payment-এর কাজ"),
    ("bank", "Bank-এর কাজ"),
    ("ব্যাংক", "Bank-এর কাজ"),
    ("registry", "Registry বদলানো"),
    ("রেজিস্ট্রি", "Registry বদলানো"),
    ("system32", "System file বদলানো"),
]

OPEN_WORDS = ["kholo", "khol", "open", "chalao", "chalu", "খোলো", "খুলো", "চালাও", "ওপেন"]
CLOSE_WORDS = ["bondho", "close", "kill", "বন্ধ", "ক্লোজ"]
CONFIRM_TTL_SECONDS = 60


def normalize(text):
    text = (text or "").strip().lower()
    text = re.sub(r"[।.!?]+$", "", text)
    text = text.replace("jarvis,", "").replace("jarvis", "", 1).strip(" ,")
    return re.sub(r"\s+", " ", text)


class Intent:
    def __init__(self, action, level=GREEN, args=None, label=""):
        self.action = action
        self.level = level
        self.args = args or {}
        self.label = label or action


class JarvisCore:
    def __init__(self, config, storage, executor, transcriber=None, speaker=None):
        self.config = config
        self.storage = storage
        self.executor = executor
        self.transcriber = transcriber or Transcriber(config)
        self.speaker = speaker or Speaker(config, dry_run=executor.dry_run)
        self.paused = False
        self._pending = {}  # id -> (intent, raw_text, expires_at, speak)

    # ------------------------------------------------------------------
    # Parsing
    # ------------------------------------------------------------------
    def _find_alias(self, text, section):
        """Longest alias match wins, so 'vs code' beats 'code' style clashes."""
        best = None
        for key, item in self.config.get(section, {}).items():
            for alias in item.get("aliases", [key]):
                if alias.lower() in text:
                    if best is None or len(alias) > len(best[1]):
                        best = (key, alias.lower())
        return best[0] if best else None

    def parse(self, raw_text):
        text = normalize(raw_text)
        if not text:
            return Intent("unknown", GREEN, label="খালি command")

        for needle, label in RED_PATTERNS:
            if needle in text:
                return Intent("red_blocked", RED, {"what": label}, label)

        if text in {"stop", "থামো", "thamо", "thamo", "emergency stop", "বন্ধ থাকো"}:
            return Intent("stop", GREEN, label="Emergency stop")
        if text in {"resume", "chalu koro", "চালু করো", "আবার চালু করো", "start"}:
            return Intent("resume", GREEN, label="আবার চালু করা")
        if text in {"help", "সাহায্য", "ki ki korte paro", "কী কী করতে পারো"}:
            return Intent("help", GREEN, label="সাহায্য")
        if any(w in text for w in ["voice test", "ভয়েস টেস্ট", "kotha bolo", "কথা বলো"]):
            return Intent("voice_test", GREEN, label="Voice test")
        if any(w in text for w in ["somoy", "সময়", "time", "কয়টা বাজে", "koyta baje"]):
            return Intent("time", GREEN, label="সময় বলা")
        if any(w in text for w in ["tarikh", "তারিখ", "date", "ajke ki bar", "আজকে কী বার"]):
            return Intent("date", GREEN, label="তারিখ বলা")
        if any(w in text for w in ["system info", "সিস্টেম ইনফো", "pc info", "ram koto"]):
            return Intent("system_info", GREEN, label="System info")

        # Notes: "note rakho <text>" / "নোট রাখো <text>" (keep original casing)
        note_match = re.match(
            r"(?:note rakho|note koro|নোট রাখো|নোট করো)\s+(.+)",
            (raw_text or "").strip(), re.IGNORECASE,
        )
        if note_match:
            return Intent("note_add", GREEN, {"text": note_match.group(1).strip()}, "Note রাখা")
        if any(w in text for w in ["note dekhao", "notes", "নোট দেখাও", "নোটগুলো"]):
            return Intent("note_list", GREEN, label="Note দেখানো")

        # File search: "file khujo <name>" / "ফাইল খুঁজো <name>"
        search_match = re.match(
            r"(?:file khujo|file khuj|ফাইল খুঁজো|ফাইল খোঁজো)\s+(.+)", text
        )
        if search_match:
            return Intent(
                "file_search", GREEN, {"query": search_match.group(1).strip()}, "File খোঁজা"
            )

        if any(w in text for w in ["volume baraw", "volume barao", "volume up",
                                    "ভলিউম বাড়াও", "sound baraw"]):
            return Intent("volume_up", GREEN, label="Volume বাড়ানো")
        if any(w in text for w in ["volume komaw", "volume komao", "volume down",
                                    "ভলিউম কমাও", "sound komaw"]):
            return Intent("volume_down", GREEN, label="Volume কমানো")
        if "mute" in text or "মিউট" in text:
            return Intent("volume_mute", GREEN, label="Mute on/off")
        if "screenshot" in text or "স্ক্রিনশট" in text:
            return Intent("screenshot", GREEN, label="Screenshot নেওয়া")
        if any(w in text for w in ["pc lock", "lock koro", "লক করো", "lock"]):
            return Intent("lock", GREEN, label="PC lock করা")

        # Yellow: power
        if any(w in text for w in ["shutdown", "shut down", "pc off", "শাটডাউন"]):
            return Intent("power", YELLOW, {"kind": "shutdown"}, "PC shutdown করা")
        if any(w in text for w in ["restart", "রিস্টার্ট"]):
            return Intent("power", YELLOW, {"kind": "restart"}, "PC restart করা")
        if any(w in text for w in ["sleep", "ঘুম পাড়াও", "স্লিপ"]):
            return Intent("power", YELLOW, {"kind": "sleep"}, "PC sleep-এ পাঠানো")

        # Yellow: allowlisted terminal command
        for allowed in self.config.get("allowed_commands", []):
            if allowed.lower() in text:
                return Intent(
                    "run_command", YELLOW, {"command": allowed},
                    f"Command চালানো: {allowed}",
                )

        # Close an app (yellow) before search/open, so "chrome bondho koro"
        # is never read as a search or an open.
        if any(w in text for w in CLOSE_WORDS):
            app_key = self._find_alias(text, "apps")
            if app_key:
                label = self.config["apps"][app_key]["label"]
                return Intent("close_app", YELLOW, {"app": app_key}, f"{label} বন্ধ করা")

        if any(w in text for w in CLOSE_WORDS) and self._find_alias(text, "websites"):
            return Intent("close_website", GREEN, label="Website বন্ধ করা")

        # Search on Google / YouTube: "google e <q> search koro", "youtube e <q> chalao"
        yt = re.match(r"(?:youtube|ইউটিউব)(?:\s*[- ]?e|তে)?\s+(.+?)(?:\s+(?:chalao|search koro|চালাও|খোঁজো))?$", text)
        if yt and yt.group(1).strip() and not any(
            w == yt.group(1).strip() for w in OPEN_WORDS
        ):
            query = yt.group(1).strip()
            url = "https://www.youtube.com/results?search_query=" + urllib.parse.quote_plus(query)
            return Intent("open_url", GREEN, {"url": url, "label": f"YouTube-এ '{query}'"}, "YouTube search")
        gg = re.match(r"(?:google|গুগল)(?:\s*[- ]?e|তে)?\s+(.+?)(?:\s+(?:search koro|search|খোঁজো|সার্চ করো))?$", text)
        if gg and gg.group(1).strip() and gg.group(1).strip() not in OPEN_WORDS:
            query = gg.group(1).strip()
            url = "https://www.google.com/search?q=" + urllib.parse.quote_plus(query)
            return Intent("open_url", GREEN, {"url": url, "label": f"Google-এ '{query}'"}, "Google search")

        # Open website, then open app.
        site_key = self._find_alias(text, "websites")
        if site_key and any(w in text for w in OPEN_WORDS + ["e jao", "তে যাও"]):
            site = self.config["websites"][site_key]
            return Intent(
                "open_url", GREEN, {"url": site["url"], "label": site["label"]},
                f"{site['label']} খোলা",
            )
        app_key = self._find_alias(text, "apps")
        if app_key and any(w in text for w in OPEN_WORDS):
            label = self.config["apps"][app_key]["label"]
            return Intent("open_app", GREEN, {"app": app_key}, f"{label} খোলা")
        # Bare name also opens, e.g. just "chrome" or "niconhub".
        if site_key and text in [a.lower() for a in self.config["websites"][site_key]["aliases"]]:
            site = self.config["websites"][site_key]
            return Intent("open_url", GREEN, {"url": site["url"], "label": site["label"]},
                          f"{site['label']} খোলা")
        if app_key and text in [a.lower() for a in self.config["apps"][app_key]["aliases"]]:
            label = self.config["apps"][app_key]["label"]
            return Intent("open_app", GREEN, {"app": app_key}, f"{label} খোলা")

        return Intent("unknown", GREEN, label="বুঝতে পারিনি")

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def _execute(self, intent):
        action, args = intent.action, intent.args
        ex = self.executor
        if action == "help":
            return (
                "আমি যা করতে পারি:\n"
                "• App খোলা: vs code kholo, chrome kholo, obs kholo\n"
                "• Website: youtube kholo, niconhub kholo, rpl kholo\n"
                "• Search: google e react search koro, youtube e gan chalao\n"
                "• volume baraw / komaw, mute koro, screenshot nao, pc lock koro\n"
                "• somoy koto, ajke tarikh koto, system info dao\n"
                "• file khujo <নাম>, note rakho <লেখা>, note dekhao\n"
                "• shutdown/restart/sleep, app bondho, npm run dev — এগুলোতে আগে জিজ্ঞেস করবো\n"
                "• stop বললে থামবো, resume বললে আবার চালু হবো\n"
                "• Phone থেকে mic button চেপে voice commandও দিতে পারো, "
                "উত্তর PC speaker-এ বলবো (voice test লিখলে আমার voice শুনতে পাবে)"
            )
        if action == "voice_test":
            return Speaker.TEST_PHRASE
        if action == "time":
            return "এখন সময় " + datetime.now().strftime("%I:%M %p") + "।"
        if action == "date":
            return "আজকে " + datetime.now().strftime("%d %B %Y, %A") + "।"
        if action == "system_info":
            return ex.system_info()
        if action == "note_add":
            self.storage.add_note(args["text"])
            return f"Note রেখে দিলাম: {args['text']}"
        if action == "note_list":
            notes = self.storage.list_notes()
            if not notes:
                return "কোনো note রাখা নেই। 'note rakho <লেখা>' বললেই রেখে দেবো।"
            return "\n".join(f"• {n['text']}  ({n['created_at'][:16]})" for n in notes)
        if action == "file_search":
            results = ex.search_files(args["query"])
            if not results:
                return f"'{args['query']}' নামে কোনো file পেলাম না (অনুমতি দেওয়া folder-গুলোতে খুঁজেছি)।"
            return f"{len(results)}টা file পেলাম:\n" + "\n".join(results)
        if action == "volume_up":
            return ex.volume_up()
        if action == "volume_down":
            return ex.volume_down()
        if action == "volume_mute":
            return ex.volume_mute()
        if action == "screenshot":
            return ex.screenshot()
        if action == "lock":
            return ex.lock_pc()
        if action == "power":
            return ex.power(args["kind"])
        if action == "open_app":
            return ex.open_app(args["app"])
        if action == "close_app":
            return ex.close_app(args["app"])
        if action == "open_url":
            return ex.open_website(args["url"], args["label"])
        if action == "run_command":
            return ex.run_command(args["command"])
        if action == "close_website":
            return "Browser-এর tab আমি বন্ধ করতে পারি না, tab-টা তুমি নিজে বন্ধ করো।"
        return "এটা বুঝতে পারলাম না। 'help' লিখলে আমি কী কী পারি দেখতে পাবে।"

    def _maybe_speak(self, message, speak):
        if speak and self.speaker is not None:
            self.speaker.speak(message)

    # ------------------------------------------------------------------
    # Public API used by the web server (and later voice/remote phases)
    # ------------------------------------------------------------------
    def handle(self, raw_text, speak=False):
        intent = self.parse(raw_text)

        speak = speak or intent.action == "voice_test" or (
            self.speaker is not None and self.speaker.speak_typed
        )
        if intent.action == "stop":
            return self.stop(raw_text)
        if intent.action == "resume":
            self.paused = False
            message = "আবার চালু হলাম। এখন command দিতে পারো।"
            self._maybe_speak(message, speak)
            self.storage.log(raw_text, GREEN, message)
            return {"ok": True, "level": GREEN, "message": message, "paused": False}

        if self.paused:
            message = "Jarvis এখন থামানো আছে (emergency stop)। চালু করতে 'resume' লেখো।"
            self._maybe_speak(message, speak)
            self.storage.log(raw_text, intent.level, message)
            return {"ok": False, "level": intent.level, "message": message, "paused": True}

        if intent.level == RED:
            message = (
                f"এটা আমি করবো না: {intent.args['what']}। "
                "নিরাপত্তার জন্য এই কাজগুলো Jarvis-এর বাইরে রাখা হয়েছে, "
                "দরকার হলে তুমি নিজে করো।"
            )
            self._maybe_speak(message, speak)
            self.storage.log(raw_text, RED, message)
            return {"ok": False, "level": RED, "message": message, "paused": False}

        if intent.level == YELLOW:
            confirm_id = secrets.token_hex(8)
            self._pending[confirm_id] = (
                intent, raw_text, time.time() + CONFIRM_TTL_SECONDS, speak,
            )
            message = f"নিশ্চিত তো? আমি এখন {intent.label} করবো।"
            self._maybe_speak(message, speak)
            self.storage.log(raw_text, YELLOW, "অনুমতির অপেক্ষায়: " + intent.label)
            return {
                "ok": True, "level": YELLOW, "message": message,
                "confirmation_id": confirm_id, "paused": False,
            }

        message = self._execute(intent)
        self._maybe_speak(message, speak)
        self.storage.log(raw_text, GREEN, message)
        return {"ok": True, "level": GREEN, "message": message, "paused": False}

    def confirm(self, confirm_id, accept):
        entry = self._pending.pop(confirm_id, None)
        if entry is None:
            return {"ok": False, "level": YELLOW,
                    "message": "এই অনুমতির অনুরোধটা আর নেই, আবার command দাও।"}
        intent, raw_text, expires_at = entry[0], entry[1], entry[2]
        speak = entry[3] if len(entry) > 3 else False
        if time.time() > expires_at:
            message = "সময় শেষ হয়ে গেছে, কাজটা করিনি। আবার command দাও।"
            self.storage.log(raw_text, YELLOW, message)
            return {"ok": False, "level": YELLOW, "message": message}
        if not accept:
            message = f"ঠিক আছে, {intent.label} করলাম না।"
            self._maybe_speak(message, speak)
            self.storage.log(raw_text, YELLOW, message)
            return {"ok": True, "level": YELLOW, "message": message}
        if self.paused:
            message = "Jarvis থামানো আছে, কাজটা করিনি। আগে 'resume' লেখো।"
            self.storage.log(raw_text, YELLOW, message)
            return {"ok": False, "level": YELLOW, "message": message}
        message = self._execute(intent)
        self._maybe_speak(message, speak)
        self.storage.log(raw_text, YELLOW, "অনুমতি পেয়ে করা হলো: " + message)
        return {"ok": True, "level": YELLOW, "message": message}

    def stop(self, raw_text="stop"):
        if self.speaker is not None:
            self.speaker.stop()
        self._pending.clear()
        self.paused = True
        message = "Emergency stop: সব command থামিয়ে দিলাম। চালু করতে 'resume' লেখো।"
        self.storage.log(raw_text, GREEN, message)
        return {"ok": True, "level": GREEN, "message": message, "paused": True}

    def handle_voice(self, audio_bytes, suffix=".webm"):
        """Phone voice: transcribe locally, run as command, speak reply.

        The temp audio file is always deleted right after transcription.
        """
        if suffix not in {".webm", ".mp4", ".m4a", ".ogg", ".wav", ".mp3"}:
            suffix = ".webm"
        tmp_dir = Path(__file__).resolve().parent / "data" / "tmp"
        tmp_dir.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=tmp_dir, suffix=suffix)
        try:
            with os.fdopen(fd, "wb") as f:
                f.write(audio_bytes)
            try:
                transcript = self.transcriber.transcribe(tmp_name)
            except VoiceUnavailable as exc:
                message = str(exc)
                self.storage.log("[voice]", GREEN, message)
                return {"ok": False, "level": GREEN, "transcript": "",
                        "message": message, "paused": self.paused}
        finally:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
        if not transcript:
            message = "কথাটা শুনতে পেলাম না। Mic-এর কাছে মুখ নিয়ে আবার বলো।"
            self._maybe_speak(message, True)
            self.storage.log("[voice]", GREEN, message)
            return {"ok": False, "level": GREEN, "transcript": "",
                    "message": message, "paused": self.paused}
        result = self.handle(transcript, speak=True)
        result["transcript"] = transcript
        return result

    def status(self):
        return {
            "paused": self.paused,
            "dry_run": self.executor.dry_run,
            "pending_confirmations": len(self._pending),
            "voice_model": self.transcriber.model_name,
            "tts_mode": self.speaker.mode,
        }
