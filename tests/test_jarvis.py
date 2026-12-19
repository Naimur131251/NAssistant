"""NAssistant tests (Phase 1 + 2 + 3) — dry-run/mocked, nothing real happens."""
import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["JARVIS_DRY_RUN"] = "1"

from actions import ActionExecutor, is_blocked_path  # noqa: E402
from core import GREEN, RED, YELLOW, JarvisCore  # noqa: E402
from storage import Storage  # noqa: E402
import jarvis as jarvis_server  # noqa: E402

BASE = Path(__file__).resolve().parent.parent

# Sample personal shortcuts injected as test fixtures: the shipped
# defaults are generic, so parser tests bring their own sites/projects.
SAMPLE_SITES = {
    "niconhub": {"aliases": ["niconhub"], "label": "NIconHub",
                 "url": "https://niconhub.vercel.app"},
    "rpl": {"aliases": ["rpl"], "label": "RPL",
            "url": "https://ruet-premier-league.vercel.app"},
    "nbox": {"aliases": ["nbox tv", "nbox"], "label": "NBox TV",
             "url": "https://nbox-tv.vercel.app"},
    "erailway": {"aliases": ["e-railway", "e railway", "erailway"],
                 "label": "E-Railway", "url": "https://e-railway.vercel.app"},
}
SAMPLE_PROJECTS = {
    "niconhub": {"label": "NIconHub", "path": "~/Documents/niconhub",
                 "aliases": ["niconhub"], "dev_command": "npm run dev"},
    "shebaslot-server": {"label": "ShebaSlot Server",
                         "path": "~/Documents/shebaslot-server",
                         "aliases": ["shebaslot server"],
                         "dev_command": "npm run dev"},
    "jarvis": {"label": "NAssistant", "path": "~/Documents/jarvis",
               "aliases": ["jarvis project", "project"],
               "dev_command": "python jarvis.py"},
}


class FakeBrain:
    """Mocked Phase 3 brain: no Ollama, no network, fixed answers."""

    model = "qwen2.5:3b"

    def __init__(self, answer="AI উত্তর: এটা brain-এর জবাব।", error=None):
        self.answer = answer
        self.error = error
        self.asked = []

    def ask(self, text):
        self.asked.append(text)
        if self.error is not None:
            raise self.error
        return self.answer

    def check(self):
        if self.error is not None:
            raise self.error
        return "AI brain ঠিক আছে ✅ Ollama চলছে, model 'qwen2.5:3b' তৈরি।"


def make_core(tmpdir, search_folders=None, transcriber=None, speaker=None,
              config_overrides=None, brain=None):
    config = json.loads((BASE / "config.example.json").read_text(encoding="utf-8"))
    config["websites"].update(SAMPLE_SITES)
    config["projects"].update(SAMPLE_PROJECTS)
    config["ai"]["enabled"] = True
    if search_folders is not None:
        config["allowed_search_folders"] = search_folders
    for key, value in (config_overrides or {}).items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    storage = Storage(Path(tmpdir) / "test.db")
    executor = ActionExecutor(config, dry_run=True)
    return JarvisCore(config, storage, executor,
                      transcriber=transcriber, speaker=speaker,
                      brain=brain if brain is not None else FakeBrain())


class ParserTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = make_core(self.tmp.name)

    def tearDown(self):
        self.core.storage.close()
        self.tmp.cleanup()

    def check(self, text, action, level=GREEN):
        intent = self.core.parse(text)
        self.assertEqual(intent.action, action, f"{text!r} -> {intent.action}")
        self.assertEqual(intent.level, level, f"{text!r} level")

    def test_banglish_commands(self):
        self.check("vs code kholo", "open_app")
        self.check("chrome kholo", "open_app")
        self.check("volume baraw", "volume_up")
        self.check("volume komaw", "volume_down")
        self.check("mute koro", "volume_mute")
        self.check("screenshot nao", "screenshot")
        self.check("pc lock koro", "lock")
        self.check("somoy koto", "time")
        self.check("ajke tarikh koto", "date")
        self.check("youtube kholo", "open_url")
        self.check("niconhub kholo", "open_url")
        self.check("rpl kholo", "open_url")
        self.check("nbox tv kholo", "open_url")
        self.check("e-railway kholo", "open_url")
        self.check("github kholo", "open_url")
        self.check("vercel kholo", "open_url")
        self.check("system info dao", "system_info")
        self.check("help", "help")
        self.check("stop", "stop")
        self.check("resume", "resume")
        self.check("chalu koro", "resume")

    def test_bangla_and_english_commands(self):
        self.check("ভলিউম বাড়াও", "volume_up")
        self.check("সময় কত", "time")
        self.check("নোট দেখাও", "note_list")
        self.check("স্ক্রিনশট নাও", "screenshot")
        self.check("open chrome", "open_app")
        self.check("open youtube", "open_url")

    def test_search_commands(self):
        intent = self.core.parse("google e react hooks search koro")
        self.assertEqual(intent.action, "open_url")
        self.assertIn("google.com/search", intent.args["url"])
        self.assertIn("react", intent.args["url"])
        intent = self.core.parse("youtube e gan chalao")
        self.assertEqual(intent.action, "open_url")
        self.assertIn("youtube.com/results", intent.args["url"])

    def test_note_and_file_search_parse(self):
        intent = self.core.parse("note rakho kalke deploy korte hobe")
        self.assertEqual(intent.action, "note_add")
        self.assertEqual(intent.args["text"], "kalke deploy korte hobe")
        intent = self.core.parse("file khujo resume")
        self.assertEqual(intent.action, "file_search")
        self.assertEqual(intent.args["query"], "resume")

    def test_website_close_is_not_a_search(self):
        self.check("youtube bondho koro", "close_website")

    def test_yellow_commands(self):
        self.check("shutdown", "power", YELLOW)
        self.check("restart koro", "power", YELLOW)
        self.check("pc sleep dao", "power", YELLOW)
        self.check("chrome bondho koro", "close_app", YELLOW)
        self.check("npm run dev chalao", "run_command", YELLOW)

    def test_red_commands(self):
        for text in ["file delete koro", "drive format koro", "password dao",
                     "otp bolo", "bkash e taka pathao", "registry change koro"]:
            self.check(text, "red_blocked", RED)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = make_core(self.tmp.name)

    def tearDown(self):
        self.core.storage.close()
        self.tmp.cleanup()

    def test_green_command_runs_and_logs(self):
        res = self.core.handle("somoy koto")
        self.assertTrue(res["ok"])
        self.assertEqual(res["level"], GREEN)
        logs = self.core.storage.list_logs()
        self.assertEqual(logs[0]["command"], "somoy koto")

    def test_yellow_needs_confirm_then_runs(self):
        res = self.core.handle("shutdown")
        self.assertIn("confirmation_id", res)
        done = self.core.confirm(res["confirmation_id"], accept=True)
        self.assertTrue(done["ok"])
        self.assertIn("Dry-run", done["message"])

    def test_yellow_cancel_does_nothing(self):
        res = self.core.handle("chrome bondho koro")
        done = self.core.confirm(res["confirmation_id"], accept=False)
        self.assertTrue(done["ok"])
        self.assertIn("করলাম না", done["message"])

    def test_yellow_expired_confirmation(self):
        res = self.core.handle("shutdown")
        cid = res["confirmation_id"]
        intent, raw = self.core._pending[cid][0], self.core._pending[cid][1]
        self.core._pending[cid] = (intent, raw, 0, False)  # already expired
        done = self.core.confirm(cid, accept=True)
        self.assertFalse(done["ok"])

    def test_red_is_blocked(self):
        res = self.core.handle("sob file delete koro")
        self.assertFalse(res["ok"])
        self.assertEqual(res["level"], RED)

    def test_emergency_stop_and_resume(self):
        self.core.handle("shutdown")  # pending confirmation exists
        res = self.core.handle("stop")
        self.assertTrue(res["paused"])
        self.assertEqual(self.core.status()["pending_confirmations"], 0)
        blocked = self.core.handle("chrome kholo")
        self.assertFalse(blocked["ok"])
        self.core.handle("resume")
        ok = self.core.handle("somoy koto")
        self.assertTrue(ok["ok"])

    def test_note_add_and_list(self):
        self.core.handle("note rakho kalke deploy")
        res = self.core.handle("note dekhao")
        self.assertIn("kalke deploy", res["message"])

    def test_unknown_command_goes_to_brain(self):
        res = self.core.handle("ajke brishti hobe naki bolo to")
        self.assertTrue(res["ok"])
        self.assertIn("brain-এর জবাব", res["message"])
        self.assertEqual(self.core.brain.asked,
                         ["ajke brishti hobe naki bolo to"])


