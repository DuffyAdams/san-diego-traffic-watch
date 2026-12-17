"""Recognise records that agencies logged more than once for a single event.

Nothing is deleted: a duplicate keeps its row and points at the record that
represents the event (``related_incident`` / ``related_date``). The feed, counts
and stats skip rows with a link, and the feed adds their notes, comments and
likes to the record that stays visible.

The same rules serve the live monitor and the one-off pass over stored history
(``scripts/link_duplicates.py``).
"""

import json
import re
import sqlite3
from collections import defaultdict
from datetime import datetime, timedelta

from .api_support import incident_revision
from .config import db_lock, now_pst
from .incident_facts import detail_list, narrative_lines
from .sqlite_utils import sqlite_connection

WINDOW_MINUTES = 90
NOTE_WINDOW_MINUTES = 45
EMPTY_WINDOW_MINUTES = 5
SHERIFF_WINDOW_MINUTES = 2
LIVE_LOOKBACK_HOURS = 24

COLUMNS = ("rowid AS rowid, incident_no, date, timestamp, source, type, location, location_desc, neighborhood, "
           "native_id, active, related_incident, related_date, "
           "CASE WHEN source='CHP' THEN details END AS details")

_CITED = re.compile(r"\b(\d{6})BC(FSP)?(\d{4})\b")
_FREEWAY = re.compile(r"^(?:I|SR|US)\s?\d", re.I)
# Bookkeeping that appears on unrelated incidents, so sharing it proves nothing.
_GENERIC = re.compile(
    r"\b(?:1039|premise|problem changed|rotation request|unit cleared|closed their incident|"
    r"was reopened)\b", re.I)


def _words(value):
    return re.sub(r"\W+", " ", value or "").strip().casefold()


def _place(value):
    return " ".join((value or "").casefold().split())


class Record:
    """The facts of one stored row that decide whether it repeats another."""

    __slots__ = ("rowid", "key", "parent", "source", "active", "type", "place", "cross", "community",
                 "native", "stamp", "time", "notes", "cited")

    def __init__(self, row):
        self.rowid = row["rowid"]
        self.key = row["incident_no"], row["date"]
        self.parent = (row["related_incident"], row["related_date"]) if row["related_incident"] else None
        self.source = row["source"] or "CHP"
        self.active = bool(row["active"])
        self.type = row["type"] or ""
        self.place = _place(row["location"])
        self.cross = _place(row["location_desc"])
        self.community = _place(row["neighborhood"])
        # The backup feed's records carry the same identity as their public number.
        self.native = row["native_id"] or (self.key[0] if _CITED.fullmatch(self.key[0]) else None)
        self.stamp = row["timestamp"] or ""
        try:
            self.time = datetime.fromisoformat(self.stamp[:19])
        except ValueError:
            self.time = None
        self.notes = self.cited = frozenset()
        if self.source == "CHP":
            self.notes = {_words(line) for line in narrative_lines(row["details"])} - {""}
            self.cited = {m.groups() for line in detail_list(row["details"]) for m in _CITED.finditer(line)}

    @property
    def is_fsp(self):
        """True for a Freeway Service Patrol copy; None when the record predates full IDs."""
        return None if not self.native else "FSP" in self.native

    @property
    def specific_notes(self):
        return {note for note in self.notes
                if len(note) >= 10 and len(note.split()) >= 3 and not _GENERIC.search(note)}

    @property
    def denies_relation(self):
        return any("not related" in note for note in self.notes)

    def is_cited_by(self, other):
        if self.native:
            match = _CITED.fullmatch(self.native)
            return bool(match) and match.groups() in other.cited
        day = self.key[1].replace("-", "")[2:]
        return any(day == cited_day and self.key[0] == number for cited_day, _, number in other.cited)


def same_event(a, b):
    """Return the evidence that two records describe one event, or ``None``."""
    if a.source != b.source or not a.place or a.place != b.place or not a.time or not b.time:
        return None
    if a.source == "CHP":
        return _same_chp_event(a, b)
    if a.source in ("SDFD", "SDPD"):
        return _same_city_call(a, b)
    if a.source == "SDSO":
        return _same_sheriff_call(a, b)
    return None


def _same_sheriff_call(a, b):
    """The county numbers every caller, so one event often has several numbers.

    Calls of one type from one block come in over ten times more often within
    two minutes of each other than half an hour apart.
    """
    if a.key[0] == b.key[0]:
        return "same id"
    minutes = abs((a.time - b.time).total_seconds()) / 60
    # Street names repeat across the county, so the community must match too.
    if minutes <= SHERIFF_WINDOW_MINUTES and a.type and a.type == b.type and a.community == b.community:
        return "repeat call"
    return None


