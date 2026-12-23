"""The command line: collect the files, run the queue, write the journal.

    run_batch.py papers/ --journal run.jsonl --out spool/
    run_batch.py papers/ --journal run.jsonl --command 'lp -d office'
    run_batch.py papers/ --journal run.jsonl --dry-run

The default handler copies each file into a spool folder, which is what a printer
driver does before the printer takes it; --command runs your own print command
once per file instead. Either way the queue keeps going when one file fails.
"""

from __future__ import annotations

import argparse
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from .journal import Journal, JournalError
from .report import as_json, dumps, text_report
from .runner import Result, run


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="run_batch",
        description="Print a batch of PDFs as a queue that survives a bad file.",
    )
    parser.add_argument("paths", nargs="+", help="PDF files, or folders of them")
    parser.add_argument("--journal", required=True, help="the file that records each job, and lets a run resume")
    parser.add_argument("--out", help="folder to copy each file into (the default handler)")
    parser.add_argument("--command", help="a print command to run once per file, with the path appended")
    parser.add_argument("--attempts", type=int, default=3, help="tries per file before it is marked failed (default 3)")
    parser.add_argument("--wait", type=float, default=0.0, help="seconds to wait between tries (default 0)")
    parser.add_argument("--dry-run", action="store_true", help="check the batch and print nothing")
    parser.add_argument("--json-report", help="write the same report as JSON here")
    return parser


def collect(paths: list[str]) -> tuple[list[Path], list[str]]:
    """Files in the order given; a folder contributes its files in name order."""
    files: list[Path] = []
    problems: list[str] = []
    for raw in paths:
        path = Path(raw)
        if path.is_dir():
            found = sorted(p for p in path.iterdir() if p.is_file())
            files.extend(found)
        elif path.exists():
            files.append(path)
        else:
            problems.append(f"{path}: no such file or folder")
    return files, problems


def spool_handler(out: Path):
    def handler(job) -> None:
        out.mkdir(parents=True, exist_ok=True)
        target = out / job.path.name
        # Two folders can hold a file with the same name. Overwriting the first
        # with the second would lose a file and still report both as printed, so
        # the second one gets a numbered name instead.
        counter = 2
        while target.exists():
            target = out / f"{job.path.stem}-{counter}{job.path.suffix}"
            counter += 1
        shutil.copy2(job.path, target)
    return handler


def command_handler(command: str):
    parts = shlex.split(command)

    def handler(job) -> None:
        try:
            finished = subprocess.run(parts + [str(job.path)], capture_output=True, text=True)
        except OSError as error:
            raise RuntimeError(f"cannot run {parts[0]}: {error.strerror or error}") from None
        if finished.returncode != 0:
            detail = (finished.stderr or finished.stdout or "").strip().splitlines()
            raise RuntimeError(detail[-1] if detail else f"the command exited {finished.returncode}")
    return handler


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.attempts < 1:
        parser.error("--attempts must be 1 or more")
    if args.wait < 0:
        parser.error("--wait cannot be negative")
    if not args.dry_run and not args.out and not args.command:
        parser.error("give --out or --command to say where the files go")

    files, problems = collect(args.paths)
    for problem in problems:
        print(f"run_batch: {problem}", file=sys.stderr)
    if not files:
        print("run_batch: nothing to print", file=sys.stderr)
        return 1

    journal = Journal(Path(args.journal))
    handler = command_handler(args.command) if args.command else spool_handler(Path(args.out))
    try:
        result = run(
            files,
            handler,
            journal=journal,
            attempts=args.attempts,
            wait_seconds=args.wait,
            dry_run=args.dry_run,
        )
    except JournalError as error:
        print(f"run_batch: {error}", file=sys.stderr)
        return 1

    print(text_report(result))
    if args.json_report:
        Path(args.json_report).write_text(dumps(as_json(result)), encoding="utf-8")
    return 0 if result.ok else 1
