import sqlite3
from contextlib import closing
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import db

class DatabaseTests(unittest.TestCase):
    def test_initialization_and_real_counts(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nested" / "test.db"
            db.init_db(path)
            db.init_db(path)
            self.assertEqual(db.counts(path), dict.fromkeys(db.KINDS, 0))
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.executemany("INSERT INTO resources (kind, title) VALUES (?, ?)", [("paper", "A"), ("paper", "B"), ("experiment", "C"), ("other", "D")])
                fields = [row[1] for row in conn.execute("PRAGMA table_info(resources)")]
            self.assertEqual(fields, ["id", "kind", "title", "url", "summary", "status", "created_at"])
            self.assertEqual(db.counts(path), {"paper": 2, "project": 0, "news": 0, "experiment": 1})

    def test_configured_root(self):
        with tempfile.TemporaryDirectory() as directory, patch.dict("os.environ", {"AI4ROBOT_DATA_ROOT": directory}):
            self.assertEqual(db.database_path(), Path(directory).resolve() / "database" / "research.db")

if __name__ == "__main__":
    unittest.main()
