import importlib.util
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "skills" / "send-to-kindle" / "scripts" / "send_to_kindle.py"

spec = importlib.util.spec_from_file_location("send_to_kindle", SCRIPT_PATH)
stk = importlib.util.module_from_spec(spec)
sys.modules["send_to_kindle"] = stk
spec.loader.exec_module(stk)


class TestSendToKindle(unittest.TestCase):
    def test_prefix_similarity_warning(self):
        warn = stk.check_kindle_prefix_similarity("alice@gmail.com", "alice@kindle.com")
        self.assertIsNotNone(warn)
        self.assertIn("Verify Request", warn)

        ok = stk.check_kindle_prefix_similarity("alice@gmail.com", "alice.k99@kindle.com")
        self.assertIsNone(ok)

    def test_dry_run_web_and_smtp(self):
        with tempfile.TemporaryDirectory() as td:
            epub = Path(td) / "demo.epub"
            epub.write_bytes(b"PK\x03\x04dummy-epub-bytes")

            res_web = stk.deliver_web(epub, dry_run=True)
            self.assertTrue(res_web.ok)
            self.assertIn("amazon.com/sendtokindle", res_web.message)

            res_smtp = stk.deliver_smtp(
                epub,
                cfg={"smtp_provider": "gmail"},
                to_email="alice.k99@kindle.com",
                from_email="alice@gmail.com",
                provider_override="gmail",
                dry_run=True,
            )
            self.assertTrue(res_smtp.ok)
            self.assertIn("smtp.gmail.com:465", res_smtp.message)

    def test_size_preflight_blocks_oversized_smtp(self):
        with tempfile.TemporaryDirectory() as td:
            epub = Path(td) / "huge.epub"
            # Sparse 19 MB file (> Gmail 18 MB safe raw cap)
            with open(epub, "wb") as f:
                f.seek(19 * 1024 * 1024)
                f.write(b"\x00")

            res = stk.deliver_smtp(
                epub,
                cfg={"smtp_provider": "gmail"},
                to_email="alice.k99@kindle.com",
                from_email="alice@gmail.com",
                provider_override="gmail",
                dry_run=True,
            )
            self.assertFalse(res.ok)
            self.assertIn("--method web", res.message)

    def test_save_config_strips_secret_keys(self):
        with tempfile.TemporaryDirectory() as td:
            orig_dir, orig_file = stk.CONFIG_DIR, stk.CONFIG_FILE
            try:
                stk.CONFIG_DIR = Path(td)
                stk.CONFIG_FILE = Path(td) / "config.json"
                stk.save_config(
                    {
                        "delivery": "smtp",
                        "to_email": "alice.reader@kindle.com",
                        "smtp_password": "SHOULD_NEVER_BE_SAVED",
                        "resend_api_key": "SECRET_KEY",
                    }
                )
                loaded = stk.load_config()
                self.assertEqual(loaded["delivery"], "smtp")
                self.assertNotIn("smtp_password", loaded)
                self.assertNotIn("resend_api_key", loaded)
            finally:
                stk.CONFIG_DIR, stk.CONFIG_FILE = orig_dir, orig_file


if __name__ == "__main__":
    unittest.main()
