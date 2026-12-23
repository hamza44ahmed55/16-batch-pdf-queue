"""A line-by-line record of what happened, so an interrupted run can be resumed.

One JSON object per line, appended as each job changes state. Appending rather
than rewriting means a crash loses at most the line being written, and reading
skips a half-written line instead of failing the whole resume.
"""

from __future__ import annotations

import json
from pathlib import Path


class JournalError(Exception):
    """A journal that cannot be read or written, named so the message is useful."""


class Journal:
    def __init__(self, path: Path) -> None:
        self.path = path

    def append(self, record: dict) -> None:
        try:
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        except OSError as error:
            raise JournalError(f"{self.path}: {error.strerror or error}") from None

    def load(self) -> tuple[dict[str, dict], int]:
        """The last record for each job, and how many broken lines were skipped."""
        latest: dict[str, dict] = {}
        broken = 0
        if not self.path.exists():
            return latest, broken
        try:
            text = self.path.read_text(encoding="utf-8")
        except OSError as error:
            raise JournalError(f"{self.path}: {error.strerror or error}") from None
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                broken += 1
                continue
            if not isinstance(record, dict) or "job_id" not in record:
                broken += 1
                continue
            latest[str(record["job_id"])] = record
        return latest, broken
