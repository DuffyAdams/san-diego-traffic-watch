"""Link records of the same event across all stored history.

Dry run by default. Rows are linked, never deleted; --apply also writes every
changed row's previous link to --log so the pass can be reversed with --undo.

    python -m scripts.link_duplicates
    python -m scripts.link_duplicates --apply --log links.jsonl
    python -m scripts.link_duplicates --undo links.jsonl
"""

import argparse
import json
import sqlite3
from collections import Counter

from backend.config import DB_FILE
from backend.duplicates import COLUMNS, Record, apply_links, plan_links
from backend.sqlite_utils import sqlite_connection

BATCH = 500


def plan(db_file, reasons=None):
    """Plan one agency at a time: records are only ever merged within an agency."""
    totals, before, after, changes = Counter(), Counter(), Counter(), {}
    with sqlite_connection(db_file, row_factory=sqlite3.Row) as conn:
        for source in ("CHP", "SDFD", "SDPD", "SDSO"):
            records = [Record(row) for row in conn.execute(
                f"SELECT {COLUMNS} FROM incidents WHERE source = ?", (source,))]
            planned = plan_links(records, reasons)
            totals[source] = len(records)
            before[source] = sum(1 for record in records if record.parent)
            after[source] = sum(1 for record in records if planned.get(record, record.parent))
            changes.update(planned)
    return changes, totals, before, after


def write(db_file, changes, log_path):
    """Short transactions, so the live monitor is never kept waiting."""
    items = sorted(changes.items(), key=lambda item: item[0].rowid)
    with open(log_path, "x", encoding="utf-8") as log:
        for start in range(0, len(items), BATCH):
            batch = dict(items[start:start + BATCH])
            for record in batch:
                log.write(json.dumps([record.rowid, *(record.parent or (None, None))]) + "\n")
            log.flush()
            with sqlite_connection(db_file) as conn:
                apply_links(conn, batch)
                for record, parent in batch.items():
                    if parent and parent != record.key:
                        # A hidden record no longer needs its own AI summary.
                        conn.execute("UPDATE description_jobs SET status='related' "
                                     "WHERE incident_no=? AND date=? AND status='pending'", record.key)
                        conn.execute("UPDATE incidents SET llm_pending_at=NULL "
                                     "WHERE rowid=? AND llm_pending_at IS NOT NULL", (record.rowid,))


def undo(db_file, log_path):
    with open(log_path, encoding="utf-8") as log:
        rows = [json.loads(line) for line in log]
    for start in range(0, len(rows), BATCH):
        with sqlite_connection(db_file) as conn:
            conn.executemany("UPDATE incidents SET related_incident=?, related_date=? WHERE rowid=?",
                             [(number, date, rowid) for rowid, number, date in rows[start:start + BATCH]])
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--db", default=DB_FILE)
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--log")
    parser.add_argument("--undo", metavar="LOG")
    args = parser.parse_args()
    if args.apply and not args.log:
        parser.error("--apply needs --log")
    if args.undo:
        print(f"Restored {undo(args.db, args.undo)} rows")
        return

    reasons = []
    changes, totals, before, after = plan(args.db, reasons)
    for source, total in totals.items():
        print(f"{source}: {total} records, {before[source]} merged now, {after[source]} after")
    print("New matches:", dict(Counter(reasons)))
    print(f"Rows to change: {len(changes)}")
    if args.apply:
        write(args.db, changes, args.log)
        print(f"Applied. A second pass would change {len(plan(args.db)[0])} rows.")


if __name__ == "__main__":
    main()
