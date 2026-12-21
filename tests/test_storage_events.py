import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from selfupdate import Engine, SQLiteState, FileSource, object_fields, all_of, field, array_items, UpdateError
from selfupdate.state import canonical, digest

class DataSource:
    def __init__(self, *items): self.items=iter(items)
    def fetch(self):
        item=next(self.items)
        if isinstance(item, Exception): raise item
        return item

class StorageEventsTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"state.db"
        self.state=SQLiteState(self.path,retention=2)
        self.validator=object_fields({"name":"string"})
    def publish(self,name):
        return Engine(DataSource({"name":name}),self.validator,self.state).run()
    def test_sqlite_persists_and_unchanged(self):
        first=self.publish("one")
        self.assertEqual(self.publish("one").status,"unchanged")
        self.assertEqual(SQLiteState(self.path).latest_bytes(),canonical({"name":"one"}))
        self.assertEqual(first.content_hash,digest(self.state.latest_bytes()))
    def test_retention_and_restore(self):
        first=self.publish("one")
        second=self.publish("two")
        self.publish("three")
        with self.assertRaisesRegex(UpdateError,"snapshot_unavailable"):
            self.state.restore(first.content_hash,self.validator)
        self.assertTrue(self.state.restore(second.content_hash,self.validator))
        self.assertEqual(self.state.latest_bytes(),canonical({"name":"two"}))
    def test_revisit_retains_current(self):
        first=self.publish("one")
        self.publish("two")
        self.state.restore(first.content_hash,self.validator)
        self.publish("three")
        self.assertTrue(self.state.restore(first.content_hash,self.validator))
    def test_invalid_preserves_state(self):
        self.publish("good")
        with self.assertRaises(UpdateError):
            Engine(DataSource({"name":False}),self.validator,self.state).run()
        self.assertEqual(self.state.latest_bytes(),canonical({"name":"good"}))
    def test_corrupt_snapshot_rejected(self):
        first=self.publish("one")
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE snapshots SET payload=? WHERE hash=?", (b"{}",first.content_hash))
        with self.assertRaisesRegex(UpdateError,"snapshot_corrupt"):
            self.state.restore(first.content_hash,self.validator)
    def test_transaction_rollback(self):
        first=self.publish("one")
        original=self.state._publish
        def fail(db,content):
            original(db,content)
            raise UpdateError("injected_failure")
        with patch.object(self.state,"_publish",fail):
            with self.assertRaises(UpdateError): self.publish("two")
        self.assertEqual(self.state.latest_bytes(),canonical({"name":"one"}))
        self.assertFalse(self.state.restore(first.content_hash,self.validator))
    def test_nested_validation(self):
        validator=all_of(object_fields({"rows":"array"}),field("rows",array_items(self.validator,min_items=1,max_items=2)))
        validator({"rows":[{"name":"a"}]})
        for value in ({"rows":[]},{"rows":[{"name":True}]},{"rows":[{"name":"a"}]*3}):
            with self.assertRaises(UpdateError): validator(value)
    def test_retry_events(self):
        events=[]
        result=Engine(DataSource(UpdateError("temporary",retryable=True),{"name":"ok"}),self.validator,self.state,pause=lambda _:None,observer=events.append).run()
        self.assertEqual([e.kind for e in events],["started","fetch_attempt","retry","fetch_attempt","updated"])
        self.assertEqual(events[-1].content_hash,result.content_hash)
        self.assertEqual(events[-1].attempt,2)
    def test_failure_events_no_payload(self):
        events=[]
        with self.assertRaises(UpdateError):
            Engine(DataSource({"name":False}),self.validator,self.state,observer=events.append).run()
        self.assertEqual([e.kind for e in events],["started","fetch_attempt","failed"])
        self.assertIsNone(events[-1].content_hash)
    def test_observer_failure_isolated(self):
        def broken(_): raise RuntimeError("observer unavailable")
        self.assertEqual(Engine(DataSource({"name":"ok"}),self.validator,self.state,observer=broken).run().status,"updated")
