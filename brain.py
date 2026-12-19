"""NAssistant Phase 3 brain: local LLM through Ollama on this PC.

Ollama serves the model at http://127.0.0.1:11434 — same machine,
no cloud AI, no API key, no telemetry. Only the Python standard
library is used (urllib). The brain only answers questions; it never
executes PC actions. Commands still go through core.py's parser and
green/yellow/red safety levels, so a model reply can never open,
close, delete or pay for anything by itself.
"""
import json
import threading
import urllib.error
import urllib.request

DEFAULT_MODEL = "qwen2.5:3b"
DEFAULT_URL = "http://127.0.0.1:11434"

SYSTEM_PROMPT = (
    "তুমি NAssistant, {owner}-এর নিজের PC-তে চলা ব্যক্তিগত সহকারী। "
    "{owner} যে ভাষা ও হরফে প্রশ্ন করবে ঠিক সেই ভাষা ও হরফেই উত্তর দাও: "
    "প্রশ্ন Banglish (English হরফে বাংলা, যেমন 'react ki') হলে উত্তরও "
    "Banglish-এ দাও, বাংলা হরফ ব্যবহার করো না; প্রশ্ন বাংলা হরফে হলে "
    "সহজ চলতি বাংলায় উত্তর দাও; প্রশ্ন English হলে English-এ। "
    "সহজ, রোজকার শব্দ ব্যবহার করো, কঠিন বা বানানো শব্দ নয়। "
    "Technical শব্দ (React, component, server) English-এই রাখো। "
    "উত্তর ছোট রাখো — সাধারণত 2-4 লাইন, {owner} বিস্তারিত চাইলে তখন বড় করে বলো। "
    "তুমি শুধু প্রশ্নের উত্তর দাও, PC-তে কোনো কাজ নিজে করতে পারো না — "
    "কাজ হয়ে গেছে এমন দাবি কখনো করো না। {owner} কোনো কাজ করতে চাইলে "
    "ঠিক কোন NAssistant command বলতে হবে সেটা বলে দাও, যেমন 'chrome kholo', "
    "'volume baraw', 'note rakho ...', 'screenshot nao'। "
    "Password, OTP, payment/bKash/bank, file delete বা format নিয়ে সাহায্য "
    "চাইলে ভদ্রভাবে না বলো — ওগুলো NAssistant-এর নিরাপত্তা নিয়মে বন্ধ। "
    "জানা না থাকলে সৎভাবে বলো যে জানো না, বানিয়ে বলো না।"
)


class BrainUnavailable(Exception):
    """Raised with a Bangla, user-facing explanation + exact fix steps."""