class FileSearchTests(unittest.TestCase):
    def test_search_respects_blocklist(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "resume-final.pdf").write_text("x")
            (root / ".env").write_text("SECRET=1")
            (root / "my-password.txt").write_text("x")
            (root / "secret-resume.txt").write_text("x")
            core = make_core(tmp, search_folders=[tmp])
            try:
                results = core.executor.search_files("resume")
                names = [Path(r).name for r in results]
                self.assertIn("resume-final.pdf", names)
                self.assertNotIn("secret-resume.txt", names)
                self.assertEqual(core.executor.search_files("password"), [])
                self.assertEqual(core.executor.search_files(".env"), [])
            finally:
                core.storage.close()

    def test_blocked_path_helper(self):
        self.assertTrue(is_blocked_path("C:/proj/.env"))
        self.assertTrue(is_blocked_path("C:/Users/x/.ssh/id_rsa"))
        self.assertFalse(is_blocked_path("C:/Users/x/Documents/resume.pdf"))


class HttpTests(unittest.TestCase):
    def test_endpoints(self):
        from http.server import ThreadingHTTPServer

        with tempfile.TemporaryDirectory() as tmp:
            core = make_core(tmp)
            server = ThreadingHTTPServer(("127.0.0.1", 0), jarvis_server.make_handler(core))
            port = server.server_address[1]
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/") as r:
                    self.assertEqual(r.status, 200)
                    self.assertIn("NASSISTANT", r.read().decode("utf-8"))
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status") as r:
                    status = json.loads(r.read())
                    self.assertIn("paused", status)
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/command",
                    data=json.dumps({"text": "somoy koto"}).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(req) as r:
                    res = json.loads(r.read())
                    self.assertTrue(res["ok"])
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/logs") as r:
                    self.assertGreaterEqual(len(json.loads(r.read())), 1)
            finally:
                server.shutdown()
                server.server_close()
                core.storage.close()



# ----------------------------------------------------------------------
# Phase 2: phone voice
# ----------------------------------------------------------------------
from voice import Speaker, Transcriber, VoiceUnavailable, shorten_for_speech  # noqa: E402


class FakeTranscriber:
    model_name = "base"

    def __init__(self, transcript="somoy koto"):
        self.transcript = transcript
        self.seen_path = None
        self.existed_during = None

    def transcribe(self, audio_path):
        self.seen_path = str(audio_path)
        self.existed_during = os.path.exists(audio_path)
        return self.transcript


class VoiceTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_voice_command_runs_speaks_and_deletes_temp(self):
        fake = FakeTranscriber("somoy koto")
        core = make_core(self.tmp.name, transcriber=fake)
        try:
            res = core.handle_voice(b"fake-audio", ".webm")
            self.assertTrue(res["ok"])
            self.assertEqual(res["transcript"], "somoy koto")
            self.assertIn("সময়", res["message"])
            self.assertTrue(fake.existed_during)
            self.assertFalse(os.path.exists(fake.seen_path),
                             "temp audio must be deleted after transcription")
            self.assertTrue(core.speaker.spoken, "reply should be spoken")
        finally:
            core.storage.close()

    def test_voice_mp4_suffix_accepted(self):
        fake = FakeTranscriber("chrome kholo")
        core = make_core(self.tmp.name, transcriber=fake)
        try:
            res = core.handle_voice(b"fake", ".mp4")
            self.assertTrue(res["ok"])
            self.assertTrue(fake.seen_path.endswith(".mp4"))
        finally:
            core.storage.close()

    def test_empty_transcript_asks_again(self):
        core = make_core(self.tmp.name, transcriber=FakeTranscriber(""))
        try:
            res = core.handle_voice(b"fake", ".webm")
            self.assertFalse(res["ok"])
            self.assertIn("আবার বলো", res["message"])
        finally:
            core.storage.close()

    def test_missing_faster_whisper_friendly_error(self):
        saved = sys.modules.get("faster_whisper", "absent")
        sys.modules["faster_whisper"] = None  # forces ImportError
        try:
            transcriber = Transcriber({"voice": {"model": "base"}})
            with self.assertRaises(VoiceUnavailable) as ctx:
                transcriber.transcribe("whatever.webm")
            self.assertIn("pip install -r requirements.txt", str(ctx.exception))
        finally:
            if saved == "absent":
                sys.modules.pop("faster_whisper", None)
            else:
                sys.modules["faster_whisper"] = saved

    def test_voice_test_command_speaks(self):
        core = make_core(self.tmp.name, transcriber=FakeTranscriber())
        try:
            res = core.handle("voice test")
            self.assertTrue(res["ok"])
            self.assertTrue(core.speaker.spoken)
            self.assertIn("NAssistant", core.speaker.spoken[0])
        finally:
            core.storage.close()

    def test_emergency_stop_stops_speaking(self):
        core = make_core(self.tmp.name, transcriber=FakeTranscriber())
        stopped = []
        core.speaker.stop = lambda: stopped.append(True)
        try:
            core.handle("stop")
            self.assertEqual(stopped, [True])
        finally:
            core.storage.close()

    def test_shorten_for_speech(self):
        long_text = "প্রথম লাইন।\n" + "\n".join("• অনেক লম্বা তালিকা " * 5
                                                  for _ in range(10))
        spoken = shorten_for_speech(long_text)
        self.assertLessEqual(len(spoken), 230)
        self.assertNotIn("•", spoken)
        self.assertEqual(shorten_for_speech(""), "")

    def test_speaker_off_mode_speaks_nothing(self):
        speaker = Speaker({"tts": {"mode": "off"}}, dry_run=True)
        self.assertFalse(speaker.speak("হ্যালো"))
        self.assertEqual(speaker.spoken, [])


class LanSecurityTests(unittest.TestCase):
    def test_lan_refused_with_default_or_weak_pin(self):
        for pin in ["CHANGE-ME", "", "1234", "12"]:
            config = {"lan": {"enabled": True, "pin": pin}}
            self.assertIsNotNone(jarvis_server.lan_problem(config), pin)
        ok = {"lan": {"enabled": True, "pin": "2468"}}
        self.assertIsNone(jarvis_server.lan_problem(ok))
        off = {"lan": {"enabled": False, "pin": "CHANGE-ME"}}
        self.assertIsNone(jarvis_server.lan_problem(off))

    def test_old_config_gets_safe_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.json").write_text("{}", encoding="utf-8")
            config = jarvis_server.load_config(tmp)
        self.assertIn("voice", config)
        self.assertIn("tts", config)
        self.assertIn("lan", config)
        self.assertIn("ai", config)
        self.assertFalse(config["ai"]["enabled"])  # brain is opt-in
        self.assertEqual(config["ai"]["model"], "qwen2.5:3b")

    def test_pin_limiter_locks_after_fails(self):
        limiter = jarvis_server.PinLimiter(max_fails=3, lock_seconds=60)
        self.assertEqual(limiter.check("1.2.3.4", "0000", "2468"), "wrong")
        self.assertEqual(limiter.check("1.2.3.4", "0000", "2468"), "wrong")
        self.assertEqual(limiter.check("1.2.3.4", "0000", "2468"), "locked")
        self.assertEqual(limiter.check("1.2.3.4", "2468", "2468"), "locked")
        self.assertEqual(limiter.check("5.6.7.8", "2468", "2468"), "ok")


