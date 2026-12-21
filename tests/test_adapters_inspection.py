import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from selfupdate import Engine, FileState, FileSource, object_fields, UpdateError, CSVSource, ProjectedSource, inspect_state
from selfupdate.cli import main

class ExtensionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
    def test_csv(self):
        path = self.root / "input.csv"
        path.write_text('id,title\n1,"hello, world"\n', encoding="utf-8")
        self.assertEqual(CSVSource(path).fetch(), {"rows":[{"id":"1","title":"hello, world"}]})
        result = Engine(CSVSource(path), object_fields({"rows":"array"}), FileState(self.root/"state")).run()
        self.assertEqual(result.status, "updated")
    def test_invalid_csv(self):
        path = self.root / "input.csv"
        for content, code in [("id,id\n1,2\n","invalid_csv_header"),("id,body\n1\n","invalid_csv_row")]:
            path.write_text(content)
            with self.assertRaisesRegex(UpdateError, code):
                CSVSource(path).fetch()
    def test_csv_limits(self):
        path=self.root/"input.csv"
        path.write_text("id\n1\n2\n")
        with self.assertRaisesRegex(UpdateError,"too_many_csv_rows"):
            CSVSource(path,max_rows=1).fetch()
        with self.assertRaisesRegex(UpdateError,"response_too_large"):
            CSVSource(path,max_bytes=3).fetch()
    def test_projection(self):
        path = self.root / "input.json"
        path.write_text('{"public":"yes","internal":"not published"}')
        projected=ProjectedSource(FileSource(path), ["public"])
        self.assertEqual(projected.fetch(),{"public":"yes"})
        with self.assertRaisesRegex(UpdateError,"missing_projection_field"):
            ProjectedSource(FileSource(path),["missing"]).fetch()
    def test_inspection(self):
        state=FileState(self.root/"state")
        self.assertEqual(inspect_state(state.root).status,"empty")
        path=self.root/"input.json"
        path.write_text('{"a":"b"}')
        result=Engine(FileSource(path),object_fields({"a":"string"}),state).run()
        before=state.latest.read_bytes()
        report=inspect_state(state.root)
        self.assertEqual(report.status,"healthy")
        self.assertEqual(report.latest_hash,result.content_hash)
        self.assertEqual(state.latest.read_bytes(),before)
        (state.snapshots/(result.content_hash+".json")).write_text("{}")
        self.assertEqual(inspect_state(state.root).status,"degraded")
        self.assertEqual(inspect_state(state.root).invalid_snapshots,1)
    def test_missing_latest_snapshot(self):
        state=FileState(self.root/"state")
        state.root.mkdir()
        state.latest.write_text("{}")
        self.assertEqual(inspect_state(state.root).status,"degraded")
    def test_cli_inspection(self):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            status=main(["--inspect","--state-dir",str(self.root/"empty")])
        self.assertEqual(status,0)
        self.assertEqual(json.loads(output.getvalue())["status"],"empty")
        self.assertFalse((self.root/"empty").exists())
