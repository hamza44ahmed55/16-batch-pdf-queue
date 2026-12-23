"""Run the batch: check each file, queue the good ones, retry the ones that fail.

The order of work is the order the files were given. A file that is not a PDF is
skipped before it reaches the printer, with the reason recorded. A file the
printer refuses is tried again a fixed number of times and then marked failed, and
the queue keeps moving either way: one bad file cannot stop the run, which is the
whole point of the thing.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from .journal import Journal, JournalError
from .pdf import check_file
from .queue import Job, JobQueue, State

Handler = Callable[[Job], None]


@dataclass
class Result:
    done: list[str] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)
    failure_reasons: dict[str, str] = field(default_factory=dict)
    skipped: list[Job] = field(default_factory=list)
    resumed: list[str] = field(default_factory=list)
    order: list[str] = field(default_factory=list)
    broken_journal_lines: int = 0
    dry_run: bool = False

    @property
    def ok(self) -> bool:
        return not self.failed


def _record(journal: Journal | None, job: Job) -> None:
    if journal is None:
        return
    journal.append(
        {
            "job_id": job.job_id,
            "path": str(job.path),
            "state": job.state.value,
            "attempts": job.attempts,
            "reason": job.reason,
        }
    )


def run(
    paths: list[Path],
    handler: Handler,
    journal: Journal | None = None,
    attempts: int = 3,
    wait_seconds: float = 0.0,
    sleep: Callable[[float], None] = time.sleep,
    dry_run: bool = False,
) -> Result:
    """Work through the batch once, in order, and say what happened to each file."""
    if attempts < 1:
        raise ValueError("a job needs at least one attempt")

    result = Result(dry_run=dry_run)
    already: dict[str, dict] = {}
    if journal is not None and not dry_run:
        already, result.broken_journal_lines = journal.load()

    queue = JobQueue()
    seen: set[str] = set()
    for path in paths:
        job = Job(job_id=str(path), path=path)
        if job.job_id in seen:
            continue
        seen.add(job.job_id)
        check = check_file(path)
        if not check.ok:
            job.state = State.SKIPPED
            job.reason = check.reason
            result.skipped.append(job)
            if not dry_run:
                _record(journal, job)
            continue
        previous = already.get(job.job_id)
        if previous and previous.get("state") == State.DONE.value:
            job.state = State.DONE
            job.attempts = int(previous.get("attempts", 1))
            result.resumed.append(job.job_id)
            continue
        queue.add(job)

    result.order = queue.order()
    if dry_run:
        return result

    while True:
        job = queue.next_job()
        if job is None:
            break
        job.state = State.RUNNING
        job.attempts += 1
        try:
            handler(job)
        except Exception as error:                      # the handler's failure is data, not a crash
            job.reason = str(error) or error.__class__.__name__
            if job.attempts < attempts:
                job.state = State.PENDING
                _record(journal, job)
                if wait_seconds:
                    sleep(wait_seconds)
                queue.requeue(job)
                continue
            job.state = State.FAILED
            _record(journal, job)
            result.failed.append(job.job_id)
            result.failure_reasons[job.job_id] = job.reason
            continue
        job.state = State.DONE
        job.reason = ""
        _record(journal, job)
        result.done.append(job.job_id)
    return result
