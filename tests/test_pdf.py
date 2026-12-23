import tempfile
import unittest
from pathlib import Path

from batchqueue.pdf import check_file

GOOD = b"%PDF-1.4\n1 0 obj\n<<>>\nendobj\ntrailer\n%%EOF\n"


class PdfCheckTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)

    def write(self, name, data):
        path = Path(self.folder.name) / name
        path.write_bytes(data)
        return path

    def test_a_real_pdf_passes(self):
        self.assertTrue(check_file(self.write("ok.pdf", GOOD)).ok)

    def test_an_empty_file_is_refused(self):
        check = check_file(self.write("empty.pdf", b""))
        self.assertFalse(check.ok)
        self.assertIn("empty", check.reason)

    def test_a_file_that_is_not_a_pdf_is_refused_with_the_reason(self):
        check = check_file(self.write("notes.txt", b"shopping list\n"))
        self.assertFalse(check.ok)
        self.assertIn("%PDF-", check.reason)

    def test_a_truncated_pdf_is_refused(self):
        check = check_file(self.write("cut.pdf", b"%PDF-1.4\n1 0 obj\n"))
        self.assertFalse(check.ok)
        self.assertIn("truncated", check.reason)

    def test_a_pdf_that_starts_late_is_refused(self):
        check = check_file(self.write("shifted.pdf", b"  " + GOOD))
        self.assertFalse(check.ok)

    def test_a_missing_file_is_refused_with_a_message(self):
        check = check_file(Path(self.folder.name) / "gone.pdf")
        self.assertFalse(check.ok)
        self.assertIn("cannot read", check.reason)

    def test_the_end_marker_is_looked_for_near_the_end_only(self):
        check = check_file(self.write("lying.pdf", b"%PDF-1.4\n%%EOF\n" + b"x" * 4096))
        self.assertFalse(check.ok)


if __name__ == "__main__":
    unittest.main()
