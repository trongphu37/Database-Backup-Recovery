import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import dashboard as lab


class SafetyTests(unittest.TestCase):
    def test_unknown_operation(self):
        with self.assertRaises(ValueError):
            lab.run("arbitrary", None)

    def test_wrong_target(self):
        with patch.object(lab, "snapshot", True):
            for action in [*lab.FAILURES, "restore"]:
                with self.assertRaises(ValueError):
                    lab.run(action, lab.BASE)

    def test_no_snapshot(self):
        with self.assertRaises(ValueError):
            lab.run("restore", lab.TARGET)

    def test_cross_origin(self):
        response = lab.app.test_client().post("/api/delete", base_url="http://127.0.0.1:8765",
                                             json={}, headers={"Origin": "https://example.org"})
        self.assertEqual(response.status_code, 403)

    def test_changed_dump(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.sql"
            path.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                lab.restore(None, None, path, "incorrect")


if __name__ == "__main__":
    unittest.main()
