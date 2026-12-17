"""Map CHP records onto existing public IDs without moving interactions.

A CHP number is unique for one day within one of two series: CHP logs (BC) and
Freeway Service Patrol logs (BCFSP). The XML feed gives that identity in full;
the HTML backup gives the short number plus an area that names the series.
"""

import re
import sqlite3
from datetime import datetime

from .sqlite_utils import sqlite_connection
from .scrapers.chp import CHPSnapshot
from .logging_utils import safe_print

_SHORT = re.compile(r"\d{4}")
_SAME_LOG_SECONDS = 3600


def resolve_chp_identities(incidents, db_file):
    result = CHPSnapshot([], fresh=getattr(incidents, "fresh", True),
                         complete=getattr(incidents, "complete", True))
    reserved = set()
    with sqlite_connection(db_file, row_factory=sqlite3.Row) as conn:
        for original in incidents:
            incident = dict(original)
            problem = (_resolve_native if incident.get("NativeID") else _resolve_short)(conn, incident, reserved)
            key = str(incident["No."]), incident["Date"]
            if not problem and key in reserved:
                problem = "another record has the same identity"
            if problem:
                # Keep other good rows flowing but do not infer disappearances
                # from this incomplete snapshot or invent a replacement ID.
                result.complete = False
                safe_print(f"CHP identity quarantined: {original.get('NativeID') or original.get('No.')} "
                           f"on {incident['Date']}; {problem}")
                continue
            reserved.add(key)
            result.append(incident)
    return result


def _resolve_native(conn, incident, reserved):
    """Set the public ID of a fully identified record."""
    native, date, short = incident["NativeID"], incident["Date"], str(incident.get("No.", ""))
    mapped = conn.execute("SELECT incident_no, date FROM incidents WHERE source='CHP' AND native_id=?", (native,)).fetchone()
    if mapped:
        incident["No."], incident["Date"] = mapped
        return None
    incident["No."] = native
    if (short, date) not in reserved:
        # The backup may have stored this log under its short number.
        row = conn.execute("SELECT * FROM incidents WHERE incident_no=? AND date=? AND source='CHP' AND native_id IS NULL",
                           (short, date)).fetchone()
        if row and _same_log(row, incident, "FSP" in native):
            incident["No."] = short
    return None


def _resolve_short(conn, incident, reserved):
    """Set the public ID of a backup record, or return why that is not possible."""
    short, date = str(incident.get("No.", "")), incident["Date"]
    area = (incident.get("Area") or "").upper()
    derived = None
    if area and _SHORT.fullmatch(short):
        derived = f"{date.replace('-', '')[2:]}BC{'FSP' if 'FSP' in area else ''}{short}"
        row = conn.execute("SELECT * FROM incidents WHERE source='CHP' AND (native_id=? OR (incident_no=? AND date=?))",
                           (derived, derived, date)).fetchone()
        if row:
            # The backup lists no date, so near midnight this can be another day's log.
            if not (_same_place(row, incident) or _about_same_time(row, incident)):
                return f"{derived} is stored with another place and time"
            incident["No."], incident["Date"] = row["incident_no"], row["date"]
            return None
    rows = conn.execute("SELECT * FROM incidents WHERE source='CHP' AND date=? AND (incident_no=? OR native_id LIKE ?)",
                        (date, short, "%" + short)).fetchall()
    if derived:
        stored = [row for row in rows if row["native_id"] is None and _same_log(row, incident, "FSP" in area)]
        # The same identity the XML feed will give, so its return updates this row.
        incident["No."] = stored[0]["incident_no"] if len(stored) == 1 else derived
        return None
    matches = [row for row in rows if _same_place(row, incident) and _same_minute(row, incident)]
    if rows and len(matches) != 1:
        return f"{len(rows)} candidates, {len(matches)} fact matches"
    if matches:
        incident["No."], incident["Date"] = matches[0]["incident_no"], matches[0]["date"]
    return None


def _same_place(row, incident):
    return (row["location"] or "").casefold().split() == (incident.get("Location") or "").casefold().split()


def _same_minute(row, incident):
    return (row["timestamp"] or "")[:16] == (incident.get("Timestamp") or "")[:16]


def _same_log(row, incident, is_fsp):
    """Whether a row stored under a short number is this log.

    Dispatch refines locations, so a changed one is expected when the number,
    day, series and rough time agree. Without a series both facts must match.
    """
    area = (row["area"] or "").upper()
    if not area:
        return _same_place(row, incident) and _same_minute(row, incident)
    return ("FSP" in area) == is_fsp and (_same_place(row, incident) or _about_same_time(row, incident))


def _about_same_time(row, incident):
    try:
        gap = datetime.fromisoformat(row["timestamp"]) - datetime.fromisoformat(incident["Timestamp"])
    except (TypeError, ValueError, KeyError):
        return False
    return abs(gap.total_seconds()) <= _SAME_LOG_SECONDS
