"""NAssistant core: command parser (Bangla / English / Banglish),
safety levels (green / yellow / red), confirmation flow, emergency stop.

Phase 2: phone voice feeds transcribed text into JarvisCore.handle()
through handle_voice(), and replies are spoken on the PC speaker.
Phase 3: unknown text falls back to the local AI brain (brain.py,
Ollama on this PC) for an answer only — the brain never executes
actions, so safety levels stay exactly as they were. Remote access
will call the same API through a private tunnel.
"""
import os
import re
import secrets
import tempfile
import threading
import time
import urllib.parse
from datetime import datetime, timedelta
from pathlib import Path

from brain import Brain, BrainUnavailable
from voice import Speaker, Transcriber, VoiceUnavailable, shorten_for_speech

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

# Phase 4: known folders ("downloads kholo") -> (home subfolder, label)
KNOWN_FOLDERS = {
    "downloads": ("Downloads", "Downloads folder"),
    "download": ("Downloads", "Downloads folder"),
    "ডাউনলোড": ("Downloads", "Downloads folder"),
    "documents": ("Documents", "Documents folder"),
    "document": ("Documents", "Documents folder"),
    "ডকুমেন্ট": ("Documents", "Documents folder"),
    "desktop": ("Desktop", "Desktop"),
    "ডেস্কটপ": ("Desktop", "Desktop"),
    "pictures": ("Pictures", "Pictures folder"),
    "picture": ("Pictures", "Pictures folder"),
    "ছবি": ("Pictures", "Pictures folder"),
    "videos": ("Videos", "Videos folder"),
    "video": ("Videos", "Videos folder"),
    "ভিডিও": ("Videos", "Videos folder"),
    "music": ("Music", "Music folder"),
    "গান": ("Music", "Music folder"),
}
ORDINALS = {
    "prothom": 0, "first": 0, "1st": 0, "প্রথম": 0,
    "dwitiyo": 1, "ditiyo": 1, "second": 1, "2nd": 1, "দ্বিতীয়": 1,
    "tritiyo": 2, "third": 2, "3rd": 2, "তৃতীয়": 2,
    "choturtho": 3, "fourth": 3, "4th": 3, "চতুর্থ": 3,
    "ponchom": 4, "fifth": 4, "5th": 4, "পঞ্চম": 4,
}
_BN_DIGIT_MAP = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")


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
    def __init__(self, config, storage, executor, transcriber=None,
                 speaker=None, brain=None):
        self.config = config
        self.storage = storage
        self.executor = executor
        self.transcriber = transcriber or Transcriber(config)
        self.speaker = speaker or Speaker(config, dry_run=executor.dry_run)
        self.brain = brain or Brain(config)
        # Runtime toggle ('ai bondho' / 'ai chalu'); config sets the start.
        self.ai_enabled = bool(
            (config.get("ai") or {}).get("enabled", True))
        self.paused = False
        # id -> (intent, raw_text, expires_at, speak, source, phone_voice_ok)
        self._pending = {}
        self.last_search_results = []  # Phase 4: "prothom file ta kholo"
        self.last_reminder = None
        self._now = time.time  # injectable clock for reminder tests
        self._reminder_stop = threading.Event()
        self._reminder_thread = None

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

    def _find_project(self, text):
        """Project key whose alias appears in text (longest alias wins)."""
        best = None
        for key, item in (self.config.get("projects") or {}).items():
            for alias in item.get("aliases", [key]):
                if alias.lower() in text:
                    if best is None or len(alias) > len(best[1]):
                        best = (key, alias.lower())
        return best[0] if best else None

    @staticmethod
    def _to_int(value):
        try:
            return int(str(value).translate(_BN_DIGIT_MAP))
        except ValueError:
            return None

    def _parse_reminder(self, text, raw_text):
        """Reminder intent or None. Supports relative + kal/ajke clock."""
        remind_words = (r"(?:mone koriye dao|mone koriye dio|reminder dao|"
                        r"remind koro|মনে করিয়ে দাও|রিমাইন্ডার দাও|মনে করিয়ে দিও)")
        # "10 minute por mone koriye dao <text>" / "1 ghonta por reminder dao x"
        m = re.match(
            r"(\d+|[০-৯]+)\s*(second|sekend|সেকেন্ড|minute|minit|মিনিট|"
            r"ghonta|hour|ঘণ্টা)\s+(?:por|পরে|পর)\s+" + remind_words +
            r"\s+(.+)", text)
        if m:
            amount = self._to_int(m.group(1))
            unit = m.group(2)
            seconds = amount * (1 if unit in ("second", "sekend", "সেকেন্ড")
                                else 3600 if unit in ("ghonta", "hour", "ঘণ্টা")
                                else 60)
            return Intent("reminder_add", GREEN,
                          {"text": m.group(3).strip(),
                           "due_at": self._now() + seconds},
                          "Reminder বসানো")
        # "10 minute por <text> mone koriye dao"
        m = re.match(
            r"(\d+|[০-৯]+)\s*(second|sekend|সেকেন্ড|minute|minit|মিনিট|"
            r"ghonta|hour|ঘণ্টা)\s+(?:por|পরে|পর)\s+(.+?)\s+" + remind_words +
            r"$", text)
        if m:
            amount = self._to_int(m.group(1))
            unit = m.group(2)
            seconds = amount * (1 if unit in ("second", "sekend", "সেকেন্ড")
                                else 3600 if unit in ("ghonta", "hour", "ঘণ্টা")
                                else 60)
            return Intent("reminder_add", GREEN,
                          {"text": m.group(3).strip(),
                           "due_at": self._now() + seconds},
                          "Reminder বসানো")
        # "kal sokal 9 tay reminder dao <text>" / "ajke rat 9:30 tay ..."
        m = re.match(
            r"(kal|কাল|ajke|আজকে|aj|আজ)\s+"
            r"(sokal|সকাল|dupur|দুপুর|bikal|বিকাল|বিকেল|rat|রাত|sondha|সন্ধ্যা)?\s*"
            r"(\d{1,2}|[০-৯]{1,2})(?:[:.](\d{2}|[০-৯]{2}))?\s*"
            r"(?:tay|ta|টায়|টার সময়|টায়)\s+" + remind_words + r"\s+(.+)",
            text)
        if m:
            day_word, part = m.group(1), m.group(2) or ""
            hour = self._to_int(m.group(3))
            minute = self._to_int(m.group(4)) if m.group(4) else 0
            if hour is None or hour > 23 or minute > 59:
                return None
            if part in ("dupur", "দুপুর", "bikal", "বিকাল", "বিকেল",
                        "rat", "রাত", "sondha", "সন্ধ্যা") and hour < 12:
                hour += 12
            now_dt = datetime.fromtimestamp(self._now())
            due = now_dt.replace(hour=hour, minute=minute, second=0,
                                 microsecond=0)
            if day_word in ("kal", "কাল"):
                due += timedelta(days=1)
            elif due <= now_dt:
                due += timedelta(days=1)  # ajke but time passed -> tomorrow
            return Intent("reminder_add", GREEN,
                          {"text": m.group(5).strip(),
                           "due_at": due.timestamp()},
                          "Reminder বসানো")
        return None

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
        if text in {"brain test", "ai test", "ব্রেইন টেস্ট", "এআই টেস্ট"}:
            return Intent("brain_test", GREEN, label="AI brain test")
        if text in {"ai bondho", "brain bondho", "এআই বন্ধ", "ai off"}:
            return Intent("ai_off", GREEN, label="AI brain বন্ধ করা")
        if text in {"ai chalu", "brain chalu", "এআই চালু", "ai on"}:
            return Intent("ai_on", GREEN, label="AI brain চালু করা")
        # ---- Phase 4/5 PC-work commands (before time/search/open) ----
        if any(w in text for w in ["backup nao", "backup koro", "ব্যাকআপ নাও",
                                    "ব্যাকআপ করো"]):
            return Intent("backup", GREEN, label="Backup নেওয়া")
        if text in {"kaj suru koro", "kaj shuru koro", "কাজ শুরু করো",
                    "work start", "kaj suru"}:
            return Intent("routine_start", GREEN, label="কাজের routine চালু করা")
        if text in {"kaj sesh", "kaj shesh", "কাজ শেষ", "work end",
                    "kaj sesh koro", "kaj shesh koro"}:
            return Intent("routine_end", YELLOW, label="Routine-এর app বন্ধ করা")
        if any(w in text for w in ["reminder dekhao", "reminder gulo",
                                    "রিমাইন্ডার দেখাও", "reminder list"]):
            return Intent("reminder_list", GREEN, label="Reminder দেখানো")
        if any(w in text for w in ["reminder batil", "রিমাইন্ডার বাতিল",
                                    "reminder cancel"]):
            return Intent("reminder_cancel", GREEN, label="Reminder বাতিল করা")
        reminder = self._parse_reminder(text, raw_text)
        if reminder:
            return reminder
        if any(w in text for w in ["shutdown batil", "শাটডাউন বাতিল",
                                    "pc off batil", "shutdown cancel"]):
            return Intent("shutdown_cancel", GREEN, label="Shutdown timer বাতিল")
        timer = re.match(
            r"(\d+|[০-৯]+)\s*(minute|minit|মিনিট|ghonta|hour|ঘণ্টা)\s+"
            r"(?:por|পরে|পর)\s+(?:pc off|shutdown|শাটডাউন|pc bondho)", text)
        if timer:
            amount = self._to_int(timer.group(1))
            seconds = amount * (3600 if timer.group(2) in
                                ("ghonta", "hour", "ঘণ্টা") else 60)
            minutes = seconds // 60
            return Intent("shutdown_timer", YELLOW, {"seconds": seconds},
                          f"{minutes} মিনিট পর PC shutdown করা")
        clip_set = re.match(
            r"(?:clipboard e rakho|clipboard e copy koro|ক্লিপবোর্ডে রাখো)\s+(.+)",
            (raw_text or "").strip(), re.IGNORECASE)
        if clip_set:
            return Intent("clipboard_write", GREEN,
                          {"text": clip_set.group(1).strip()},
                          "Clipboard-এ লেখা রাখা")
        if any(w in text for w in ["clipboard e ki ache", "clipboard dekhao",
                                    "ক্লিপবোর্ডে কী আছে", "clipboard"]):
            return Intent("clipboard_read", GREEN, label="Clipboard পড়া")
        vol_set = re.search(
            r"(?:volume|ভলিউম|sound)\s+(\d{1,3}|[০-৯]{1,3})\s*%?", text)
        if vol_set and any(w in text for w in
                           ["koro", "kor", "dao", "করো", "দাও", "set"]):
            percent = max(0, min(100, self._to_int(vol_set.group(1))))
            return Intent("volume_set", GREEN, {"percent": percent},
                          f"Volume {percent}% করা")
        if any(w in text for w in ["volume koto", "ভলিউম কত", "sound koto"]):
            return Intent("volume_query", GREEN, label="Volume কত জানা")
        if any(w in text for w in ["ram koto free", "ram free", "র‍্যাম কত ফাঁকা",
                                    "disk e jayga", "disk jayga", "ডিস্কে জায়গা",
                                    "pc status", "pc er obostha",
                                    "পিসির অবস্থা", "jayga koto ache"]):
            return Intent("pc_status", GREEN, label="PC-র অবস্থা বলা")

        # Open a file from the last search: "prothom file ta kholo"
        file_open = re.match(
            r"(prothom|dwitiyo|ditiyo|tritiyo|choturtho|ponchom|first|second|"
            r"third|fourth|fifth|1st|2nd|3rd|4th|5th|প্রথম|দ্বিতীয়|তৃতীয়|"
            r"চতুর্থ|পঞ্চম)?\s*file\s*(?:ta|টা)?\s*(?:kholo|open|খোলো|খুলো)$",
            text)
        if file_open:
            index = ORDINALS.get(file_open.group(1) or "prothom", 0)
            return Intent("open_search_result", GREEN, {"index": index},
                          "খুঁজে পাওয়া file খোলা")

        # Projects: "<project> project kholo / run koro / folder kholo"
        project_key = self._find_project(text)
        if project_key:
            project = self.config["projects"][project_key]
            label = project.get("label", project_key)
            if any(w in text for w in ["run koro", "dev chalao", "run chalao",
                                        "server chalao", "রান করো", "dev চালাও"]):
                return Intent("project_run", YELLOW, {"project": project_key},
                              f"{label} dev server চালানো")
            if "folder" in text or "ফোল্ডার" in text:
                return Intent("project_folder", GREEN,
                              {"project": project_key},
                              f"{label} folder খোলা")
            if "project" in text or "প্রজেক্ট" in text:
                return Intent("project_open", GREEN,
                              {"project": project_key},
                              f"{label} project VS Code-এ খোলা")

        # Known folders + drives: "downloads kholo", "g drive kholo"
        drive = re.match(r"([a-z])\s*(?:drive|ড্রাইভ)\s*(?:kholo|open|খোলো)?$", text)
        if drive:
            letter = drive.group(1).upper()
            return Intent("open_folder", GREEN,
                          {"path": f"{letter}:\\", "label": f"{letter} drive"},
                          f"{letter} drive খোলা")
        for word, (subfolder, label) in KNOWN_FOLDERS.items():
            # Folder name first ("downloads kholo") so "youtube e gan
            # chalao" stays a YouTube search, not the Music folder.
            if (text.startswith(word) or f"{word} folder" in text) and \
                    any(w in text for w in OPEN_WORDS):
                return Intent("open_folder", GREEN,
                              {"path": str(Path.home() / subfolder),
                               "label": label},
                              f"{label} খোলা")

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

        return Intent("unknown", GREEN, {"text": (raw_text or "").strip()},
                      label="বুঝতে পারিনি")

    # ------------------------------------------------------------------
    # Execution
    # ------------------------------------------------------------------
    def _help_text(self):
        """Help in the UI language; command examples stay trilingual."""
        lang = (self.config.get("ui") or {}).get("language", "bn")
        if lang == "en":
            return (
                "Here is what I can do:\n"
                "• Open apps: vs code kholo, chrome kholo, obs kholo\n"
                "• Websites: youtube kholo, github kholo, google kholo\n"
                "• Search: google e react search koro, youtube e gan chalao\n"
                "• volume baraw / komaw, mute koro, screenshot nao, pc lock koro\n"
                "• somoy koto, ajke tarikh koto, system info dao\n"
                "• file khujo <name>, note rakho <text>, note dekhao\n"
                "• shutdown/restart/sleep, app bondho, npm run dev — I ask first\n"
                "• Say stop to pause me, resume to start again\n"
                "• Phone mic voice commands work too (voice test to hear me)\n"
                "• Projects, folders, reminders, clipboard, backup nao — "
                "same commands as the Bangla help; commands work in "
                "Bangla, Banglish and English."
            )
        if lang == "banglish":
            return (
                "Ami ja korte pari:\n"
                "• App khola: vs code kholo, chrome kholo, obs kholo\n"
                "• Website: youtube kholo, github kholo, google kholo\n"
                "• Search: google e react search koro, youtube e gan chalao\n"
                "• volume baraw / komaw, mute koro, screenshot nao, pc lock koro\n"
                "• somoy koto, ajke tarikh koto, system info dao\n"
                "• file khujo <nam>, note rakho <lekha>, note dekhao\n"
                "• shutdown/restart/sleep, app bondho, npm run dev — age jiggasa korbo\n"
                "• stop bolle thambo, resume bolle abar chalu hobo\n"
                "• Phone theke mic chepe voice command o dite paro (voice test)\n"
                "• Project, folder, reminder, clipboard, backup nao — "
                "command Bangla, Banglish, English tin bhabei chole."
            )
        return (
"আমি যা করতে পারি:\n"
                "• App খোলা: vs code kholo, chrome kholo, obs kholo\n"
                "• Website: youtube kholo, github kholo, google kholo\n"
                "• Search: google e react search koro, youtube e gan chalao\n"
                "• volume baraw / komaw, mute koro, screenshot nao, pc lock koro\n"
                "• somoy koto, ajke tarikh koto, system info dao\n"
                "• file khujo <নাম>, note rakho <লেখা>, note dekhao\n"
                "• shutdown/restart/sleep, app bondho, npm run dev — এগুলোতে আগে জিজ্ঞেস করবো\n"
                "• stop বললে থামবো, resume বললে আবার চালু হবো\n"
                "• Phone থেকে mic button চেপে voice commandও দিতে পারো, "
                "উত্তর PC speaker-এ বলবো (voice test লিখলে আমার voice শুনতে পাবে)\n"
                "• সাধারণ প্রশ্নও করতে পারো — যেমন 'react ki', 'ekta golpo bolo' — "
                "তোমার PC-র local AI brain উত্তর দেবে (brain test লিখলে brain "
                "ঠিক আছে কিনা দেখতে পাবে, ai bondho / ai chalu দিয়ে বন্ধ-চালু করা যায়)\n"
                "• Project: my project kholo (VS Code), my project folder kholo, "
                "my project run koro (dev server, অনুমতি নিয়ে) — "
                "config.json-এ নিজের project বসাও\n"
                "• Folder: downloads kholo, documents kholo, desktop kholo, g drive kholo\n"
                "• volume 50 koro, volume koto ache, ram koto free, disk e jayga koto\n"
                "• Reminder: 10 minute por mone koriye dao <কাজ>, "
                "kal sokal 9 tay reminder dao <কাজ>, reminder dekhao, reminder batil koro\n"
                "• 30 minute por pc off koro (অনুমতি নিয়ে), shutdown batil koro\n"
                "• kaj suru koro (routine-এর app/site একসাথে), kaj sesh (অনুমতি নিয়ে বন্ধ)\n"
                "• clipboard e ki ache, clipboard e rakho <লেখা>\n"
                "• file khujo-র পর: prothom file ta kholo\n"
                "• backup nao — config, note/reminder আর certificate-এর copy "
                "Documents/NAssistantBackup-এ রাখবো"
        )

    def _execute(self, intent):
        action, args = intent.action, intent.args
        ex = self.executor
        if action == "help":
            return self._help_text()
        if action == "voice_test":
            return Speaker.TEST_PHRASE
        if action == "brain_test":
            if not self.ai_enabled:
                return ("AI brain এখন বন্ধ আছে। চালু করতে 'ai chalu' লেখো, "
                        "তারপর 'brain test' দাও।")
            try:
                return self.brain.check()
            except BrainUnavailable as exc:
                return str(exc)
        if action == "ai_off":
            self.ai_enabled = False
            return ("AI brain বন্ধ করে দিলাম। এখন শুধু শেখানো command-ই "
                    "চলবে। আবার চালু করতে 'ai chalu' লেখো।")
        if action == "ai_on":
            self.ai_enabled = True
            return ("AI brain চালু হলো। সাধারণ প্রশ্ন করতে পারো, "
                    "ঠিক আছে কিনা দেখতে 'brain test' লেখো।")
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
            self.last_search_results = list(results)
            if not results:
                return f"'{args['query']}' নামে কোনো file পেলাম না (অনুমতি দেওয়া folder-গুলোতে খুঁজেছি)।"
            return (f"{len(results)}টা file পেলাম:\n" + "\n".join(results) +
                    "\nখুলতে বলো: prothom file ta kholo")
        if action in ("project_open", "project_folder", "project_run"):
            project = (self.config.get("projects") or {})[args["project"]]
            label = project.get("label", args["project"])
            path = os.path.expandvars(os.path.expanduser(project.get("path", "")))
            if action == "project_open":
                return ex.open_project_vscode(path, label)
            if action == "project_folder":
                return ex.open_folder(path, f"{label} folder")
            return ex.run_project_dev(
                path, label, project.get("dev_command", "npm run dev"))
        if action == "open_folder":
            return ex.open_folder(args["path"], args["label"])
        if action == "open_search_result":
            index = args.get("index", 0)
            if not self.last_search_results:
                return ("আগে file খুঁজতে হবে। যেমন: file khujo resume — "
                        "তারপর বলো prothom file ta kholo।")
            if index >= len(self.last_search_results):
                return (f"অতগুলো file পাইনি, পেয়েছি "
                        f"{len(self.last_search_results)}টা।")
            return ex.open_file(self.last_search_results[index])
        if action == "volume_set":
            return ex.volume_set(args["percent"])
        if action == "volume_query":
            return ex.volume_query()
        if action == "pc_status":
            return ex.pc_status()
        if action == "reminder_add":
            self.storage.add_reminder(args["text"], args["due_at"])
            when = datetime.fromtimestamp(args["due_at"]).strftime(
                "%d %B %I:%M %p")
            return (f"Reminder বসিয়ে দিলাম: {args['text']} — {when}-এ "
                    "মনে করিয়ে দেবো। NAssistant বন্ধ থাকলে চালু হওয়ার পর বলবো।")
        if action == "reminder_list":
            reminders = self.storage.list_reminders()
            if not reminders:
                return ("কোনো reminder বসানো নেই। যেমন: 10 minute por "
                        "mone koriye dao deploy korte hobe")
            return "\n".join(
                "• " + datetime.fromtimestamp(r["due_at"]).strftime(
                    "%d %B %I:%M %p") + f" — {r['text']}"
                for r in reminders)
        if action == "reminder_cancel":
            count = self.storage.cancel_reminders()
            if count:
                return f"{count}টা reminder বাতিল করে দিলাম।"
            return "বাতিল করার মতো কোনো reminder ছিল না।"
        if action == "shutdown_timer":
            return ex.shutdown_timer(args["seconds"])
        if action == "shutdown_cancel":
            return ex.shutdown_cancel()
        if action == "clipboard_read":
            return ex.clipboard_read()
        if action == "clipboard_write":
            return ex.clipboard_write(args["text"])
        if action == "backup":
            return ex.backup()
        if action == "routine_start":
            routine = self.config.get("routine") or {}
            done = []
            for app_key in routine.get("apps", []):
                if app_key in self.config.get("apps", {}):
                    done.append(ex.open_app(app_key))
            for site_key in routine.get("sites", []):
                site = (self.config.get("websites") or {}).get(site_key)
                if site:
                    done.append(ex.open_website(site["url"], site["label"]))
            if not done:
                return ("Routine-এ কিছু বসানো নেই। config.json-এ routine-এ "
                        "apps আর sites বসিয়ে দাও।")
            return "কাজের routine চালু করলাম:\n" + "\n".join(
                f"• {line}" for line in done)
        if action == "routine_end":
            routine = self.config.get("routine") or {}
            done = []
            for app_key in routine.get("close_apps", routine.get("apps", [])):
                if app_key in self.config.get("apps", {}):
                    done.append(ex.close_app(app_key))
            if not done:
                return "Routine-এ বন্ধ করার মতো app বসানো নেই।"
            return "কাজ শেষ, routine-এর app বন্ধ করলাম:\n" + "\n".join(
                f"• {line}" for line in done)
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
        if action == "unknown" and self.ai_enabled and args.get("text"):
            # Local AI brain answers questions only; it never executes.
            try:
                return self.brain.ask(args["text"])
            except BrainUnavailable as exc:
                return str(exc)
        return "এটা বুঝতে পারলাম না। 'help' লিখলে আমি কী কী পারি দেখতে পাবে।"

    def _maybe_speak(self, message, speak):
        if speak and self.speaker is not None:
            self.speaker.speak(message)

    @property
    def phone_voice_enabled(self):
        return bool((self.config.get("tts") or {}).get("phone_voice", True))

    def _deliver(self, message, speak, source="pc", phone_voice_ok=False):
        """Speak the reply on the right device.

        Phone command + phone has a local Bengali voice (UI reports it
        via header): reply travels back as speak_text and the phone
        speaks it in real Bangla; PC speaker stays quiet. Otherwise
        the PC SAPI voice speaks as before (Phase 2 behavior).
        """
        if source == "phone" and self.phone_voice_enabled and phone_voice_ok:
            return {"speak_text": shorten_for_speech(message)}
        self._maybe_speak(message, speak)
        return {}

    def _log(self, raw_text, intent, level, result):
        # Clipboard content must never land in the log database.
        if intent is not None and intent.action in (
                "clipboard_read", "clipboard_write"):
            raw_text = "[clipboard command]"
            if intent.action == "clipboard_read":
                result = "Clipboard দেখানো হলো (লেখা log-এ রাখা হয়নি)।"
        self.storage.log(raw_text, level, result)

    # ------------------------------------------------------------------
    # Public API used by the web server (and later voice/remote phases)
    # ------------------------------------------------------------------
    def handle(self, raw_text, speak=False, source="pc",
               phone_voice_ok=False):
        intent = self.parse(raw_text)

        speak = speak or intent.action == "voice_test" or (
            self.speaker is not None and self.speaker.speak_typed
        )
        if intent.action == "stop":
            return self.stop(raw_text)
        if intent.action == "resume":
            self.paused = False
            message = "আবার চালু হলাম। এখন command দিতে পারো।"
            extra = self._deliver(message, speak, source, phone_voice_ok)
            self.storage.log(raw_text, GREEN, message)
            return {"ok": True, "level": GREEN, "message": message,
                    "paused": False, **extra}

        if self.paused:
            message = "NAssistant এখন থামানো আছে (emergency stop)। চালু করতে 'resume' লেখো।"
            extra = self._deliver(message, speak, source, phone_voice_ok)
            self._log(raw_text, intent, intent.level, message)
            return {"ok": False, "level": intent.level, "message": message,
                    "paused": True, **extra}

        if intent.level == RED:
            message = (
                f"এটা আমি করবো না: {intent.args['what']}। "
                "নিরাপত্তার জন্য এই কাজগুলো NAssistant-এর বাইরে রাখা হয়েছে, "
                "দরকার হলে তুমি নিজে করো।"
            )
            extra = self._deliver(message, speak, source, phone_voice_ok)
            self._log(raw_text, intent, RED, message)
            return {"ok": False, "level": RED, "message": message,
                    "paused": False, **extra}

        if intent.level == YELLOW:
            confirm_id = secrets.token_hex(8)
            self._pending[confirm_id] = (
                intent, raw_text, time.time() + CONFIRM_TTL_SECONDS, speak,
                source, phone_voice_ok,
            )
            message = f"নিশ্চিত তো? আমি এখন {intent.label} করবো।"
            extra = self._deliver(message, speak, source, phone_voice_ok)
            self._log(raw_text, intent, YELLOW, "অনুমতির অপেক্ষায়: " + intent.label)
            return {
                "ok": True, "level": YELLOW, "message": message,
                "confirmation_id": confirm_id, "paused": False, **extra,
            }

        message = self._execute(intent)
        extra = self._deliver(message, speak, source, phone_voice_ok)
        self._log(raw_text, intent, GREEN, message)
        return {"ok": True, "level": GREEN, "message": message,
                "paused": False, **extra}

    def confirm(self, confirm_id, accept):
        entry = self._pending.pop(confirm_id, None)
        if entry is None:
            return {"ok": False, "level": YELLOW,
                    "message": "এই অনুমতির অনুরোধটা আর নেই, আবার command দাও।"}
        intent, raw_text, expires_at = entry[0], entry[1], entry[2]
        speak = entry[3] if len(entry) > 3 else False
        source = entry[4] if len(entry) > 4 else "pc"
        phone_voice_ok = entry[5] if len(entry) > 5 else False
        if time.time() > expires_at:
            message = "সময় শেষ হয়ে গেছে, কাজটা করিনি। আবার command দাও।"
            self.storage.log(raw_text, YELLOW, message)
            return {"ok": False, "level": YELLOW, "message": message}
        if not accept:
            message = f"ঠিক আছে, {intent.label} করলাম না।"
            extra = self._deliver(message, speak, source, phone_voice_ok)
            self._log(raw_text, intent, YELLOW, message)
            return {"ok": True, "level": YELLOW, "message": message, **extra}
        if self.paused:
            message = "NAssistant থামানো আছে, কাজটা করিনি। আগে 'resume' লেখো।"
            self.storage.log(raw_text, YELLOW, message)
            return {"ok": False, "level": YELLOW, "message": message}
        message = self._execute(intent)
        extra = self._deliver(message, speak, source, phone_voice_ok)
        self._log(raw_text, intent, YELLOW, "অনুমতি পেয়ে করা হলো: " + message)
        return {"ok": True, "level": YELLOW, "message": message, **extra}

    def stop(self, raw_text="stop"):
        if self.speaker is not None:
            self.speaker.stop()
        self._pending.clear()
        self.paused = True
        message = "Emergency stop: সব command থামিয়ে দিলাম। চালু করতে 'resume' লেখো।"
        self.storage.log(raw_text, GREEN, message)
        return {"ok": True, "level": GREEN, "message": message, "paused": True}

    def handle_voice(self, audio_bytes, suffix=".webm", phone_voice_ok=False):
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
            extra = self._deliver(message, True, "phone", phone_voice_ok)
            self.storage.log("[voice]", GREEN, message)
            return {"ok": False, "level": GREEN, "transcript": "",
                    "message": message, "paused": self.paused, **extra}
        result = self.handle(transcript, speak=True, source="phone",
                             phone_voice_ok=phone_voice_ok)
        result["transcript"] = transcript
        return result

    # ------------------------------------------------------------------
    # Reminders: background checker, survives restart via SQLite
    # ------------------------------------------------------------------
    def check_reminders(self, now=None):
        """Fire due reminders: speak on PC + log. Returns fired list."""
        now = self._now() if now is None else now
        fired = []
        for reminder in self.storage.due_reminders(now):
            self.storage.mark_reminder_done(reminder["id"])
            name = str(self.config.get("owner_name") or "").strip()
            message = f"Reminder{', ' + name if name else ''}: {reminder['text']}"
            self.last_reminder = {"text": reminder["text"],
                                  "fired_at": now}
            if not self.paused:
                self._maybe_speak(message, True)
            self.storage.log("[reminder]", GREEN, message)
            fired.append(reminder)
        return fired

    def start_reminder_thread(self, interval=20):
        if self._reminder_thread is not None:
            return self._reminder_thread

        def loop():
            while not self._reminder_stop.wait(interval):
                try:
                    self.check_reminders()
                except Exception:
                    pass  # reminder trouble must never kill NAssistant

        # Fire anything that came due while NAssistant was off.
        try:
            self.check_reminders()
        except Exception:
            pass
        self._reminder_thread = threading.Thread(
            target=loop, daemon=True, name="jarvis-reminders")
        self._reminder_thread.start()
        return self._reminder_thread

    def status(self):
        return {
            "paused": self.paused,
            "owner_name": str(self.config.get("owner_name") or ""),
            "dry_run": self.executor.dry_run,
            "pending_confirmations": len(self._pending),
            "voice_model": self.transcriber.model_name,
            "tts_mode": self.speaker.mode,
            "phone_voice": self.phone_voice_enabled,
            "ai_enabled": self.ai_enabled,
            "ai_model": getattr(self.brain, "model", ""),
            "reminders_pending": len(self.storage.list_reminders()),
            "last_reminder": self.last_reminder,
            "tray_enabled": bool(
                (self.config.get("tray") or {}).get("enabled", False)),
            "ui": {
                "theme": (self.config.get("ui") or {}).get("theme", "dark"),
                "language": (self.config.get("ui") or {}).get(
                    "language", "bn"),
            },
        }
