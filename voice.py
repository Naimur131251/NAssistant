"""NAssistant Phase 2 voice: local speech-to-text + local voice reply.

Speech-to-text: faster-whisper running on this PC's CPU (int8).
The model downloads once on first voice use; after that it is fully
offline (set HF_HUB_OFFLINE=1 to prove/forbid any network check).
Audio is transcribed from a temp file that the caller deletes right
afterwards. Nothing is sent to any cloud service.

Voice reply: Windows SAPI (System.Speech) through PowerShell, which
is already on Windows — no install, no cloud TTS. If no Bangla voice
is installed, an English voice may skip/mispronounce Bangla text;
NOTE.txt explains how to list installed voices.
"""
import os
import re
import subprocess
import sys
import threading

IS_WINDOWS = sys.platform.startswith("win")

PIP_HINT = (
    "Voice শোনার জন্য faster-whisper install করা নেই। NAssistant folder-এ "
    "terminal খুলে এই command চালাও:\n"
    "pip install -r requirements.txt\n"
    "তারপর NAssistant আবার চালু করে voice command দাও। "
    "প্রথমবার model download হবে (একবারই internet লাগবে), "
    "এরপর পুরোপুরি offline চলবে।"
)


class VoiceUnavailable(Exception):
    """Raised with a Bangla, user-facing explanation."""


# --- Bangla script -> Banglish, for the spoken voice only -------------
# Windows usually has no Bangla SAPI voice, so an English voice skips
# Bangla script entirely. Converting the spoken text to Banglish
# ("ami NAssistant, somoy koto") lets the English voice pronounce it.
# The on-screen reply stays in Bangla script; only speech changes.
_BN_VOWELS = {
    "অ": "o", "আ": "a", "ই": "i", "ঈ": "i", "উ": "u", "ঊ": "u",
    "ঋ": "ri", "এ": "e", "ঐ": "oi", "ও": "o", "ঔ": "ou",
}
_BN_CONSONANTS = {
    "ক": "k", "খ": "kh", "গ": "g", "ঘ": "gh", "ঙ": "ng",
    "চ": "ch", "ছ": "chh", "জ": "j", "ঝ": "jh", "ঞ": "n",
    "ট": "t", "ঠ": "th", "ড": "d", "ঢ": "dh", "ণ": "n",
    "ত": "t", "থ": "th", "দ": "d", "ধ": "dh", "ন": "n",
    "প": "p", "ফ": "f", "ব": "b", "ভ": "bh", "ম": "m",
    "য": "j", "র": "r", "ল": "l", "শ": "sh", "ষ": "sh",
    "স": "s", "হ": "h", "ড়": "r", "ঢ়": "rh", "য়": "y",
}
_BN_MATRAS = {
    "া": "a", "ি": "i", "ী": "i", "ু": "u", "ূ": "u", "ৃ": "ri",
    "ে": "e", "ৈ": "oi", "ো": "o", "ৌ": "ou",
}
_BN_SIGNS = {"ং": "ng", "ঃ": "h", "ঁ": "n"}
_BN_DIGITS = dict(zip("০১২৩৪৫৬৭৮৯", "0123456789"))
# Frequent words whose pronunciation the simple rules would miss.
_BN_WORDS = {
    "এখন": "ekhon", "তখন": "tokhon", "যখন": "jokhon", "কখন": "kokhon",
    "কেমন": "kemon", "যেমন": "jemon", "এমন": "emon", "কোন": "kon",
    "আসসালামু": "assalamu", "আলাইকুম": "alaikum", "হ্যাঁ": "hya",
    "না": "na", "কী": "ki", "কি": "ki", "আছে": "achhe", "নেই": "nei",
    "হবে": "hobe", "হয়েছে": "hoyechhe", "গেছে": "gechhe",
    "করো": "koro", "করুন": "korun", "দাও": "dao", "নাও": "nao",
    "যাও": "jao", "খোলো": "kholo", "বাড়াও": "barao", "কমাও": "komao",
    "দেখাও": "dekhao", "রাখো": "rakho", "বলো": "bolo", "শোনো": "shono",
    "সময়": "somoy", "তারিখ": "tarikh", "আজ": "aj", "কাল": "kal",
    "কাজ": "kaj", "দিন": "din", "রাত": "rat", "ভালো": "bhalo",
    "ঠিক": "thik", "ধন্যবাদ": "dhonnobad", "আমি": "ami", "তুমি": "tumi",
    "আমার": "amar", "তোমার": "tomar", "তোমাকে": "tomake",
    "আমাকে": "amake", "সব": "shob", "আর": "ar", "বা": "ba",
    "থেকে": "theke", "জন্য": "jonno", "সাথে": "shathe", "পরে": "pore",
    "আগে": "age", "নিচে": "niche", "উপরে": "upore", "ভেতরে": "bhetore",
    "বাইরে": "baire", "কাছে": "kachhe", "দূরে": "dure",
}