class Brain:
    """Ollama chat client with short in-memory conversation history."""

    def __init__(self, config):
        ai_cfg = (config or {}).get("ai", {}) or {}
        self.enabled = bool(ai_cfg.get("enabled", False))
        self.model = ai_cfg.get("model", DEFAULT_MODEL) or DEFAULT_MODEL
        self.url = (ai_cfg.get("url", DEFAULT_URL) or DEFAULT_URL).rstrip("/")
        self.max_tokens = int(ai_cfg.get("max_tokens", 220))
        self.temperature = float(ai_cfg.get("temperature", 0.4))
        self.timeout = int(ai_cfg.get("timeout_seconds", 180))
        self.history_turns = int(ai_cfg.get("history_turns", 6))
        self.keep_alive = ai_cfg.get("keep_alive", "30m")
        owner = str((config or {}).get("owner_name") or "").strip() or "ব্যবহারকারী"
        self.system_prompt = SYSTEM_PROMPT.replace("{owner}", owner)
        self._history = []  # [{"role": "user"/"assistant", "content": ...}]
        self._lock = threading.Lock()

    # ------------------------------------------------------------------
    # Bangla guidance for the three failure modes a user can actually hit
    # ------------------------------------------------------------------
    def _not_running_message(self):
        return (
            "AI brain এখনো চালু হয়নি — তোমার PC-তে Ollama পাচ্ছি না। "
            "একবারের setup, terminal-এ একটা একটা করে চালাও:\n"
            "1) winget install Ollama.Ollama\n"
            f"2) ollama pull {self.model}\n"
            "তারপর NAssistant-এ 'brain test' লিখো। "
            "Install-এর পর 'ollama' command না চিনলে VS Code বন্ধ করে "
            "আবার খুলে নতুন terminal নাও। "
            "Model একবার download হলেই এরপর পুরোপুরি offline চলবে, "
            "কোনো data PC-র বাইরে যাবে না।"
        )

    def _model_missing_message(self):
        return (
            f"Ollama চলছে, কিন্তু '{self.model}' model-টা এখনো download করা হয়নি। "
            f"Terminal-এ চালাও: ollama pull {self.model} "
            "(একবারই download হবে, প্রায় 2 GB)। "
            "শেষ হলে 'brain test' লিখে আবার চেষ্টা করো।"
        )

    def _timeout_message(self):
        return (
            "AI উত্তর দিতে অনেক সময় নিচ্ছে, তাই থামিয়ে দিলাম। "
            "প্রথম প্রশ্নে model load হতে সময় লাগে — একটু পর আবার "
            "ছোট করে প্রশ্নটা করো। লম্বা উত্তরের প্রশ্নে CPU-তে "
            "সময় বেশি লাগবেই, এটা স্বাভাবিক।"
        )

    # ------------------------------------------------------------------
    # HTTP (stdlib only, localhost only)
    # ------------------------------------------------------------------
    def _request_json(self, path, payload=None, timeout=None):
        data = None
        headers = {}
        if payload is not None:
            data = json.dumps(payload).encode("utf-8")
            headers["Content-Type"] = "application/json"
        request = urllib.request.Request(
            self.url + path, data=data, headers=headers,
            method="POST" if payload is not None else "GET",
        )
        try:
            with urllib.request.urlopen(
                    request, timeout=timeout or self.timeout) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                raise BrainUnavailable(self._model_missing_message()) from exc
            raise BrainUnavailable(
                f"AI brain-এ সমস্যা হলো (Ollama error {exc.code})। "
                "একটু পর আবার চেষ্টা করো, না হলে NAssistant বন্ধ করে "
                "আবার চালাও।"
            ) from exc
        except (TimeoutError, urllib.error.URLError) as exc:
            reason = getattr(exc, "reason", exc)
            if isinstance(reason, TimeoutError) or "timed out" in str(reason):
                raise BrainUnavailable(self._timeout_message()) from exc
            raise BrainUnavailable(self._not_running_message()) from exc
        except (ValueError, UnicodeDecodeError) as exc:
            raise BrainUnavailable(
                "AI brain-এর উত্তরটা বোঝা গেল না। আবার প্রশ্নটা করো।"
            ) from exc

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def check(self):
        """Bangla status for 'brain test'; raises BrainUnavailable."""
        data = self._request_json("/api/tags", timeout=10)
        names = [m.get("name", "") for m in data.get("models", [])]
        wanted = self.model
        found = any(
            name == wanted or name.split(":")[0] == wanted.split(":")[0]
            and ":" not in wanted
            for name in names
        )
        if not found:
            raise BrainUnavailable(self._model_missing_message())
        return (
            f"AI brain ঠিক আছে ✅ Ollama চলছে, model '{self.model}' তৈরি। "
            "এখন সাধারণ প্রশ্ন করতে পারো, যেমন 'react ki' বা "
            "'আজকে কী রান্না করা যায়'। প্রথম উত্তরে model load হতে "
            "একটু সময় লাগতে পারে।"
        )

    def ask(self, text):
        """Answer one question, keeping the last few turns as context."""
        question = (text or "").strip()
        if not question:
            raise BrainUnavailable("প্রশ্নটা খালি। আবার লিখে বা বলে পাঠাও।")
        with self._lock:
            messages = [{"role": "system", "content": self.system_prompt}]
            messages.extend(self._history)
            messages.append({"role": "user", "content": question})
            data = self._request_json("/api/chat", {
                "model": self.model,
                "messages": messages,
                "stream": False,
                "keep_alive": self.keep_alive,
                "options": {
                    "num_predict": self.max_tokens,
                    "temperature": self.temperature,
                },
            })
            answer = ((data.get("message") or {}).get("content") or "").strip()
            if not answer:
                raise BrainUnavailable(
                    "AI brain কোনো উত্তর দিলো না। প্রশ্নটা আবার করো।")
            self._history.append({"role": "user", "content": question})
            self._history.append({"role": "assistant", "content": answer})
            # Keep only the last few turns so CPU/RAM stay light.
            keep = max(0, self.history_turns) * 2
            if keep:
                self._history = self._history[-keep:]
            else:
                self._history = []
            return answer

    def clear_history(self):
        with self._lock:
            self._history = []
