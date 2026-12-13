import csv
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PYTHON = sys.executable


class PipelineDemoTests(unittest.TestCase):
    def setUp(self):
        import sqlite3
        db_path = ROOT / "demo.db"
        if db_path.exists():
            with sqlite3.connect(db_path) as db:
                for table in ("staging", "fakta_tanpa_kunci", "fakta"):
                    try:
                        db.execute(f"DELETE FROM {table}")
                    except sqlite3.OperationalError:
                        pass
        (ROOT / "log.log").unlink(missing_ok=True)

    def run_pipeline(self, *args):
        return subprocess.run(
            [PYTHON, str(ROOT / "pipeline.py"), *args],
            cwd=ROOT, capture_output=True, text=True
        )

    def test_normal_pipeline_runs_three_stages(self):
        result = self.run_pipeline("--mode", "upsert", "--reset")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertLess(result.stdout.index("EXTRACT"), result.stdout.index("TRANSFORM"))
        self.assertLess(result.stdout.index("TRANSFORM"), result.stdout.index("LOAD"))

    def test_transform_failure_retries_twice_then_skips_load(self):
        result = self.run_pipeline("--gagal-transform", "--mode", "upsert", "--reset")
        self.assertNotEqual(result.returncode, 0)
        self.assertNotIn("LOAD", result.stdout)
        log = (ROOT / "log.log").read_text(encoding="utf-8")
        self.assertIn("ALERT", log)
        self.assertEqual(log.count("TRANSFORM percobaan"), 3)

    def test_insert_mode_duplicates_rows_but_upsert_is_idempotent(self):
        self.assertEqual(self.run_pipeline("--mode", "insert", "--reset").returncode, 0)
        self.assertEqual(self.run_pipeline("--mode", "insert").returncode, 0)
        import sqlite3
        with sqlite3.connect(ROOT / "demo.db") as db:
            count_insert = db.execute("SELECT COUNT(*) FROM fakta_tanpa_kunci").fetchone()[0]
        self.assertEqual(count_insert, 20)
        self.assertEqual(self.run_pipeline("--mode", "upsert", "--reset").returncode, 0)
        self.assertEqual(self.run_pipeline("--mode", "upsert").returncode, 0)
        with sqlite3.connect(ROOT / "demo.db") as db:
            count_upsert = db.execute("SELECT COUNT(*) FROM fakta").fetchone()[0]
        self.assertEqual(count_upsert, 9)
        # Replaying the same source preserves the complete target contents.
        with sqlite3.connect(ROOT / "demo.db") as db:
            before_replay = db.execute("SELECT * FROM fakta ORDER BY trx_id").fetchall()
        self.assertEqual(self.run_pipeline("--mode", "upsert").returncode, 0)
        with sqlite3.connect(ROOT / "demo.db") as db:
            after_replay = db.execute("SELECT * FROM fakta ORDER BY trx_id").fetchall()
        self.assertEqual(after_replay, before_replay)


if __name__ == "__main__":
    unittest.main()
