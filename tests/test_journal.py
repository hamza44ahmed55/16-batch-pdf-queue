import tempfile
import unittest
from pathlib import Path

from batchqueue.journal import Journal, JournalError


class JournalTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = Path(self.folder.name) / "run.jsonl"

    def test_a_missing_journal_reads_as_empty(self):
        latest, broken = Journal(self.path).load()
        self.assertEqual(latest, {})
        self.assertEqual(broken, 0)

    def test_the_last_record_for_a_job_wins(self):
        journal = Journal(self.path)
        journal.append({"job_id": "a", "state": "pending", "attempts": 0})
        journal.append({"job_id": "a", "state": "done", "attempts": 1})
        latest, broken = journal.load()
        self.assertEqual(latest["a"]["state"], "done")
        self.assertEqual(broken, 0)

    def test_a_half_written_line_is_skipped_not_fatal(self):
        journal = Journal(self.path)
        journal.append({"job_id": "a", "state": "done"})
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write('{"job_id": "b", "sta')
        latest, broken = journal.load()
        self.assertIn("a", latest)
        self.assertEqual(broken, 1)

    def test_a_line_without_a_job_id_is_counted_as_broken(self):
        self.path.write_text('{"state": "done"}\n', encoding="utf-8")
        _, broken = Journal(self.path).load()
        self.assertEqual(broken, 1)

    def test_a_journal_that_cannot_be_written_is_named(self):
        with self.assertRaises(JournalError):
            Journal(Path("/nonexistent-folder-xyz/run.jsonl")).append({"job_id": "a"})


if __name__ == "__main__":
    unittest.main()