class VoiceHttpTests(unittest.TestCase):
    def _serve(self, core, config, test_client_ip=None):
        from http.server import ThreadingHTTPServer
        server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            jarvis_server.make_handler(core, config,
                                       test_client_ip=test_client_ip))
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        return server, server.server_address[1]

    def test_voice_endpoint_with_mocked_transcriber(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = make_core(tmp, transcriber=FakeTranscriber("volume baraw"))
            server, port = self._serve(core, core.config)
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/voice",
                    data=b"fake-audio-bytes",
                    headers={"Content-Type": "audio/webm"},
                )
                with urllib.request.urlopen(req) as r:
                    res = json.loads(r.read())
                self.assertTrue(res["ok"])
                self.assertEqual(res["transcript"], "volume baraw")
                self.assertTrue(core.speaker.spoken)
            finally:
                server.shutdown(); server.server_close(); core.storage.close()

    def test_oversized_audio_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            core = make_core(tmp, transcriber=FakeTranscriber(),
                             config_overrides={"voice": {"max_audio_mb": 1}})
            server, port = self._serve(core, core.config)
            try:
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/voice",
                    data=b"x" * (1024 * 1024 + 1),
                    headers={"Content-Type": "audio/webm"},
                )
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(req)
                self.assertEqual(ctx.exception.code, 413)
            finally:
                server.shutdown(); server.server_close(); core.storage.close()

    def test_pin_required_from_lan_not_localhost(self):
        with tempfile.TemporaryDirectory() as tmp:
            overrides = {"lan": {"enabled": True, "pin": "2468"}}
            core = make_core(tmp, transcriber=FakeTranscriber(),
                             config_overrides=overrides)
            server, port = self._serve(core, core.config,
                                       test_client_ip="192.168.1.50")
            try:
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"http://127.0.0.1:{port}/api/status")
                self.assertEqual(ctx.exception.code, 401)
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}/api/status",
                    headers={"X-Jarvis-Pin": "2468"})
                with urllib.request.urlopen(req) as r:
                    self.assertEqual(r.status, 200)
            finally:
                server.shutdown(); server.server_close()
            server2, port2 = self._serve(core, core.config,
                                         test_client_ip="127.0.0.1")
            try:
                with urllib.request.urlopen(
                        f"http://127.0.0.1:{port2}/api/status") as r:
                    self.assertEqual(r.status, 200)
            finally:
                server2.shutdown(); server2.server_close(); core.storage.close()

    def test_ui_has_mic_button_and_no_green_tag(self):
        html = (BASE / "ui.html").read_text(encoding="utf-8")
        self.assertIn('id="micBtn"', html)
        self.assertIn("MediaRecorder", html)
        self.assertIn("level !== 'green'", html)


# ----------------------------------------------------------------------
# Phase 3: local AI brain (mocked — no real Ollama in tests)
# ----------------------------------------------------------------------
from brain import Brain, BrainUnavailable  # noqa: E402


class BrainTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_brain_disabled_keeps_old_unknown_message(self):
        core = make_core(self.tmp.name,
                         config_overrides={"ai": {"enabled": False}})
        try:
            res = core.handle("ajke brishti hobe naki bolo to")
            self.assertIn("help", res["message"])
            self.assertEqual(core.brain.asked, [])
            self.assertFalse(core.status()["ai_enabled"])
        finally:
            core.storage.close()

    def test_brain_error_gives_bangla_guidance(self):
        brain = Brain({"ai": {"model": "qwen2.5:3b"}})
        error = BrainUnavailable(brain._not_running_message())
        core = make_core(self.tmp.name, brain=FakeBrain(error=error))
        try:
            res = core.handle("react ki bolo to")
            self.assertIn("winget install Ollama.Ollama", res["message"])
            self.assertIn("ollama pull qwen2.5:3b", res["message"])
        finally:
            core.storage.close()

    def test_brain_test_command(self):
        core = make_core(self.tmp.name)
        try:
            for text in ("brain test", "ai test"):
                res = core.handle(text)
                self.assertTrue(res["ok"])
                self.assertIn("AI brain ঠিক আছে", res["message"])
            status = core.status()
            self.assertTrue(status["ai_enabled"])
            self.assertEqual(status["ai_model"], "qwen2.5:3b")
        finally:
            core.storage.close()

    def test_ai_toggle_off_and_on(self):
        core = make_core(self.tmp.name)
        try:
            res = core.handle("ai bondho")
            self.assertIn("বন্ধ করে দিলাম", res["message"])
            res = core.handle("react ki bolo to")
            self.assertIn("help", res["message"])
            self.assertEqual(core.brain.asked, [])
            res = core.handle("brain test")
            self.assertIn("বন্ধ আছে", res["message"])
            res = core.handle("ai chalu")
            self.assertIn("চালু হলো", res["message"])
            res = core.handle("react ki bolo to")
            self.assertIn("brain-এর জবাব", res["message"])
        finally:
            core.storage.close()

    def test_known_commands_never_hit_brain(self):
        core = make_core(self.tmp.name)
        try:
            core.handle("somoy koto")
            core.handle("chrome kholo")
            self.assertEqual(core.brain.asked, [])
        finally:
            core.storage.close()

    def test_history_trimming_and_payload(self):
        brain = Brain({"ai": {"model": "qwen2.5:3b", "history_turns": 2,
                              "max_tokens": 123}})
        payloads = []

        def fake_request(path, payload=None, timeout=None):
            payloads.append((path, payload))
            return {"message": {"content": "ঠিক আছে Coder।"}}

        brain._request_json = fake_request
        for i in range(4):
            self.assertEqual(brain.ask(f"প্রশ্ন {i}"), "ঠিক আছে Coder।")
        # Only the last 2 turns (4 messages) are kept.
        self.assertEqual(len(brain._history), 4)
        self.assertEqual(brain._history[0]["content"], "প্রশ্ন 2")
        path, payload = payloads[-1]
        self.assertEqual(path, "/api/chat")
        self.assertEqual(payload["model"], "qwen2.5:3b")
        self.assertFalse(payload["stream"])
        self.assertEqual(payload["options"]["num_predict"], 123)
        self.assertEqual(payload["messages"][0]["role"], "system")
        self.assertIn("NAssistant", payload["messages"][0]["content"])

    def test_check_model_missing_guidance(self):
        brain = Brain({"ai": {"model": "qwen2.5:3b"}})
        brain._request_json = lambda path, payload=None, timeout=None: {
            "models": [{"name": "llama3.2:3b"}]}
        with self.assertRaises(BrainUnavailable) as ctx:
            brain.check()
        self.assertIn("ollama pull qwen2.5:3b", str(ctx.exception))

    def test_check_ok_when_model_present(self):
        brain = Brain({"ai": {"model": "qwen2.5:3b"}})
        brain._request_json = lambda path, payload=None, timeout=None: {
            "models": [{"name": "qwen2.5:3b"}]}
        self.assertIn("AI brain ঠিক আছে", brain.check())


if __name__ == "__main__":
    unittest.main()

