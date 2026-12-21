import tempfile
import unittest
from pathlib import Path
from app.validator import validate_payload, ValidationError
from app.updater import update_outputs
from app.changelog import append_entry

class LegacyTests(unittest.TestCase):
    def test_validator_accepts_valid_payload(self):
        payload = {"full_name": "test", "html_url": "https://example.com"}
        self.assertEqual(validate_payload(payload, ["full_name", "html_url"], 1000), payload)
    def test_validator_rejects_missing_fields(self):
        with self.assertRaises(ValidationError):
            validate_payload({}, ["full_name"], 1000)
    def test_updater_writes_latest_and_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory)
            result = update_outputs({"ok": True}, str(p), str(p/"latest.json"), str(p/"snapshots"))
            self.assertTrue((p/"latest.json").exists())
            self.assertTrue(result["content_hash"])
    def test_changelog_appends(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"CHANGELOG.md"
            append_entry(str(path), {"updated_at":"now","snapshot":"x","content_hash":"abc"})
            self.assertIn("abc", path.read_text())