_BN_SUFFIX_RE = re.compile(r"^(তে|বে|লে|কে|টা|টি|বো|গুলো|গুলা|দের|এর)$")


def _bn_word_to_banglish(word):
    if word in _BN_WORDS:
        return _BN_WORDS[word]
    out = []
    i = 0
    # A final bare consonant is usually silent (kaj, note) when an
    # earlier syllable already carries a vowel sign, but pronounced
    # in words like koto/boro where every syllable is bare.
    has_vowel_sign = any(c in _BN_MATRAS or c in _BN_VOWELS for c in word)
    while i < len(word):
        c = word[i]
        nxt = word[i + 1] if i + 1 < len(word) else ""
        if c in _BN_DIGITS:
            out.append(_BN_DIGITS[c])
            i += 1
        elif c in _BN_VOWELS:
            out.append(_BN_VOWELS[c])
            i += 1
        elif c in _BN_CONSONANTS:
            base = _BN_CONSONANTS[c]
            j = i + 1
            # Nukta forms: ড় / ঢ় / য় may arrive decomposed (ড + ়).
            if nxt == "়" and c in "ডঢয":
                base = {"ড": "r", "ঢ": "rh", "য": "y"}[c]
                j = i + 2
                nxt = word[j] if j < len(word) else ""
            if nxt in _BN_MATRAS:
                out.append(base + _BN_MATRAS[nxt])
                i = j + 1
            elif nxt == "্":  # virama: no vowel, conjunct follows
                out.append(base)
                i = j + 1
            elif nxt in _BN_SIGNS:
                out.append(base + "o" + _BN_SIGNS[nxt])
                i = j + 1
            elif j >= len(word) and has_vowel_sign:
                out.append(base)  # silent final inherent vowel
                i = j
            elif _BN_SUFFIX_RE.match(word[j:]):
                # Bare consonant before a verb/case suffix loses its
                # inherent vowel: korte, kalke, kajta, bolle, korbo.
                out.append(base)
                i = j
            else:
                out.append(base + "o")
                i = j
        elif c in _BN_SIGNS:
            out.append(_BN_SIGNS[c])
            i += 1
        elif c == "্":
            i += 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def to_banglish(text):
    """Bangla script -> Banglish for speech; other text passes through."""
    text = str(text or "").replace("।", ".")
    return re.sub(
        r"[\u0980-\u09FF]+",
        lambda m: _bn_word_to_banglish(m.group(0)),
        text,
    )


def shorten_for_speech(text, max_chars=220):
    """Short spoken version of a reply: no markdown, no long lists."""
    text = re.sub(r"[*_`#>]", "", str(text or ""))
    lines = [ln.strip(" •-") for ln in text.splitlines() if ln.strip()]
    if not lines:
        return ""
    spoken = lines[0]
    # Keep a second short line only if the first is very short.
    if len(spoken) < 60 and len(lines) > 1 and len(lines[1]) < 90:
        spoken = spoken + " " + lines[1]
    spoken = re.sub(r"\s+", " ", spoken).strip()
    if len(spoken) > max_chars:
        spoken = spoken[:max_chars].rsplit(" ", 1)[0] + "…"
    return spoken


