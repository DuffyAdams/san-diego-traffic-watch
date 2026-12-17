import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import backup_db


class BackupTests(unittest.TestCase):
    def test_missing_source_preserves_previous_backup(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            old = root / 'traffic_data_2020-01-01_000000_UTC.db'
            old.write_bytes(b'keep')
            with patch.object(backup_db, 'DB_FILE', root / 'missing.db'), patch.object(backup_db, 'BACKUP_DIR', root):
                self.assertEqual(backup_db.main(), 1)
            self.assertEqual(old.read_bytes(), b'keep')
            self.assertEqual(sorted(p.name for p in root.iterdir()), ['.backup.lock', old.name])

    def test_only_validated_rolling_backup_remains(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source = root / 'live.db'
            with sqlite3.connect(source) as db:
                db.execute('pragma journal_mode=wal')
                db.execute('create table records(value text)')
                db.execute("insert into records values ('live')")
            dest = root / 'backups'
            dest.mkdir()
            old = dest / 'traffic_data_2020-01-01_000000_UTC.db'
            old.write_bytes(b'old')
            recovery = dest / 'before-description-fix.db'
            recovery.write_bytes(b'recovery')
            with patch.object(backup_db, 'DB_FILE', source), patch.object(backup_db, 'BACKUP_DIR', dest):
                self.assertEqual(backup_db.main(), 0)
            rolling = list(dest.glob('traffic_data_*.db'))
            self.assertEqual(len(rolling), 1)
            self.assertNotEqual(rolling[0], old)
            with sqlite3.connect(rolling[0]) as db:
                self.assertEqual(db.execute('pragma integrity_check').fetchone(), ('ok',))
                self.assertEqual(db.execute('pragma journal_mode').fetchone(), ('delete',))
                self.assertEqual(db.execute('select * from records').fetchall(), [('live',)])
            self.assertEqual(recovery.read_bytes(), b'recovery')
