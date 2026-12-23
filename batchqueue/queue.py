"""A first-in-first-out queue of print jobs, and the state each job is in.

A print line is a queue and not a stack: the batch was submitted in an order, and
the first file submitted is the first one printed. A stack would print the last
file first and reverse the run, which is the right shape for undo and the wrong
one for a printer. The queue here is a deque, so taking the next job is O(1) at
either end, and a job that fails goes back to the back of the line rather than
the front: the files after it get their turn while it waits for its retry.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path


class State(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    DONE = "done"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class Job:
    """One file on its way to the printer."""

    job_id: str
    path: Path
    attempts: int = 0
    state: State = State.PENDING
    reason: str = ""

    def retry(self) -> None:
        self.attempts += 1
        self.state = State.PENDING


@dataclass
class JobQueue:
    """The line itself: a deque with the names the run needs."""

    jobs: deque[Job] = field(default_factory=deque)
    seen: set[str] = field(default_factory=set)

    def add(self, job: Job) -> bool:
        """Add a job unless this file is already in the line."""
        if job.job_id in self.seen:
            return False
        self.seen.add(job.job_id)
        self.jobs.append(job)
        return True

    def next_job(self) -> Job | None:
        return self.jobs.popleft() if self.jobs else None

    def requeue(self, job: Job) -> None:
        """Put a failed job back at the end, not at the front."""
        self.jobs.append(job)

    def __len__(self) -> int:
        return len(self.jobs)

    def order(self) -> list[str]:
        """The job ids in the order they will be taken."""
        return [job.job_id for job in self.jobs]