def _same_city_call(a, b):
    """City IDs are hashes of listed fields, so an edited field creates a new row."""
    if a.key[0] == b.key[0] and a.type == b.type:
        return "same id"
    if a.stamp[:19] != b.stamp[:19]:
        return None
    if a.source == "SDFD":
        return "same call" if a.cross == b.cross else None
    # Older SDPD rows hold the listing time, with the call time stored as the type.
    if _is_time(a.type) or _is_time(b.type):
        return "same call" if a.type == b.type and a.cross == b.cross else None
    return "same call"


def _is_time(value):
    return bool(re.match(r"\d{4}-\d\d-\d\d ", value))


def _same_chp_event(a, b):
    minutes = abs((a.time - b.time).total_seconds()) / 60
    # A SIG Alert is its own notice, even when a crash caused it.
    if minutes > WINDOW_MINUTES or (a.type == "SIG Alert") != (b.type == "SIG Alert"):
        return None
    if a.denies_relation != b.denies_relation:
        return None
    if a.is_cited_by(b) or b.is_cited_by(a):
        # Dispatch also cross-references neighbouring events, so notes must not differ outright.
        return "cited" if not a.notes or not b.notes or a.notes & b.notes else None
    small, large = sorted((a.notes, b.notes), key=len)
    if not small:
        # Only a patrol copy on a freeway is expected to arrive without notes.
        paired = a.is_fsp != b.is_fsp if a.native and b.native else True
        if (paired and minutes <= EMPTY_WINDOW_MINUTES and a.type == b.type
                and _FREEWAY.match(a.place) and a.type not in ("Maintenance", "Construction", "Traffic Break")):
            return "empty copy"
        return None
    shared = a.specific_notes & b.specific_notes
    if not shared:
        return None
    if small <= large and (minutes <= NOTE_WINDOW_MINUTES or len(shared) >= 2):
        return "same notes"
    if len(shared) >= 2 and len(shared) * 2 >= len(small):
        return "shared notes"
    return None


def _join_repeat_calls(rows, join):
    """Measure from a group's first call, so a steady run never chains into one."""
    first = {}
    for record in rows:
        group = record.type, record.community
        anchor = first.get(group)
        reason = same_event(anchor, record) if anchor else None
        if reason:
            join(anchor, record, reason)
        elif not record.parent:
            first[group] = record


def _leader_rank(record, followed):
    """Lowest wins: the record that should represent the event."""
    if record.source in ("SDFD", "SDPD"):
        # The newest row carries the current call type.
        return not record.active, record.rowid if _is_time(record.type) else -record.rowid
    return (not record.notes, bool(record.is_fsp), record.key not in followed,
            -len(record.notes), record.stamp, record.rowid)


def plan_links(records, reasons=None):
    """Return ``{record: parent key or None}`` for rows whose link should change."""
    by_key, by_place, by_id = defaultdict(list), defaultdict(list), defaultdict(list)
    for record in records:
        by_key[record.key].append(record)
        by_place[record.source, record.place].append(record)
        by_id[record.source, record.key[0]].append(record)
    root = {record: record for record in records}

    def find(record):
        while root[record] is not record:
            root[record] = root[root[record]]
            record = root[record]
        return record

    def join(a, b, reason):
        a, b = find(a), find(b)
        if a is not b:
            root[b] = a
            if reasons is not None and reason:
                reasons.append(reason)

    # A link already made stands, even after its evidence leaves the source feed.
    outside = {}
    for record in records:
        if record.parent:
            parents = [p for p in by_key.get(record.parent, ()) if p is not record]
            if parents:
                join(parents[0], record, None)
            else:
                outside[record] = record.parent
    empty = defaultdict(list)
    for (source, _), rows in by_place.items():
        rows.sort(key=lambda r: (r.stamp, r.rowid))
        if source == "SDSO":
            _join_repeat_calls(rows, join)
            continue
        for index, a in enumerate(rows):
            if a.time is None:
                continue
            for b in rows[index + 1:]:
                if b.time is None or b.time - a.time > timedelta(minutes=WINDOW_MINUTES):
                    break
                if find(a) is not find(b):
                    reason = same_event(a, b)
                    if reason == "empty copy":
                        for one, other in ((a, b), (b, a)):
                            if not one.notes:
                                empty[one].append(other)
                    elif reason:
                        join(a, b, reason)
    for record, others in empty.items():
        # With nothing written down it must fit exactly one event, never bridge two.
        events = {find(other) for other in others} - {find(record)}
        if len(events) == 1:
            join(events.pop(), record, "empty copy")
    for rows in by_id.values():
        # A hashed ID listed again on a later day is still the same call.
        for a, b in zip(rows, rows[1:]):
            if a.source in ("SDFD", "SDPD") and same_event(a, b) == "same id":
                join(a, b, "same id")

    groups = defaultdict(list)
    for record in records:
        groups[find(record)].append(record)
    followed = {record.parent for record in records if record.parent}
    changes = {}
    for members in groups.values():
        away = [outside[m] for m in members if m in outside]
        if away:
            target, leader = away[0], None
        elif len(members) == 1:
            continue
        else:
            leader = min(members, key=lambda r: _leader_rank(r, followed))
            target = leader.key
        for member in members:
            wanted = None if member is leader else target
            if member.parent != wanted:
                changes[member] = wanted
    return changes


