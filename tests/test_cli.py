import io
import json
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from batchqueue.cli import main

GOOD = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n"


def run(argv):
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class CliTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.papers = self.root / "papers"
        self.papers.mkdir()
        for name in ("a", "b", "d"):
            (self.papers / f"{name}.pdf").write_bytes(GOOD)
        (self.papers / "c.pdf").write_bytes(b"not a pdf")
        self.journal = str(self.root / "run.jsonl")
        self.spool = str(self.root / "spool")

    def test_a_batch_prints_and_skips_the_bad_file(self):
        code, out, err = run([str(self.papers), "--journal", self.journal, "--out", self.spool])
        self.assertEqual(code, 0, err)
        self.assertIn("printed 3, failed 0, skipped 1", out)
        self.assertIn("not a PDF", out)
        self.assertEqual(sorted(p.name for p in Path(self.spool).iterdir()), ["a.pdf", "b.pdf", "d.pdf"])

    def test_two_files_with_the_same_name_do_not_overwrite_each_other(self):
        first = self.root / "one"
        second = self.root / "two"
        first.mkdir()
        second.mkdir()
        (first / "x.pdf").write_bytes(GOOD)
        (second / "x.pdf").write_bytes(GOOD + b"second")
        code, out, err = run([str(first / "x.pdf"), str(second / "x.pdf"), "--journal", self.journal, "--out", self.spool])
        self.assertEqual(code, 0, err)
        self.assertEqual(sorted(p.name for p in Path(self.spool).iterdir()), ["x-2.pdf", "x.pdf"])

    def test_a_command_with_a_quoted_argument_is_split_properly(self):
        marker = self.root / "printed.txt"
        command = f"python3 -c import\ sys,sys.argv\ and\ None"  # placeholder replaced below
        command = 'python3 -c "import sys; open(sys.argv[1], \'a\').write(sys.argv[2] + chr(10))"'
        # The command gets the file path appended, so the quoted code must survive.
        code, out, err = run([str(self.papers / "a.pdf"), "--journal", self.journal,
                              "--command", f'python3 -c "import sys; open(\'{marker}\', \'a\').write(sys.argv[-1] + chr(10))"'])
        self.assertEqual(code, 0, err)
        self.assertIn("a.pdf", marker.read_text(encoding="utf-8"))

    def test_a_command_that_does_not_exist_is_a_job_failure_not_a_crash(self):
        code, out, err = run([str(self.papers / "a.pdf"), "--journal", self.journal, "--command", "no-such-printer-command"])
        self.assertEqual(code, 1)
        self.assertIn("cannot run", out + err)

    def test_a_folder_is_read_in_name_order(self):
        code, out, _ = run([str(self.papers), "--journal", self.journal, "--out", self.spool, "--json-report", str(self.root / "r.json")])
        self.assertEqual(code, 0)
        payload = json.loads((self.root / "r.json").read_text(encoding="utf-8"))
        self.assertEqual([Path(p).name for p in payload["order"]], ["a.pdf", "b.pdf", "d.pdf"])

    def test_a_failing_print_command_makes_the_run_fail(self):
        code, out, err = run([str(self.papers), "--journal", self.journal, "--command", "false", "--attempts", "1"])
        self.assertEqual(code, 1)
        self.assertIn("failed 3", out)

    def test_a_working_print_command_prints(self):
        code, out, err = run([str(self.papers), "--journal", self.journal, "--command", "true"])
        self.assertEqual(code, 0, err)
        self.assertIn("printed 3", out)

    def test_the_json_report_is_written(self):
        report = self.root / "report.json"
        run([str(self.papers), "--journal", self.journal, "--out", self.spool, "--json-report", str(report)])
        payload = json.loads(report.read_text(encoding="utf-8"))
        self.assertEqual(len(payload["printed"]), 3)
        self.assertEqual(len(payload["skipped"]), 1)
        self.assertIn("reason", payload["skipped"][0])

    def test_a_dry_run_copies_nothing(self):
        code, out, _ = run([str(self.papers), "--journal", self.journal, "--out", self.spool, "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("would print", out)
        self.assertFalse(Path(self.spool).exists())

    def test_a_second_run_prints_nothing_new(self):
        run([str(self.papers), "--journal", self.journal, "--out", self.spool])
        code, out, _ = run([str(self.papers), "--journal", self.journal, "--out", self.spool])
        self.assertEqual(code, 0)
        self.assertIn("printed 0", out)
        self.assertIn("already printed", out)

    def test_a_missing_file_is_named_and_the_rest_still_runs(self):
        code, out, err = run([str(self.papers / "gone.pdf"), str(self.papers / "a.pdf"), "--journal", self.journal, "--out", self.spool])
        self.assertIn("gone.pdf", err)
        self.assertEqual(code, 0)
        self.assertIn("printed 1", out)

    def test_nothing_to_print_fails(self):
        empty = self.root / "empty"
        empty.mkdir()
        code, _, err = run([str(empty), "--journal", self.journal, "--out", self.spool])
        self.assertEqual(code, 1)
        self.assertIn("nothing to print", err)

    def test_a_destination_is_required(self):
        with self.assertRaises(SystemExit) as caught:
            run([str(self.papers), "--journal", self.journal])
        self.assertEqual(caught.exception.code, 2)

    def test_attempts_below_one_is_refused(self):
        with self.assertRaises(SystemExit) as caught:
            run([str(self.papers), "--journal", self.journal, "--out", self.spool, "--attempts", "0"])
        self.assertEqual(caught.exception.code, 2)

    def test_a_negative_wait_is_refused(self):
        with self.assertRaises(SystemExit) as caught:
            run([str(self.papers), "--journal", self.journal, "--out", self.spool, "--wait", "-1"])
        self.assertEqual(caught.exception.code, 2)

    def test_an_unwritable_journal_is_named(self):
        code, _, err = run([str(self.papers), "--journal", "/nonexistent-folder-xyz/run.jsonl", "--out", self.spool])
        self.assertEqual(code, 1)
        self.assertIn("run.jsonl", err)

    def test_a_journal_full_of_broken_lines_still_runs(self):
        Path(self.journal).write_text('{"job_id": "x"\n', encoding="utf-8")
        code, out, _ = run([str(self.papers), "--journal", self.journal, "--out", self.spool])
        self.assertEqual(code, 0)
        self.assertIn("broken line", out)


if __name__ == "__main__":
    unittest.main()
