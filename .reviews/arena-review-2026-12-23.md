# Arena second opinion, 2026-12-23

The probe answered (200, cost 0.000076 USD), so arena-auto was reachable. The
review itself did not come back:

1. First call, 13066-character payload, max_tokens 12000: the request hit the
   95-second timeout with no bytes returned.
2. Second call, 8944-character payload, max_tokens 2500: 200 in 17 seconds,
   finish_reason `length`, 2500 completion tokens spent entirely on internal
   reasoning, `content` empty.

Cost of the second call 0.001832 USD. Nothing to apply from it, so this pass
stands on the local review only.

The local review found and fixed three things:

- `batchqueue/cli.py` — the spool handler wrote to `out / path.name`, so two
  folders holding a file with the same name produced one file in the spool while
  the run reported both printed. The second now gets a numbered name.
- `batchqueue/cli.py` — the print command was split with `str.split`, so a quoted
  argument (a printer name with a space, a `-c` snippet) was torn apart. Now
  `shlex.split`, and a command that cannot be started is a job failure with the
  reason rather than a traceback.
- `batchqueue/report.py` — a failed job was listed by id only, with no reason. The
  reason is now carried through and printed, which is the part a person needs.

Break-and-restore: `JobQueue.requeue` was changed to put a retry at the front; the
retry-order test failed, and the code was restored.