def apply_links(conn, changes):
    """Write planned links and bring rows that followed a moved record along."""
    for record, parent in changes.items():
        conn.execute("UPDATE incidents SET related_incident=?, related_date=? WHERE rowid=?",
                     (*(parent or (None, None)), record.rowid))
        if parent and parent != record.key:
            conn.execute("UPDATE incidents SET related_incident=?, related_date=? "
                         "WHERE related_incident=? AND related_date=?", (*parent, *record.key))


def link_recent(db_file, now=None):
    """Link duplicates among the last day's records. Returns how many rows changed."""
    from .description_jobs import sync_job

    since = ((now or now_pst()) - timedelta(hours=LIVE_LOOKBACK_HOURS)).strftime("%Y-%m-%d %H:%M:%S")
    with db_lock:
        with sqlite_connection(db_file, row_factory=sqlite3.Row) as conn:
            rows = conn.execute(f"SELECT {COLUMNS} FROM incidents WHERE timestamp >= ?", (since,)).fetchall()
            changes = plan_links([Record(row) for row in rows])
            if not changes:
                return 0
            apply_links(conn, changes)
            for record in changes:
                # Retires or restores the AI summary job to match the new link.
                row = conn.execute("SELECT * FROM incidents WHERE rowid=?", (record.rowid,)).fetchone()
                sync_job(conn, dict(row))
    incident_revision.bump()
    return len(changes)


# ---------------------------------------------------------------------------
# Reading merged incidents
# ---------------------------------------------------------------------------

# One record may close while another for the same event is still open.
ACTIVE_SQL = """rowid IN (
    SELECT rowid FROM incidents WHERE active = 1
    UNION SELECT lead.rowid FROM incidents AS linked JOIN incidents AS lead
        ON lead.incident_no = linked.related_incident AND lead.date = linked.related_date
    WHERE linked.active = 1 AND linked.related_incident IS NOT NULL)"""


def attach_duplicates(conn, incidents):
    """Fold linked rows into the feed records they repeat, in place."""
    if not incidents:
        return
    marks = ",".join(["(?, ?)"] * len(incidents))
    keys = [value for inc in incidents for value in (inc["incident_no"], inc["date"])]
    rows = conn.execute(
        f"""SELECT incident_no, date, timestamp, type, source, native_id, details, likes, active,
                   related_incident, related_date
            FROM incidents WHERE related_incident IS NOT NULL
             AND (related_incident, related_date) IN (VALUES {marks}) ORDER BY timestamp, incident_no""",
        keys).fetchall()
    children = defaultdict(list)
    for row in rows:
        children[row["related_incident"], row["related_date"]].append(dict(row))
    for inc in incidents:
        linked = children.get((inc["incident_no"], inc["date"]), [])
        own = {inc["incident_no"]}
        inc["duplicates"] = []
        for child in linked:
            inc["active"] = int(bool(inc["active"]) or bool(child["active"]))
            if child["incident_no"] in own:
                continue
            own.add(child["incident_no"])
            if is_unique_id(child["incident_no"]):
                inc["likes"] = (inc["likes"] or 0) + (child["likes"] or 0)
            inc["duplicates"].append({
                "incident_no": child["incident_no"], "timestamp": child["timestamp"], "type": child["type"],
                "patrol": "FSP" in (child["native_id"] or ""),
            })
        inc["_linked_details"] = [child["details"] for child in linked]


def merged_details(details, linked):
    """Add notes only the linked records hold; repeated and closing lines are dropped."""
    seen = {_words(line) for line in narrative_lines(details)}
    extra = []
    for other in linked:
        for line in detail_list(other):
            note = _words(" ".join(narrative_lines([line])))
            if note and note not in seen:
                seen.add(note)
                extra.append(line)
    if not extra:
        return details
    merged = [*details, *extra]
    if all(re.match(r"\[\d{4}-\d\d-\d\d \d\d:\d\d:\d\d\]", line) for line in merged):
        merged.sort(key=lambda line: line[:21])
    return merged


def is_unique_id(incident_no):
    """Short CHP numbers start over every day; all other numbers are unique."""
    return len(str(incident_no)) > 4


def member_ids(conn, incident_no):
    """Every incident number whose reactions show on this incident's card."""
    if not is_unique_id(incident_no):
        return [incident_no]
    rows = conn.execute("SELECT DISTINCT incident_no FROM incidents WHERE related_incident = ?", (incident_no,))
    return [incident_no, *(row[0] for row in rows if row[0] != incident_no and is_unique_id(row[0]))]
