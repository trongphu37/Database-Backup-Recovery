"""Regression tests for the recovery module. No running MySQL instance is needed."""
import hashlib
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from backup.backup_service import BackupConfig
from recovery.experiment import point_in_time
from recovery.service import RecoveryLab, Snapshot, validate_dump

DATA = b"INSERT INTO books VALUES (1);\n-- Dump completed on 2026-12-19\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "full.sql"
        self.path.write_bytes(DATA)
        self.snap = Snapshot(self.path, sha(DATA), {"tables": {}})
        self.lab = RecoveryLab(BackupConfig())
        self.cur = Mock()
        self.cur.fetchone.return_value = ("server-A",)

    def test_changed_file_prevents_drop(self):
        self.lab._owner = ("server-A", self.lab.target)
        self.path.write_bytes(DATA + b"changed")
        with self.assertRaisesRegex(ValueError, "checksum"):
            self.lab.restore(self.cur, self.snap, self.lab.target)
        self.cur.execute.assert_not_called()

    def test_incomplete_and_schema_selecting_files(self):
        for data in (DATA[:-35], b" USE bookstore_db;\n" + DATA, b"DROP SCHEMA x;\n" + DATA,
                     b"/*!40000 CREATE DATABASE x */;\n" + DATA, b"DELIMITER ;;\n" + DATA):
            with self.subTest(data=data), self.assertRaises(ValueError):
                validate_dump(data, sha(data))

    def test_no_adoption_of_existing_schema(self):
        self.cur.execute.side_effect = [1, RuntimeError("schema exists")]
        with self.assertRaisesRegex(RuntimeError, "schema exists"):
            self.lab.restore(self.cur, self.snap, self.lab.target)
        self.assertFalse(self.lab.owned)
        self.assertEqual(self.cur.execute.call_args.args[0], "CREATE DATABASE " + self.lab.target)

    def test_server_change_blocks_replacement(self):
        self.lab._owner = ("server-B", self.lab.target)
        with self.assertRaisesRegex(ValueError, "instance changed"):
            self.lab.restore(self.cur, self.snap, self.lab.target)
        self.cur.execute.assert_called_once_with("SELECT @@server_uuid")

    def test_no_damage_to_an_unowned_copy(self):
        with self.assertRaisesRegex(ValueError, "verified copy"):
            self.lab.simulate(self.cur, "database", self.lab.target, self.snap, self.snap.base)
        self.cur.execute.assert_called_once_with("SELECT @@server_uuid")

    def test_no_second_failure_before_recovery(self):
        self.lab._owner = ("server-A", self.lab.target)
        with self.assertRaisesRegex(ValueError, "verified copy"):
            self.lab.simulate(self.cur, "delete", self.lab.target, self.snap, {"tables": None})
        self.cur.execute.assert_called_once_with("SELECT @@server_uuid")

    def test_successful_client_exit_is_not_sufficient(self):
        with patch("recovery.service.import_sql"), patch("recovery.service.inspect_db",return_value={}):
            with self.assertRaisesRegex(ValueError, "verification failed"):
                self.lab.restore(self.cur, self.snap, self.lab.target)

    def test_private_log_only(self):
        with self.assertRaisesRegex(ValueError, "isolated"):
            point_in_time(self.lab.cfg, None, self.snap)

    def test_invalid_source_names(self):
        for source in ("bookstore_test_1234567890", "abc; DROP DATABASE x", "bad.schema"):
            with self.assertRaises(ValueError):
                RecoveryLab(BackupConfig(db_name=source))


if __name__ == "__main__":
    unittest.main()
