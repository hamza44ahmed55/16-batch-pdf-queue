import tempfile
import unittest
from pathlib import Path

from batchqueue.journal import Journal
from batchqueue.runner import run

GOOD = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n"


class RunnerTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.good = [self.write(f"{name}.pdf", GOOD) for name in ("a", "b", "c")]
        self.bad = self.write("broken.pdf", b"not a pdf")
        self.journal = Journal(self.root / "run.jsonl")

    def write(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def collect(self, seen):
        def handler(job):
            seen.append(job.job_id)
        return handler

    def test_files_are_printed_in_the_order_given(self):
        seen = []
        result = run(self.good, self.collect(seen), journal=self.journal)
        self.assertEqual([Path(j).name for j in seen], ["a.pdf", "b.pdf", "c.pdf"])
        self.assertEqual(len(result.done), 3)

    def test_a_broken_file_is_skipped_and_the_rest_still_print(self):
        seen = []
        result = run([self.good[0], self.bad, self.good[1]], self.collect(seen), journal=self.journal)
        self.assertEqual([Path(j).name for j in seen], ["a.pdf", "b.pdf"])
        self.assertEqual(len(result.skipped), 1)
        self.assertIn("not a PDF", result.skipped[0].reason)
        self.assertTrue(result.ok)

    def test_a_job_that_fails_twice_then_works_is_printed(self):
        tries = {"n": 0}

        def handler(job):
            tries["n"] += 1
            if tries["n"] < 3:
                raise RuntimeError("the printer is busy")
        result = run([self.good[0]], handler, journal=self.journal, attempts=3)
        self.assertEqual(len(result.done), 1)
        self.assertEqual(result.failed, [])

    def test_a_job_that_never_works_is_marked_failed_after_the_attempts(self):
        def handler(job):
            raise RuntimeError("paper jam")
        result = run([self.good[0]], handler, journal=self.journal, attempts=2)
        self.assertEqual(len(result.failed), 1)
        self.assertFalse(result.ok)

    def test_one_failed_job_does_not_stop_the_others(self):
        def handler(job):
            if job.path.name == "a.pdf":
                raise RuntimeError("paper jam")
        result = run(self.good, handler, journal=self.journal, attempts=1)
        self.assertEqual(len(result.failed), 1)
        self.assertEqual(len(result.done), 2)

    def test_a_failure_message_is_recorded(self):
        def handler(job):
            raise RuntimeError("paper jam on tray 2")
        run([self.good[0]], handler, journal=self.journal, attempts=1)
        latest, _ = self.journal.load()
        record = latest[str(self.good[0])]
        self.assertEqual(record["state"], "failed")
        self.assertIn("paper jam", record["reason"])

    def test_a_second_run_does_not_print_what_is_already_done(self):
        seen = []
        run(self.good, self.collect(seen), journal=self.journal)
        seen.clear()
        result = run(self.good, self.collect(seen), journal=self.journal)
        self.assertEqual(seen, [])
        self.assertEqual(len(result.resumed), 3)

    def test_the_wait_is_used_between_tries(self):
        waits = []

        def handler(job):
            raise RuntimeError("busy")
        run([self.good[0]], handler, journal=self.journal, attempts=3, wait_seconds=2, sleep=waits.append)
        self.assertEqual(waits, [2, 2])

    def test_a_dry_run_prints_nothing_and_writes_no_journal(self):
        seen = []
        result = run([self.good[0], self.bad], self.collect(seen), journal=self.journal, dry_run=True)
        self.assertEqual(seen, [])
        self.assertTrue(result.dry_run)
        self.assertFalse((self.root / "run.jsonl").exists())

    def test_a_dry_run_says_which_files_would_print(self):
        result = run([self.good[0], self.bad], lambda job: None, journal=self.journal, dry_run=True)
        self.assertEqual(len(result.order), 1)
        self.assertEqual(len(result.skipped), 1)

    def test_attempts_below_one_is_refused(self):
        with self.assertRaises(ValueError):
            run(self.good, lambda job: None, attempts=0)

    def test_the_same_file_given_twice_is_printed_once(self):
        seen = []
        run([self.good[0], self.good[0]], self.collect(seen), journal=self.journal)
        self.assertEqual(len(seen), 1)


if __name__ == "__main__":
    unittest.main()
