"""Offline schema checks using disposable data. No network or application required."""
import sqlite3
import tempfile
import unittest
from pathlib import Path


class Schema(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.db = sqlite3.connect(Path(folder.name) / "test.db", isolation_level=None)
        self.addCleanup(self.db.close)
        self.sql = self.db.execute
        self.db.executescript(Path(__file__).with_name("001.sql").read_text(encoding="utf-8-sig"))
        self.sql("INSERT INTO probe VALUES ('p','Laptop','portable')")
        self.sql("INSERT INTO profile_revision VALUES ('v','profile',1,0,'{}')")
        self.start("a")

    def start(self, name):
        self.sql("""INSERT INTO run VALUES (?, 'p','v',100,NULL,'Asia/Kolkata',
                    'quick','manual','running','1','{}',NULL)""", (name,))
        self.sql("INSERT INTO run_target VALUES (?,?,'example.test','{}')", (name,name))

    def evidence(self):
        self.sql("""INSERT INTO observation VALUES
            ('o','a','a',0,110,'icmp',4,'192.0.2.1','wifi','timeout',NULL,'{}'),
            ('h','a','a',1,120,'https',4,'192.0.2.1','wifi','observed',9500,'{"status":403}')""")
        self.sql("""INSERT INTO finding VALUES
            ('f','a','a','access','bad',NULL,'Request refused',NULL)""")
        self.sql("INSERT INTO finding_evidence VALUES ('a','f','h','supports')")

    def test_completed_with_refusal_and_missing_rtt(self):
        self.evidence()
        self.sql("UPDATE run SET state='complete',ended_ms=130")
        self.assertEqual(self.sql("""SELECT state, verdict,json_extract(detail,'$.status')
            FROM run JOIN finding ON run.id=finding.run_id
            JOIN finding_evidence e ON e.finding_id=finding.id
            JOIN observation o ON o.id=e.observation_id""").fetchone(), ('complete','bad',403))
        self.assertIsNone(self.sql("SELECT duration_us FROM observation WHERE id='o'").fetchone()[0])

    def test_inconsistent_end_and_concurrent_run(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE run SET state='complete'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.start("b")

    def test_cross_run_link(self):
        self.evidence()
        self.sql("UPDATE run SET state='complete',ended_ms=130")
        self.start("b")
        self.sql("INSERT INTO finding VALUES ('g','b',NULL,'dns','unrated',NULL,'Unknown',NULL)")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("INSERT INTO finding_evidence VALUES ('b','g','h','supports')")

    def test_recovery_and_retention(self):
        self.evidence()
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("DELETE FROM run")
        self.sql("UPDATE run SET state='partial',ended_ms=140,end_reason='interrupted'")
        self.assertEqual(self.sql("SELECT count(*) FROM observation").fetchone()[0], 2)
        self.start("b")
        self.sql("DELETE FROM run WHERE ended_ms < 150")
        for table in ('observation','finding','finding_evidence'):
            self.assertEqual(self.sql(f"SELECT count(*) FROM {table}").fetchone()[0], 0)
        self.assertEqual(self.sql("SELECT run_id FROM run_target").fetchall(), [('b',)])
        self.assertEqual(self.sql("PRAGMA foreign_key_check").fetchall(), [])

    def test_snapshot_and_revision(self):
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE profile_revision SET settings='{}'")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE run_target SET snapshot='[]'")
        self.sql("UPDATE run SET state='cancelled',ended_ms=120")
        with self.assertRaises(sqlite3.IntegrityError):
            self.sql("UPDATE run SET state='complete'")

    def test_backup(self):
        self.evidence()
        with sqlite3.connect(':memory:') as restored:
            self.db.backup(restored)
            self.assertEqual(restored.execute('PRAGMA integrity_check').fetchone(), ('ok',))
            self.assertEqual(restored.execute('PRAGMA user_version').fetchone(), (1,))
            self.assertEqual(restored.execute('SELECT count(*) FROM observation').fetchone(), (2,))
        restored.close()


if __name__ == "__main__":
    unittest.main(verbosity=2)
