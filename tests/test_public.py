"""Public-ready tests: fresh download, first run, setup wizard helpers."""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ["JARVIS_DRY_RUN"] = "1"

import jarvis as jarvis_server  # noqa: E402
from brain import Brain  # noqa: E402

BASE = Path(__file__).resolve().parent.parent


def load_wizard():
    spec = importlib.util.spec_from_file_location(
        "setup_wizard", BASE / "scripts" / "setup_wizard.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class FirstRunTests(unittest.TestCase):
    def test_config_created_from_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.example.json").write_bytes(
                (BASE / "config.example.json").read_bytes())
            config = jarvis_server.load_config(tmp)
            self.assertTrue(Path(tmp, "config.json").is_file())
            self.assertFalse(config["lan"]["enabled"])
            self.assertFalse(config["ai"]["enabled"])
            self.assertIn("my-project", config["projects"])
            self.assertIn("youtube", config["websites"])

    def test_config_created_without_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = jarvis_server.load_config(tmp)
            self.assertTrue(Path(tmp, "config.json").is_file())
            self.assertIn("lan", config)
            self.assertEqual(config["owner_name"], "")

    def test_existing_config_never_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.json").write_text(
                '{"owner_name": "Rahim", "lan": {"enabled": true,'
                ' "pin": "97531"}}', encoding="utf-8")
            Path(tmp, "config.example.json").write_text(
                "{}", encoding="utf-8")
            config = jarvis_server.load_config(tmp)
            self.assertEqual(config["owner_name"], "Rahim")
            self.assertEqual(config["lan"]["pin"], "97531")
            _path, created = jarvis_server.ensure_config(tmp)
            self.assertFalse(created)

    def test_example_config_has_no_personal_defaults(self):
        text = (BASE / "config.example.json").read_text(encoding="utf-8")
        for personal in ("G:\\\\PH", "niconhub", "ruet-premier",
                         "e-railway.vercel", "nbox-tv.vercel"):
            self.assertNotIn(personal, text)
        cfg = json.loads(text)
        self.assertEqual(cfg["lan"]["pin"], "CHANGE-ME")
        self.assertFalse(cfg["lan"]["enabled"])

    def test_brain_prompt_uses_owner_name(self):
        brain = Brain({"owner_name": "Rahim", "ai": {"enabled": True}})
        self.assertIn("Rahim", brain.system_prompt)
        self.assertNotIn("{owner}", brain.system_prompt)
        anon = Brain({})
        self.assertFalse(anon.enabled)  # brain is opt-in for the public


class WizardHelperTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wiz = load_wizard()

    def test_pin_rules(self):
        for bad in ("", "1234", "0000", "12", "CHANGE-ME"):
            self.assertFalse(self.wiz.valid_pin(bad), bad)
        self.assertTrue(self.wiz.valid_pin("97531"))
        self.assertTrue(self.wiz.valid_pin(self.wiz.generate_pin()))

    def test_apply_settings_is_pure(self):
        original = {"owner_name": "", "lan": {"enabled": False,
                                              "pin": "CHANGE-ME"}}
        updated = self.wiz.apply_settings(original, owner_name=" Rahim ",
                                          pin="97531", enable_lan=True)
        self.assertEqual(original["lan"]["pin"], "CHANGE-ME")
        self.assertEqual(updated["owner_name"], "Rahim")
        self.assertEqual(updated["lan"]["pin"], "97531")
        self.assertTrue(updated["lan"]["enabled"])
        self.assertEqual(updated["lan"]["cert_file"], "certs/jarvis.pem")

    def test_detect_lan_ip_mocked(self):
        fake = mock.MagicMock()
        fake.__enter__.return_value.getsockname.return_value = \
            ("192.168.1.50", 12345)
        with mock.patch.object(self.wiz.socket, "socket",
                               return_value=fake):
            self.assertEqual(self.wiz.detect_lan_ip(), "192.168.1.50")

    def test_wizard_config_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.example.json").write_bytes(
                (BASE / "config.example.json").read_bytes())
            config = self.wiz.load_or_create_config(tmp)
            config = self.wiz.apply_settings(
                config, owner_name="Rahim", pin="97531", enable_lan=True)
            self.wiz.write_config(config, tmp)
            saved = json.loads(Path(tmp, "config.json").read_text(
                encoding="utf-8"))
            self.assertEqual(saved["owner_name"], "Rahim")
            self.assertTrue(saved["lan"]["enabled"])

    def test_mkcert_command_and_phone_steps(self):
        cmd = self.wiz.mkcert_command("mkcert.exe", "192.168.1.50",
                                      Path("certs"))
        self.assertIn("192.168.1.50", cmd)
        self.assertIn("localhost", cmd)
        steps = self.wiz.phone_ca_steps(r"C:\Users\x\AppData\Local\mkcert",
                                        "192.168.1.50")
        self.assertIn("rootCA.pem", steps)
        self.assertIn("rootCA-key.pem", steps)  # warned never to send
        self.assertIn("https://192.168.1.50:8765", steps)

    def test_setup_bat_and_license_exist(self):
        bat = (BASE / "setup.bat").read_text(encoding="utf-8")
        self.assertIn("config.example.json", bat)
        self.assertIn("-m pip install -r requirements.txt", bat)
        self.assertIn("NAssistant.lnk", bat)
        self.assertIn("setup_wizard.py", bat)
        license_text = (BASE / "LICENSE").read_text(encoding="utf-8")
        self.assertIn("MIT License", license_text)
        self.assertIn("MD Naimur Rahman", license_text)
        gitignore = (BASE / ".gitignore").read_text(encoding="utf-8")
        for entry in ("config.json", "data/", "certs/", "*.pem", "*.key",
                      "__pycache__/", "NAssistantBackup/"):
            self.assertIn(entry, gitignore)

    def test_safety_layer_present(self):
        security = (BASE / "SECURITY.md").read_text(encoding="utf-8")
        for phrase in ("কখনো করবে না", "NEVER", "Emergency Stop",
                       "100% local", "Uninstall", "gitignored"):
            self.assertIn(phrase, security)
        readme = (BASE / "README.md").read_text(encoding="utf-8")
        self.assertIn("নিরাপদ কিনা? / Is it safe?", readme)
        self.assertIn("SECURITY.md", readme)
        # Safety section must come before Quick Start for new users.
        self.assertLess(readme.index("Is it safe?"),
                        readme.index("Quick Start"))
        ui = (BASE / "ui.html").read_text(encoding="utf-8")
        self.assertIn("safetyCard", ui)
        self.assertIn("nassistantSafetySeen", ui)
        self.assertIn("নিরাপত্তা / Safety", ui)
        bat = (BASE / "setup.bat").read_text(encoding="utf-8")
        self.assertIn("Nothing is uploaded", bat)
        note = (BASE / "NOTE.txt").read_text(encoding="utf-8")
        self.assertIn("নিরাপদ কিনা? ভয় ছাড়া ব্যবহার করো", note)


