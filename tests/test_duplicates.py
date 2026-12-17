import os
import tempfile
import unittest
from datetime import datetime
from unittest.mock import patch

from backend import db, duplicates, monitor, routes
from backend.beta import app
from backend.sqlite_utils import sqlite_connection
from scripts import link_duplicates

NOW = datetime(2026, 12, 17, 12)


class DuplicateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.temp.name, "test.db")
        db.init_db(self.path)
        patcher = patch.object(db, "DB_FILE", self.path)
        patcher.start()
        self.addCleanup(self.temp.cleanup)
        self.addCleanup(patcher.stop)

    def add(self, number, time="09:15", notes=(), type="Traffic Hazard", location="I8 E / Lake Murray Wo",
            source="CHP", cross="", date="2026-12-17", active=1, community=""):
        timestamp = f"{date} {time}" + (":00" if len(time) == 5 else "")
        db.save_or_update_incident({
            "No.": number, "NativeID": number if source == "CHP" and "BC" in number else None, "Date": date,
            "Timestamp": timestamp, "Type": type, "Location": location, "Location Desc.": cross,
            "Source": source, "active": active, "Neighborhood": community,
            "Details": [f"[{timestamp}] [{index + 1}] {note}" for index, note in enumerate(notes)],
        }, generate_description_on_insert=False)

    def link(self):
        return duplicates.link_recent(self.path, now=NOW)

    def links(self):
        with sqlite_connection(self.path) as conn:
            return dict(conn.execute("SELECT incident_no, related_incident FROM incidents"))

    def assert_separate(self):
        self.assertEqual(self.link(), 0)
        self.assertEqual(set(self.links().values()), {None})

    def test_one_shared_note_merges_the_patrol_copy(self):
        self.add("261217BC0328", "09:15", ["BOX SPRING IN THE #2 LN"])
        self.add("261217BCFSP0167", "09:17", ["BOX SPRING IN THE #2 LN [Shared]"])
        self.link()
        self.assertEqual(self.links(), {"261217BC0328": None, "261217BCFSP0167": "261217BC0328"})

    def test_different_crash_codes_still_merge(self):
        self.add("261217BC0331", "09:15", ["GRY TESLA VS BLK SUV ON RHS", "1039 METRO"], "Traffic Collision")
        self.add("261217BCFSP0168", "09:18", ["GRY TESLA VS BLK SUV ON RHS"], "Hit and Run No Injuries")
        self.link()
        self.assertEqual(self.links()["261217BCFSP0168"], "261217BC0331")

    def test_unrelated_records_stay_separate(self):
        cases = {
            "no shared notes": (dict(notes=["LADDER IN THE FAST LANE"]), dict(notes=["BLU HOND STALLED ON RHS"])),
            "only bookkeeping in common": (dict(notes=["1039 METRO PD ADVISED"]), dict(notes=["1039 METRO PD ADVISED"])),
            "another location": (dict(notes=["LADDER IN THE FAST LANE"]),
                                 dict(notes=["LADDER IN THE FAST LANE"], location="I8 E / College")),
            "hours apart": (dict(notes=["LADDER IN THE FAST LANE"]), dict(notes=["LADDER IN THE FAST LANE"], time="11:30")),
            "a SIG Alert and its crash": (dict(notes=["BIG RIG BLOCKING THREE LANES"], type="Traffic Collision"),
                                          dict(notes=["BIG RIG BLOCKING THREE LANES"], type="SIG Alert")),
            "cited, but a different event": (dict(notes=["LADDER IN THE FAST LANE"]),
                                             dict(notes=["[CHP] has closed their incident [261217BC0001]", "MATTRESS IN SLOW LANE"])),
            "office maintenance logs": (dict(type="Maintenance", location="1722 E Main St"),
                                        dict(type="Maintenance", location="1722 E Main St")),
        }
        for name, (first, second) in cases.items():
            with self.subTest(name):
                with sqlite_connection(self.path) as conn:
                    conn.execute("DELETE FROM incidents")
                self.add("261217BC0001", **first)
                self.add("261217BC0002", **second)
                self.assert_separate()

    def test_empty_patrol_copy_merges_unless_two_events_fit(self):
        self.add("261217BC0001", "09:15", ["TIRE TREAD IN LANE TWO"])
        self.add("261217BCFSP0001", "09:17")
        self.link()
        self.assertEqual(self.links()["261217BCFSP0001"], "261217BC0001")

        self.add("261217BC0002", "09:15", ["BARREL IN LANE ONE"], location="I5 N / Palomar")
        self.add("261217BC0003", "09:16", ["BUCKET IN LANE ONE"], location="I5 N / Palomar")
        self.add("261217BCFSP0002", "09:17", location="I5 N / Palomar")
        self.assertEqual(self.link(), 0)

    def test_link_outlives_its_evidence_and_later_updates(self):
        self.test_one_shared_note_merges_the_patrol_copy()
        self.add("261217BCFSP0167", "09:17", ["FSP ON SCENE AND CLEARING"])
        self.assertEqual(self.link(), 0)
        self.assertEqual(self.links()["261217BCFSP0167"], "261217BC0328")

    def test_chp_record_takes_over_a_card_the_patrol_started(self):
        note = ["GRY TESLA VS BLK SUV ON RHS"]
        self.add("261217BCFSP0001", "09:10", note)
        self.add("261217BCFSP0002", "09:11", note)
        self.link()
        self.assertEqual(self.links()["261217BCFSP0002"], "261217BCFSP0001")
        self.add("261217BC0009", "09:12", note)
        self.link()
        self.assertEqual(self.links(), {"261217BC0009": None, "261217BCFSP0001": "261217BC0009",
                                        "261217BCFSP0002": "261217BC0009"})

    def test_fire_call_with_a_changed_type_shows_the_current_one(self):
        place = dict(source="SDFD", location="34TH ST", cross="MADISON AVE/ADAMS AVE")
        self.add("SDFD-aaaaaaaa", "04:42", type="STAND BACK HOLD", active=0, **place)
        self.add("SDFD-bbbbbbbb", "04:42", type="Medical", **place)
        self.add("SDFD-cccccccc", "04:42", type="Medical", source="SDFD", location="34TH ST", cross="A ST/B ST")
        self.add("SDFD-dddddddd", "04:43", type="Medical", **place)
        self.link()
        self.assertEqual(self.links(), {"SDFD-aaaaaaaa": "SDFD-bbbbbbbb", "SDFD-bbbbbbbb": None,
                                        "SDFD-cccccccc": None, "SDFD-dddddddd": None})

    def test_sheriff_calls_about_one_event_merge_within_two_minutes(self):
        fire = dict(source="SDSO", location="600 GRANT CT", type="1171 - FIRE", community="VISTA")
        self.add("SDSO-E1", "22:29", **fire)
        self.add("SDSO-E2", "22:31", **fire)
        self.add("SDSO-E3", "22:33", **fire)  # Near the second call, not the first.
        self.add("SDSO-E4", "22:29", **{**fire, "type": "242 - BATTERY"})
        self.add("SDSO-E5", "22:29", **{**fire, "community": "RAMONA"})
        self.link()
        self.assertEqual({k: v for k, v in self.links().items() if v}, {"SDSO-E2": "SDSO-E1"})
        self.assertEqual(self.link(), 0)

    def test_feed_shows_one_card_with_everything_from_both_records(self):
        self.add("261217BC0328", "09:15", ["BOX SPRING IN THE #2 LN"], active=0)
        self.add("261217BCFSP0167", "09:17", ["BOX SPRING IN THE #2 LN", "FSP 801 HAS IT ON RHS",
                                              "[CHP] has closed their incident [261217BC0328]"])
        self.link()
        with sqlite_connection(self.path) as conn:
            conn.execute("INSERT INTO comments (incident_no, comment, timestamp) VALUES ('261217BCFSP0167', 'Saw it', '2')")
            conn.execute("INSERT INTO comments (incident_no, comment, timestamp) VALUES ('261217BC0328', 'First', '1')")
            conn.execute("INSERT INTO likes VALUES ('phone', '261217BCFSP0167', '1')")
            conn.execute("UPDATE incidents SET likes=1 WHERE incident_no='261217BCFSP0167'")
        [card] = db.read_incidents(active_only=True, device_uuid="phone")
        self.assertEqual(card["incident_no"], "261217BC0328")
        self.assertEqual(card["active"], 1)
        self.assertEqual([line.split("] ")[-1] for line in card["Details"]],
                         ["BOX SPRING IN THE #2 LN", "FSP 801 HAS IT ON RHS"])
        self.assertEqual([c["comment"] for c in card["comments"]], ["First", "Saw it"])
        self.assertEqual((card["likes"], card["liked_by_user"]), (1, True))
        self.assertEqual([(d["incident_no"], d["patrol"]) for d in card["duplicates"]], [("261217BCFSP0167", True)])

    def test_unliking_a_card_removes_the_like_on_the_merged_record(self):
        self.test_one_shared_note_merges_the_patrol_copy()
        device = "11111111-1111-4111-8111-111111111111"
        with sqlite_connection(self.path) as conn:
            conn.execute("INSERT INTO likes VALUES (?, '261217BCFSP0167', '1')", (device,))
            conn.execute("UPDATE incidents SET likes=1 WHERE incident_no='261217BCFSP0167'")
        with patch.object(routes, "DB_FILE", self.path), patch.object(routes, "_get_or_create_uuid", return_value=device):
            client = app.test_client()
            self.assertEqual(client.post("/api/incidents/261217BC0328/like").status_code, 400)
            body = client.delete("/api/incidents/261217BC0328/like").get_json()
        self.assertEqual(body, {"likes": 0, "liked_by_user": False})

    def test_monitor_links_once_per_data_change(self):
        with patch.object(monitor, "link_recent", return_value=0) as link, patch.object(monitor, "_linked_revision", None):
            monitor._link_duplicates()
            monitor._link_duplicates()
            self.assertEqual(link.call_count, 1)
            monitor.incident_revision.bump()
            monitor._link_duplicates()
            self.assertEqual(link.call_count, 2)

    def test_history_pass_is_repeatable_and_reversible(self):
        self.add("0328", "09:15", ["BOX SPRING IN THE #2 LN"], date="2025-05-01")
        self.add("0167", "09:17", ["BOX SPRING IN THE #2 LN"], date="2025-05-01")
        self.add("0167", "09:17", ["BOX SPRING IN THE #2 LN"], date="2025-05-02")
        log = os.path.join(self.temp.name, "links.jsonl")
        changes = link_duplicates.plan(self.path)[0]
        link_duplicates.write(self.path, changes, log)
        with sqlite_connection(self.path) as conn:
            rows = conn.execute("SELECT incident_no, date, related_incident, related_date FROM incidents ORDER BY date, incident_no").fetchall()
        self.assertEqual(rows, [("0167", "2025-05-01", "0328", "2025-05-01"), ("0328", "2025-05-01", None, None),
                                ("0167", "2025-05-02", None, None)])
        self.assertEqual(link_duplicates.plan(self.path)[0], {})
        self.assertEqual(link_duplicates.undo(self.path, log), 1)
        self.assertEqual(set(self.links().values()), {None})


if __name__ == "__main__":
    unittest.main()
