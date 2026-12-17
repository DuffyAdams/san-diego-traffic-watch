#!/usr/bin/env python3
"""Create and validate a SQLite snapshot, retaining one rolling backup."""
from __future__ import annotations

import fcntl
import os
import re
import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
DB_FILE = ROOT_DIR / "service-data" / "traffic_data.db"
BACKUP_DIR = ROOT_DIR / "backups" / "rolling"
ROLLING_NAME = re.compile(r"traffic_data_\d{4}-\d{2}-\d{2}_\d{6}(?:_\d{6})?_UTC\.db\Z")


def main() -> int:
    BACKUP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    with (BACKUP_DIR / ".backup.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        temporary = None
        try:
            fd, name = tempfile.mkstemp(prefix=".traffic-backup-", suffix=".tmp", dir=BACKUP_DIR)
            os.close(fd)
            temporary = Path(name)
            with closing(sqlite3.connect(DB_FILE.resolve().as_uri() + "?mode=ro", uri=True)) as source, closing(sqlite3.connect(temporary)) as target:
                source.backup(target)
                if target.execute("PRAGMA journal_mode=DELETE").fetchone() != ("delete",):
                    raise RuntimeError("could not make backup standalone")
                result = target.execute("PRAGMA integrity_check").fetchall()
                if result != [("ok",)]:
                    raise RuntimeError(f"integrity_check failed: {result}")
            timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d_%H%M%S_%f_UTC")
            backup_path = BACKUP_DIR / f"traffic_data_{timestamp}.db"
            os.replace(temporary, backup_path)
            temporary = None
            print(f"Created validated backup: {backup_path}")
            for old in BACKUP_DIR.iterdir():
                if old != backup_path and ROLLING_NAME.fullmatch(old.name) and old.is_file():
                    old.unlink()
                    print(f"Removed old backup: {old}")
            return 0
        except (OSError, sqlite3.Error, RuntimeError) as exc:
            print(f"Backup failed: {exc}", file=sys.stderr)
            return 1
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
