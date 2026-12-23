"""Decide whether a file is worth sending to the printer before the queue starts.

A print run that dies on the third file wastes the paper of the first two and the
time of whoever is standing at the machine. The cheap checks here are the ones a
printer would fail on anyway: the file is there, it is not empty, it starts with
the PDF signature, and it has an end marker. A file that fails them is not queued
at all; it is reported with the reason, and the rest of the batch carries on.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

SIGNATURE = b"%PDF-"
END_MARKER = b"%%EOF"
# How far from the end the marker may sit: some writers pad the file after it.
END_WINDOW = 2048


@dataclass(frozen=True)
class Check:
    """The verdict on one file, with the reason a person needs."""

    ok: bool
    reason: str = ""


def check_file(path: Path) -> Check:
    """Look at the bytes that decide whether this file can be printed."""
    try:
        size = path.stat().st_size
    except OSError as error:
        return Check(False, f"cannot read: {error.strerror or error}")
    if size == 0:
        return Check(False, "the file is empty")
    try:
        with path.open("rb") as handle:
            head = handle.read(len(SIGNATURE))
            if head != SIGNATURE:
                return Check(False, "not a PDF: the file does not start with %PDF-")
            handle.seek(max(0, size - END_WINDOW))
            tail = handle.read()
    except OSError as error:
        return Check(False, f"cannot read: {error.strerror or error}")
    if END_MARKER not in tail:
        return Check(False, "truncated: no %%EOF in the last 2 KB")
    return Check(True)


def looks_like_pdf(path: Path) -> bool:
    return check_file(path).ok
