import os
import tempfile
import unittest
from unittest.mock import patch

from backend import db, monitor
from backend.scrapers.chp import CHPSnapshot
from backend.sqlite_utils import sqlite_connection


class MonitorCycleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, 'test.db')
        db.init_db(self.path)
        self.patch = patch.object(monitor, 'DB_FILE', self.path)
        self.patch.start()
        self.db_patch = patch.object(db, 'DB_FILE', self.path)
        self.db_patch.start()
        self.schedule = patch.object(monitor, '_schedule_description_refresh')
        self.schedule.start()
        with sqlite_connection(self.path) as conn:
            conn.executemany("INSERT INTO incidents (incident_no, date, source, active, details, description) VALUES (?, '2026-09-23', ?, 1, '[]', 'Existing description')",
                             [('CHP-1', 'CHP'), ('SDPD-1', 'SDPD')])

    def tearDown(self):
        self.patch.stop()
        self.db_patch.stop()
        self.schedule.stop()
        self.temp.cleanup()

    def active(self):
        with sqlite_connection(self.path) as conn:
            return dict(conn.execute('SELECT incident_no, active FROM incidents'))

    def test_failed_source_is_not_deactivated(self):
        def fail():
            raise RuntimeError('unavailable')
        monitor.run_monitor_cycle({'CHP': fail, 'SDPD': lambda: []})
        self.assertEqual(self.active(), {'CHP-1': 1, 'SDPD-1': 0})

    def test_all_source_failure_preserves_active_records(self):
        def fail():
            raise RuntimeError('unavailable')
        with self.assertRaises(RuntimeError):
            monitor.run_monitor_cycle({'CHP': fail, 'SDPD': fail})
        self.assertEqual(self.active(), {'CHP-1': 1, 'SDPD-1': 1})

    def test_chp_disappearance_requires_two_fresh_polls_and_no_closing_ai(self):
        with patch.object(monitor, 'generate_description') as generate:
            monitor.run_monitor_cycle({'CHP': lambda: []})
            self.assertEqual(self.active()['CHP-1'], 1)
            monitor.run_monitor_cycle({'CHP': lambda: CHPSnapshot([], fresh=False)})
            self.assertEqual(self.active()['CHP-1'], 1)
            monitor.run_monitor_cycle({'CHP': lambda: []})
            self.assertEqual(self.active()['CHP-1'], 0)
            generate.assert_not_called()
        with sqlite_connection(self.path) as conn:
            self.assertEqual(conn.execute("SELECT description FROM incidents WHERE incident_no='CHP-1'").fetchone()[0], 'Existing description')

    def test_sdso_cache_hit_is_not_a_fresh_observation(self):
        from backend.scrapers import sdso
        cached = [{'No.': 'SDSO-1', 'Date': '2026-09-23', 'Source': 'SDSO', 'active': 1}]
        with patch.object(sdso, '_cache', cached), patch.object(sdso, '_last_fetch', 100), \
                patch.object(sdso.time, 'time', return_value=101), patch.object(sdso.requests, 'get') as get:
            result = sdso.scrape_sdso_incidents()
        get.assert_not_called()
        self.assertFalse(result.fresh)
        self.assertEqual(result, cached)
        result[0]['Latitude'] = 32.7
        self.assertNotIn('Latitude', cached[0])

    def test_incomplete_chp_snapshot_updates_good_rows_without_disappearances(self):
        good = {'No.': 'NEW', 'Date': '2026-09-23', 'Source': 'CHP'}
        with patch.object(monitor, 'process_and_save_incident', return_value='NEW') as process:
            for _ in range(2):
                monitor.run_monitor_cycle({'CHP': lambda: CHPSnapshot([good], complete=False)})
        self.assertEqual(process.call_count, 2)
        self.assertEqual(self.active()['CHP-1'], 1)
        with sqlite_connection(self.path) as conn:
            self.assertEqual(conn.execute("SELECT missing_polls FROM incidents WHERE incident_no='CHP-1'").fetchone()[0], 0)

    def test_processing_failure_preserves_source_active_records(self):
        with patch.object(monitor, 'process_and_save_incident', return_value=None):
            for _ in range(2):
                monitor.run_monitor_cycle({'CHP': lambda: [{'No.': 'NEW', 'Date': '2026-09-23'}]})
        self.assertEqual(self.active()['CHP-1'], 1)


if __name__ == '__main__':
    unittest.main()
