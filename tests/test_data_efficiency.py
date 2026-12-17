import os
import tempfile
import unittest
from unittest.mock import patch

from backend import db, monitor, routes
from backend.api_support import incident_revision
from backend.sqlite_utils import sqlite_connection


def incident(number="SDPD-1", **changes):
    return {
        "No.": number, "Date": "2026-12-16", "Timestamp": "2026-12-16 10:00:00",
        "Location": "3900 35TH ST", "Type": "BURGLARY ALARM", "Source": "SDPD",
        "Details": ["Division: WESTERN"], "Latitude": 32.7, "Longitude": -117.1, **changes,
    }


class FeedTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = os.path.join(folder.name, "traffic.db")
        for module in (db, monitor, routes):
            patcher = patch.object(module, "DB_FILE", self.path)
            patcher.start()
            self.addCleanup(patcher.stop)
        patch.object(routes, "_record_api_event").start()
        self.addCleanup(patch.stopall)
        db.init_db(self.path)
        routes._clear_response_cache()
        self.client = routes.app.test_client()

    def cycle(self, *records):
        monitor.run_monitor_cycle({"SDPD": lambda: [dict(record) for record in records]})

    def get(self, **headers):
        return self.client.get("/api/incidents?source=SDPD", headers=headers)

    def test_feed_omits_internal_fields(self):
        self.cycle(incident())
        record = self.get().get_json()[0]
        self.assertEqual(set(record), set(db.PUBLIC_FIELDS))
        self.assertEqual(record["Details"], ["Division: WESTERN"])

    def test_unchanged_feed_is_a_304_and_a_change_is_visible_at_once(self):
        self.cycle(incident())
        first = self.get()
        again = self.get(**{"If-None-Match": first.headers["ETag"]})
        self.assertEqual((again.status_code, again.data), (304, b""))
        self.cycle(incident(), incident("SDPD-2"))
        changed = self.get(**{"If-None-Match": first.headers["ETag"]})
        self.assertEqual(changed.status_code, 200)
        self.assertEqual(len(changed.get_json()), 2)

    def test_delisted_incident_is_visible_at_once(self):
        self.cycle(incident())
        self.assertEqual(self.get().get_json()[0]["active"], 1)
        self.cycle()
        self.assertEqual(self.get().get_json()[0]["active"], 0)

    def test_unchanged_cycle_writes_nothing(self):
        self.cycle(incident())
        self.cycle(incident())
        revision = incident_revision.value
        with sqlite_connection(self.path) as conn:
            before = conn.execute("PRAGMA data_version").fetchone()[0]
            self.cycle(incident())
            self.assertEqual(conn.execute("PRAGMA data_version").fetchone()[0], before)
        self.assertEqual(incident_revision.value, revision)


if __name__ == "__main__":
    unittest.main()