class UiSettingsTests(unittest.TestCase):
    def test_ui_defaults_dark_bangla(self):
        with tempfile.TemporaryDirectory() as tmp:
            config = jarvis_server.load_config(tmp)
            self.assertEqual(config["ui"], {"theme": "dark",
                                            "language": "bn"})

    def test_ui_merge_and_invalid_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.json").write_text(json.dumps({
                "owner_name": "Coder",
                "ui": {"theme": "light", "language": "en"}}),
                encoding="utf-8")
            config = jarvis_server.load_config(tmp)
            self.assertEqual(config["owner_name"], "Coder")
            self.assertEqual(config["ui"]["theme"], "light")
            self.assertEqual(config["ui"]["language"], "en")
            Path(tmp, "config.json").write_text(json.dumps({
                "ui": {"theme": "neon", "language": "xx"}}),
                encoding="utf-8")
            config = jarvis_server.load_config(tmp)
            self.assertEqual(config["ui"], {"theme": "dark",
                                            "language": "bn"})

    def test_save_ui_settings_preserves_other_keys(self):
        with tempfile.TemporaryDirectory() as tmp:
            Path(tmp, "config.json").write_text(json.dumps({
                "owner_name": "Coder",
                "lan": {"enabled": True, "pin": "97531"}}),
                encoding="utf-8")
            config = jarvis_server.load_config(tmp)
            ui = jarvis_server.save_ui_settings(
                config, theme="light", language="banglish", base_dir=tmp)
            self.assertEqual(ui, {"theme": "light",
                                  "language": "banglish"})
            saved = json.loads(Path(tmp, "config.json").read_text(
                encoding="utf-8"))
            self.assertEqual(saved["owner_name"], "Coder")
            self.assertEqual(saved["lan"]["pin"], "97531")
            self.assertEqual(saved["ui"]["language"], "banglish")
            # Invalid values ignored, valid ones kept.
            jarvis_server.save_ui_settings(
                config, theme="neon", language="xx", base_dir=tmp)
            saved = json.loads(Path(tmp, "config.json").read_text(
                encoding="utf-8"))
            self.assertEqual(saved["ui"]["theme"], "light")

    def test_ui_html_has_theme_and_language_controls(self):
        ui = (BASE / "ui.html").read_text(encoding="utf-8")
        for marker in ("langSelect", "themeBtn", "body.light",
                       "nassistantTheme", "nassistantLanguage",
                       "/api/settings", "আসসালামু আলাইকুম",
                       "Banglish", "First time? No fear",
                       "Prothombar? Voy nei"):
            self.assertIn(marker, ui)

    def test_wizard_ui_settings_pure(self):
        wiz = load_wizard()
        updated = wiz.apply_settings({}, ui_language="en",
                                     ui_theme="light")
        self.assertEqual(updated["ui"], {"language": "en",
                                         "theme": "light"})
        updated = wiz.apply_settings({}, ui_language="xx",
                                     ui_theme="neon")
        self.assertEqual(updated["ui"], {"language": "bn",
                                         "theme": "dark"})

    def test_example_config_ui_defaults(self):
        cfg = json.loads((BASE / "config.example.json").read_text(
            encoding="utf-8"))
        self.assertEqual(cfg["ui"], {"language": "bn", "theme": "dark"})


if __name__ == "__main__":
    unittest.main()
