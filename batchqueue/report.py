"""Say what the run did, in a shape a person at the printer can read at a glance."""

from __future__ import annotations

import json

from .runner import Result


def text_report(result: Result) -> str:
    lines = []
    if result.dry_run:
        lines.append(f"checked {len(result.order) + len(result.skipped)} file(s), {len(result.order)} would print")
    else:
        lines.append(f"printed {len(result.done)}, failed {len(result.failed)}, skipped {len(result.skipped)}")
    if result.resumed:
        lines.append(f"  {len(result.resumed)} already printed in an earlier run, not printed again")
    if result.broken_journal_lines:
        lines.append(f"  {result.broken_journal_lines} broken line(s) in the journal were ignored")
    if result.skipped:
        lines.append("")
        lines.append("Skipped before the printer:")
        for job in result.skipped:
            lines.append(f"  {job.path}: {job.reason}")
    if result.failed:
        lines.append("")
        lines.append("Failed after the retries:")
        for job_id in result.failed:
            reason = result.failure_reasons.get(job_id, "")
            lines.append(f"  {job_id}: {reason}" if reason else f"  {job_id}")
    return "\n".join(lines)


def as_json(result: Result) -> dict:
    return {
        "printed": result.done,
        "failed": result.failed,
        "failure_reasons": result.failure_reasons,
        "skipped": [{"path": str(job.path), "reason": job.reason} for job in result.skipped],
        "resumed": result.resumed,
        "order": result.order,
        "dry_run": result.dry_run,
    }


def dumps(payload) -> str:
    return json.dumps(payload, ensure_ascii=False, indent=2)