class Transcriber:
    """Lazy faster-whisper wrapper. Model loads on first voice use."""

    def __init__(self, config):
        voice_cfg = (config or {}).get("voice", {}) or {}
        self.model_name = voice_cfg.get("model", "base")
        self.language = voice_cfg.get("language", "auto")
        self.beam_size = int(voice_cfg.get("beam_size", 3))
        self._model = None
        self._lock = threading.Lock()

    def _load_model(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from faster_whisper import WhisperModel
            except ImportError as exc:
                raise VoiceUnavailable(PIP_HINT) from exc
            try:
                self._model = WhisperModel(
                    self.model_name, device="cpu", compute_type="int8"
                )
            except Exception as exc:
                raise VoiceUnavailable(
                    f"Voice model ({self.model_name}) চালু করা গেল না ({exc})। "
                    "প্রথমবার model download-এর জন্য internet লাগে; "
                    "internet চালু করে আবার voice command দাও।"
                ) from exc
            return self._model

    def transcribe(self, audio_path):
        model = self._load_model()
        language = None if self.language in ("auto", "", None) else self.language
        try:
            segments, _info = model.transcribe(
                str(audio_path),
                language=language,
                beam_size=self.beam_size,
                vad_filter=True,
                initial_prompt=(
                    "NAssistant, vs code kholo, chrome kholo, volume baraw, "
                    "somoy koto, note rakho, screenshot nao, stop, resume. "
                    "জার্ভিস, ভলিউম বাড়াও, সময় কত, নোট রাখো।"
                ),
            )
            text = "".join(seg.text for seg in segments).strip()
        except VoiceUnavailable:
            raise
        except Exception as exc:
            raise VoiceUnavailable(
                f"কথাটা বোঝা গেল না ({exc})। আবার একটু পরিষ্কার করে বলো।"
            ) from exc
        return text


class Speaker:
    """Windows SAPI voice reply. Non-blocking; stop() kills speech."""

    TEST_PHRASE = "আসসালামু আলাইকুম, আমি NAssistant। আমার voice শুনতে পাচ্ছো তো?"

    def __init__(self, config, dry_run=False):
        tts_cfg = (config or {}).get("tts", {}) or {}
        self.mode = str(tts_cfg.get("mode", "sapi")).lower()
        self.voice_name = tts_cfg.get("voice", "") or ""
        self.rate = int(tts_cfg.get("rate", 0))
        self.speak_typed = bool(tts_cfg.get("speak_typed_commands", False))
        self.dry_run = dry_run or os.environ.get("JARVIS_DRY_RUN") == "1"
        self.spoken = []  # dry-run / test record
        self._proc = None
        self._lock = threading.Lock()

    @property
    def enabled(self):
        return self.mode != "off"

    def speak(self, text):
        # Banglish for the voice so an English SAPI voice can say it;
        # the screen reply keeps the original Bangla script.
        spoken = to_banglish(shorten_for_speech(text))
        if not spoken or not self.enabled:
            return False
        if self.dry_run:
            self.spoken.append(spoken)
            return True
        if not IS_WINDOWS:
            return False
        self.stop()
        # Text travels via environment variable, never inside the script,
        # so reply text can never become PowerShell code.
        script = (
            "Add-Type -AssemblyName System.Speech; "
            "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
            f"$s.Rate = {self.rate}; "
        )
        if self.voice_name:
            script += (
                "try { $s.SelectVoice($env:JARVIS_VOICE_NAME) } catch {}; "
            )
        script += "$s.Speak($env:JARVIS_SPEECH_TEXT); $s.Dispose()"
        env = dict(os.environ)
        env["JARVIS_SPEECH_TEXT"] = spoken
        env["JARVIS_VOICE_NAME"] = self.voice_name
        try:
            with self._lock:
                self._proc = subprocess.Popen(
                    ["powershell", "-NoProfile", "-Command", script],
                    env=env,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
            return True
        except Exception:
            return False

    def stop(self):
        with self._lock:
            proc, self._proc = self._proc, None
        if proc is not None and proc.poll() is None:
            try:
                proc.kill()
            except Exception:
                pass
