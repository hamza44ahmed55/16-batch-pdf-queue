# طابور الطباعة · The print queue

You hand a folder of PDFs to a printer and walk away. One of them is corrupt, the
printer stops on it, and everything after it sits there: the run is dead and you
find out by coming back to a stack of paper and a red light. Printing them one at
a time means standing at the machine, which is the thing you were avoiding. And a
run that dies halfway has no memory: start it again and the files that already
printed print again.

**The idea:** a batch of printing is a queue, not a stack. The file that went in
first comes out first, a file the printer refuses goes to the back of the line
instead of blocking it, and a line-by-line journal means a run that stops can be
started again without reprinting what is done. That is the same queue a printer
spooler is, the same one a message broker keeps, and the same one behind the
"uploading 3 of 12" bar that carries on after one file fails.

Live page: https://hamza44ahmed55.github.io/16-batch-pdf-queue/

## What it does

```bash
python3 run_batch.py papers/ --journal run.jsonl --out spool/
python3 run_batch.py papers/ --journal run.jsonl --command 'lp -d office'
python3 run_batch.py papers/ --journal run.jsonl --dry-run
```

The default handler copies each file into the spool folder, which is what a
printer driver does before the printer takes it; `--command` runs your own print
command once per file, with the path appended. Either way the queue keeps going
when one file fails.

## What it does with a real batch

- **A file that is not a PDF never reaches the printer.** The signature at the
  start and the end marker at the end are checked before the file is queued, so a
  truncated download or a text file named `.pdf` is skipped with a readable reason
  instead of stopping the run.
- **The order is the order you gave.** A folder contributes its files in name
  order, so the same batch always prints the same way. The same file given twice
  prints once.
- **A refusal goes to the back of the line.** A file the printer refuses is tried
  again, and while it waits the files after it get their turn. After the last try
  it is marked failed and the queue keeps moving: one bad file cannot stop the
  batch, which is the whole point.
- **The journal makes a run resumable.** One JSON object per line, appended as
  each job changes state. A second run does not reprint what is already done, and
  a half-written line from a crash is skipped instead of breaking the resume.
- **A dry run checks the batch and prints nothing.** `--dry-run` says which files
  would print and which would be skipped, and writes no journal.
- **Errors are named, not swallowed.** A missing path, a folder with nothing in
  it, a journal that cannot be written: each is a message on stderr. Exit 1 when a
  job failed after its retries, 0 when the run finished (skips are not failures),
  2 for a usage mistake.

## Why a queue and not a stack

A stack hands back the last thing put on it. That is the right shape for undo and
for the back button, and the wrong shape for a print line: it would print the
batch backwards. A queue hands back the first thing put on it, which is the order
the batch was submitted and the order the pages come out. The page shows the same
files through both, side by side.

## The tests

```bash
python3 -m unittest discover -s tests -p 'test_*.py'
node tests/test_queue_js.js
```

44 Python tests cover the file checks (a real PDF, an empty file, a file that is
not a PDF, a truncated file, one that starts late, a missing file, an end marker
that is too far from the end), the queue (order, no duplicates, a retry going to
the back, an empty queue), the journal (the last record winning, a half-written
line, a line with no job id, an unwritable path), the runner (order kept, a broken
file skipped, a job that fails twice then prints, a job that never prints, one
failure not stopping the rest, the failure message recorded, a second run
resuming, the wait between tries, a dry run writing nothing, attempts below one
refused, the same file twice) and the command line (a folder in name order, a
failing and a working print command, the JSON report, the dry run, the second run,
a missing file beside a good one, nothing to print, a missing destination,
attempts and wait validation, an unwritable journal, a journal full of broken
lines).

The browser suite (14 checks) runs the same rules against the page's own copy of
the queue.

## License

MIT. See `LICENSE`.
