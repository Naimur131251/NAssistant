"""NAssistant Phase 4 + 5 tests — dry-run/mocked, nothing real happens."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["JARVIS_DRY_RUN"] = "1"

from actions import ActionExecutor  # noqa: E402
from core import GREEN, YELLOW, JarvisCore  # noqa: E402
from storage import Storage  # noqa: E402
import jarvis as jarvis_server  # noqa: E402
import tray  # noqa: E402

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
    model = "qwen2.5:3b"

    def ask(self, text):
        return "AI উত্তর।"

    def check(self):
        return "AI brain ঠিক আছে ✅"


class FakeTranscriber:
    model_name = "base"

    def transcribe(self, audio_path):
        return "somoy koto"


def make_core(tmpdir, config_overrides=None):
    config = json.loads((BASE / "config.example.json").read_text(encoding="utf-8"))
    config["websites"].update(SAMPLE_SITES)
    config["projects"].update(SAMPLE_PROJECTS)
    config["ai"]["enabled"] = True
    for key, value in (config_overrides or {}).items():
        if isinstance(value, dict) and isinstance(config.get(key), dict):
            config[key].update(value)
        else:
            config[key] = value
    storage = Storage(Path(tmpdir) / "test.db")
    executor = ActionExecutor(config, dry_run=True)
    return JarvisCore(config, storage, executor,
                      transcriber=FakeTranscriber(), brain=FakeBrain())


class Phase4ParserTests(unittest.TestCase):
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
        return intent

    def test_project_commands(self):
        intent = self.check("niconhub project kholo", "project_open")
        self.assertEqual(intent.args["project"], "niconhub")
        self.check("niconhub folder kholo", "project_folder")
        self.check("niconhub run koro", "project_run", YELLOW)
        self.check("niconhub dev chalao", "project_run", YELLOW)
        self.check("shebaslot server run koro", "project_run", YELLOW)
        self.check("jarvis project kholo", "project_open")
        # Bare site name still opens the website, not the project.
        self.check("niconhub kholo", "open_url")
        self.check("rpl kholo", "open_url")

    def test_folder_and_drive_commands(self):
        intent = self.check("downloads kholo", "open_folder")
        self.assertTrue(intent.args["path"].endswith("Downloads"))
        self.check("documents kholo", "open_folder")
        self.check("desktop kholo", "open_folder")
        intent = self.check("g drive kholo", "open_folder")
        self.assertEqual(intent.args["path"], "G:\\")
        # YouTube search must not become the Music folder.
        self.check("youtube e gan chalao", "open_url")

    def test_volume_set_and_query(self):
        intent = self.check("volume 50 koro", "volume_set")
        self.assertEqual(intent.args["percent"], 50)
        intent = self.check("volume 150 koro", "volume_set")
        self.assertEqual(intent.args["percent"], 100)  # clamped
        self.check("volume koto ache", "volume_query")
        self.check("volume baraw", "volume_up")  # old command intact

    def test_shutdown_timer_and_cancel(self):
        intent = self.check("30 minute por pc off koro",
                            "shutdown_timer", YELLOW)
        self.assertEqual(intent.args["seconds"], 1800)
        intent = self.check("1 ghonta por pc off koro",
                            "shutdown_timer", YELLOW)
        self.assertEqual(intent.args["seconds"], 3600)
        self.check("shutdown batil koro", "shutdown_cancel")
        self.check("shutdown", "power", YELLOW)  # old command intact

    def test_routine_clipboard_status_backup(self):
        self.check("kaj suru koro", "routine_start")
        self.check("kaj sesh", "routine_end", YELLOW)
        self.check("clipboard e ki ache", "clipboard_read")
        intent = self.check("clipboard e rakho hello world",
                            "clipboard_write")
        self.assertEqual(intent.args["text"], "hello world")
        self.check("ram koto free", "pc_status")
        self.check("disk e jayga koto", "pc_status")
        self.check("backup nao", "backup")
        self.check("prothom file ta kholo", "open_search_result")


class ReminderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = make_core(self.tmp.name)
        # Fixed clock: 2026-12-18 21:00 local.
        self.now = datetime(2026, 12, 18, 21, 0).timestamp()
        self.core._now = lambda: self.now

    def tearDown(self):
        self.core.storage.close()
        self.tmp.cleanup()

    def test_relative_reminder_parse(self):
        intent = self.core.parse(
            "10 minute por mone koriye dao deploy korte hobe")
        self.assertEqual(intent.action, "reminder_add")
        self.assertEqual(intent.args["text"], "deploy korte hobe")
        self.assertEqual(intent.args["due_at"], self.now + 600)
        intent = self.core.parse("1 ghonta por reminder dao class ache")
        self.assertEqual(intent.args["due_at"], self.now + 3600)
        intent = self.core.parse("১০ মিনিট পর মনে করিয়ে দাও ওষুধ খেতে হবে")
        self.assertEqual(intent.action, "reminder_add")
        self.assertEqual(intent.args["due_at"], self.now + 600)

    def test_clock_reminder_parse(self):
        intent = self.core.parse("kal sokal 9 tay reminder dao class ache")
        due = datetime.fromtimestamp(intent.args["due_at"])
        self.assertEqual((due.day, due.hour, due.minute), (19, 9, 0))
        intent = self.core.parse("ajke rat 9:30 tay reminder dao ghumao")
        due = datetime.fromtimestamp(intent.args["due_at"])
        # 21:30 today is still ahead of the 21:00 fake clock.
        self.assertEqual((due.day, due.hour, due.minute), (18, 21, 30))

    def test_reminder_add_list_cancel(self):
        res = self.core.handle("10 minute por mone koriye dao deploy")
        self.assertTrue(res["ok"])
        self.assertIn("Reminder বসিয়ে দিলাম", res["message"])
        res = self.core.handle("reminder dekhao")
        self.assertIn("deploy", res["message"])
        self.assertEqual(self.core.status()["reminders_pending"], 1)
        res = self.core.handle("reminder batil koro")
        self.assertIn("বাতিল", res["message"])
        self.assertEqual(self.core.status()["reminders_pending"], 0)

    def test_reminder_fires_and_speaks(self):
        self.core.handle("10 minute por mone koriye dao deploy korte hobe")
        self.assertEqual(self.core.check_reminders(self.now + 599), [])
        fired = self.core.check_reminders(self.now + 600)
        self.assertEqual(len(fired), 1)
        self.assertTrue(any("deploy" in s for s in self.core.speaker.spoken))
        logs = self.core.storage.list_logs()
        self.assertTrue(any(l["command"] == "[reminder]" for l in logs))
        # Fired once only.
        self.assertEqual(self.core.check_reminders(self.now + 700), [])

    def test_reminder_survives_restart(self):
        self.core.handle("10 minute por mone koriye dao deploy")
        db_path = Path(self.tmp.name) / "test.db"
        self.core.storage.close()
        storage2 = Storage(db_path)
        try:
            self.assertEqual(len(storage2.list_reminders()), 1)
        finally:
            storage2.close()
        # Reopen for tearDown.
        self.core.storage = Storage(db_path)


class Phase4FlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = make_core(self.tmp.name)

    def tearDown(self):
        self.core.storage.close()
        self.tmp.cleanup()

    def test_project_missing_folder_bangla_error(self):
        res = self.core.handle("niconhub project kholo")
        self.assertIn("পেলাম না", res["message"])
        self.assertIn("config.json", res["message"])

    def test_project_run_needs_confirm(self):
        res = self.core.handle("niconhub run koro")
        self.assertIn("confirmation_id", res)
        done = self.core.confirm(res["confirmation_id"], accept=True)
        self.assertTrue(done["ok"])

    def test_shutdown_timer_confirm_and_cancel(self):
        res = self.core.handle("30 minute por pc off koro")
        self.assertIn("confirmation_id", res)
        done = self.core.confirm(res["confirmation_id"], accept=True)
        self.assertIn("Dry-run", done["message"])
        res = self.core.handle("shutdown batil koro")
        self.assertIn("Dry-run", res["message"])

    def test_routine_start_and_end(self):
        res = self.core.handle("kaj suru koro")
        self.assertIn("routine চালু", res["message"])
        res = self.core.handle("kaj sesh")
        self.assertIn("confirmation_id", res)
        done = self.core.confirm(res["confirmation_id"], accept=False)
        self.assertIn("করলাম না", done["message"])

    def test_clipboard_dry_run_and_log_redaction(self):
        res = self.core.handle("clipboard e rakho gopon lekha")
        self.assertIn("Dry-run", res["message"])
        res = self.core.handle("clipboard e ki ache")
        self.assertIn("Dry-run", res["message"])
        logs = json.dumps(self.core.storage.list_logs(), ensure_ascii=False)
        self.assertNotIn("gopon lekha", logs)

    def test_pc_status_and_volume_dry_run(self):
        res = self.core.handle("ram koto free")
        self.assertIn("RAM", res["message"])
        res = self.core.handle("volume 50 koro")
        self.assertIn("50%", res["message"])
        res = self.core.handle("volume koto ache")
        self.assertIn("Volume", res["message"])

    def test_open_first_search_result(self):
        root = Path(self.tmp.name)
        (root / "resume-final.pdf").write_text("x")
        self.core.config["allowed_search_folders"] = [self.tmp.name]
        res = self.core.handle("file khujo resume")
        self.assertIn("prothom file ta kholo", res["message"])
        res = self.core.handle("prothom file ta kholo")
        self.assertIn("Dry-run", res["message"])
        self.assertIn("resume-final.pdf", res["message"])

    def test_open_search_result_without_search(self):
        res = self.core.handle("prothom file ta kholo")
        self.assertIn("আগে file খুঁজতে হবে", res["message"])


class Phase5Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.core = make_core(self.tmp.name)

    def tearDown(self):
        self.core.storage.close()
        self.tmp.cleanup()

    def test_phone_voice_speak_text_replaces_pc_speech(self):
        res = self.core.handle_voice(b"fake", ".webm", phone_voice_ok=True)
        self.assertTrue(res["ok"])
        self.assertIn("speak_text", res)
        self.assertIn("সময়", res["speak_text"])
        self.assertEqual(self.core.speaker.spoken, [],
                         "PC speaker stays quiet when phone speaks")

    def test_phone_without_bn_voice_pc_speaks(self):
        res = self.core.handle_voice(b"fake", ".webm", phone_voice_ok=False)
        self.assertNotIn("speak_text", res)
        self.assertTrue(self.core.speaker.spoken)

    def test_phone_typed_command_speak_text(self):
        res = self.core.handle("somoy koto", source="phone",
                               phone_voice_ok=True)
        self.assertIn("speak_text", res)
        res = self.core.handle("somoy koto", source="pc",
                               phone_voice_ok=True)
        self.assertNotIn("speak_text", res)

    def test_phone_voice_config_off(self):
        core = make_core(self.tmp.name,
                         config_overrides={"tts": {"phone_voice": False}})
        try:
            res = core.handle("somoy koto", source="phone",
                              phone_voice_ok=True)
            self.assertNotIn("speak_text", res)
        finally:
            core.storage.close()

    def test_backup_dry_run_and_real_copy(self):
        res = self.core.handle("backup nao")
        self.assertIn("Dry-run", res["message"])
        # Real copy in a temp NAssistant folder.
        root = Path(self.tmp.name)
        jarvis_dir = root / "jarvis"
        (jarvis_dir / "data").mkdir(parents=True)
        (jarvis_dir / "certs").mkdir()
        (jarvis_dir / "config.json").write_text('{"pin": "x"}')
        (jarvis_dir / "data" / "jarvis.db").write_bytes(b"db")
        (jarvis_dir / "certs" / "jarvis.pem").write_text("cert")
        config = {"backup": {"folder": str(root / "backups")}}
        saved = os.environ.pop("JARVIS_DRY_RUN", None)
        try:
            executor = ActionExecutor(config, dry_run=False,
                                      base_dir=jarvis_dir)
            message = executor.backup(now=datetime(2026, 12, 18, 21, 30, 0))
        finally:
            if saved is not None:
                os.environ["JARVIS_DRY_RUN"] = saved
        dest = root / "backups" / "2026-12-18_213000"
        self.assertTrue((dest / "config.json").is_file())
        self.assertTrue((dest / "jarvis.db").is_file())
        self.assertTrue((dest / "certs" / "jarvis.pem").is_file())
        self.assertIn("কাউকে পাঠিও না", message)

    def test_autostart_create_status_remove(self):
        spec = importlib.util.spec_from_file_location(
            "setup_autostart", BASE / "scripts" / "setup_autostart.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        target = Path(self.tmp.name) / "Startup"
        launcher = module.create_autostart(
            target_dir=target, jarvis_dir=Path(self.tmp.name) / "jarvis",
            python_exe=Path("C:/Python/pythonw.exe"))
        content = launcher.read_text(encoding="utf-8")
        self.assertIn("jarvis.py", content)
        self.assertIn("JARVIS_NO_BROWSER=1", content)
        self.assertEqual(module.autostart_status(target), launcher)
        self.assertTrue(module.remove_autostart(target))
        self.assertIsNone(module.autostart_status(target))
        self.assertFalse(module.remove_autostart(target))

    def test_tray_guarded_off_windows(self):
        if not sys.platform.startswith("win"):
            self.assertFalse(tray.start_tray(self.core))

    def test_old_config_gets_phase45_defaults(self):
        old = Path(self.tmp.name) / "old"
        old.mkdir()
        (old / "config.json").write_text(
            '{"projects": {"niconhub": {"label": "NIconHub",'
            ' "path": "G:/PH/Test/niconhub", "aliases": ["niconhub"],'
            ' "dev_command": "npm run dev"}}}', encoding="utf-8")
        config = jarvis_server.load_config(old)
        # The owner's own projects survive; generic defaults merge in.
        self.assertIn("niconhub", config["projects"])
        self.assertIn("my-project", config["projects"])
        self.assertIn("routine", config)
        self.assertFalse(config["tray"]["enabled"])
        self.assertTrue(config["tts"]["phone_voice"])
        status = self.core.status()
        self.assertIn("reminders_pending", status)
        self.assertIn("phone_voice", status)

    def test_ui_phone_voice_local_only(self):
        html = (BASE / "ui.html").read_text(encoding="utf-8")
        self.assertIn("speechSynthesis", html)
        self.assertIn("localService", html)
        self.assertIn("X-Jarvis-Phone-Voice", html)
        self.assertIn("speak_text", html)


if __name__ == "__main__":
    unittest.main()
