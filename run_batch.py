#!/usr/bin/env python3
"""Print a batch of PDFs as a queue that survives a bad file.

    python3 run_batch.py papers/ --journal run.jsonl --out spool/
    python3 run_batch.py papers/ --journal run.jsonl --command 'lp -d office'
"""

import sys

from batchqueue.cli import main

if __name__ == "__main__":
    sys.exit(main())
