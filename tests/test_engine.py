import contextlib
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from selfupdate import Engine, FileState, FileSource, HTTPSource, UpdateError, object_fields
from selfupdate.cli import main
from selfupdate.state import canonical, digest

class Source:
    def __init__(self, *values): self.values = iter(values)
    def fetch(self):
        value = next(self.values)
        if isinstance(value, Exception): raise value
        return value

class EngineTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.state = FileState(self.root, 2)
        self.validate = object_fields({"name": "string"})
    def run_value(self, value):
        return Engine(Source(value), self.validate, self.state).run()
    def test_first_update_and_unchanged(self):
        first = self.run_value({"name":"one", "x":1})
        before = self.state.latest.stat().st_mtime_ns
        second = self.run_value({"x":1, "name":"one"})
        self.assertEqual((first.status, second.status), ("updated", "unchanged"))
        self.assertEqual(first.content_hash, second.content_hash)
        self.assertEqual(before, self.state.latest.stat().st_mtime_ns)
        self.assertEqual(len(list(self.state.snapshots.glob("*.json"))), 1)
    def test_invalid_preserves_state(self):
        self.run_value({"name":"good"})
        before = self.state.latest.read_bytes()
        with self.assertRaises(UpdateError): self.run_value({"name":False})
        self.assertEqual(before, self.state.latest.read_bytes())
    def test_retry(self):
        pauses=[]
        r=Engine(Source(UpdateError("retry", retryable=True), {"name":"ok"}), self.validate, self.state, pause=pauses.append).run()
        self.assertEqual(r.attempts,2)
        self.assertEqual(pauses,[1])
    def test_exhaustion_preserves_state(self):
        self.run_value({"name":"good"})
        failure=UpdateError("retry",retryable=True)
        with self.assertRaises(UpdateError): Engine(Source(failure,failure), self.validate,self.state,2,pause=lambda _:None).run()
        self.assertEqual(json.loads(self.state.latest.read_text()),{"name":"good"})
    def test_nonretryable(self):
        pauses=[]
        with self.assertRaises(UpdateError): Engine(Source(UpdateError("invalid")),self.validate,self.state,pause=pauses.append).run()
        self.assertEqual(pauses,[])
    def test_retention_restore(self):
        self.run_value({"name":"one"})
        two=self.run_value({"name":"two"})
        self.run_value({"name":"three"})
        self.assertEqual(len(list(self.state.snapshots.glob("*.json"))),2)
        self.assertTrue(self.state.restore(two.content_hash,self.validate))
        self.assertEqual(json.loads(self.state.latest.read_text()),{"name":"two"})
        with self.assertRaises(UpdateError): self.state.restore("../bad",self.validate)
    def test_corrupt_snapshot(self):
        r=self.run_value({"name":"one"})
        (self.state.snapshots/(r.content_hash+".json")).write_text("{}")
        with self.assertRaises(UpdateError): self.state.restore(r.content_hash,self.validate)
    def test_file_limits_json(self):
        p=self.root/"input"
        p.write_text('{"name":"long"}')
        with self.assertRaises(UpdateError): FileSource(p,4).fetch()
        p.write_text('{"bad":NaN}')
        with self.assertRaises(UpdateError): FileSource(p).fetch()
    def test_http_url_safety(self):
        for url in ("http://example.com", "https://user:pass@example.com", "file:///etc/passwd"):
            with self.assertRaises(UpdateError): HTTPSource(url)
    def test_bool_is_not_number(self):
        with self.assertRaises(UpdateError): object_fields({"n":"number"})({"n":True})
    def test_missing_config_cli(self):
        with patch.dict(os.environ,{},clear=True), contextlib.redirect_stderr(io.StringIO()) as stderr:
            status=main(["--state-dir",str(self.root)])
        self.assertEqual(status,1)
        self.assertIn("source_not_configured",stderr.getvalue())
    def test_payload_limit_for_custom_adapter(self):
        with self.assertRaises(UpdateError): Engine(Source({"name":"long"}),self.validate,self.state,max_bytes=5).run()
    def test_atomic_failure_preserves_latest(self):
        self.run_value({"name":"first"})
        original=self.state.latest.read_bytes()
        with patch("selfupdate.state.os.replace",side_effect=OSError):
            with self.assertRaises(UpdateError): self.run_value({"name":"second"})
        self.assertEqual(original,self.state.latest.read_bytes())

if __name__ == "__main__": unittest.main()
