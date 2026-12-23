/* The queue the page runs, written to match batchqueue/ in Python: files come out
   in the order they went in, a file the printer refuses goes to the back of the
   line for its retry, and a file that is not a PDF never reaches the printer. */

export const State = { PENDING: "pending", DONE: "done", FAILED: "failed", SKIPPED: "skipped" };

/* What the printer would do with each file, made explicit so the page can show it.
   `fails` is how many times the printer refuses it before it goes through. */
export function runQueue(files, { attempts = 3 } = {}) {
  if (attempts < 1) throw new Error("a job needs at least one attempt");

  const journal = [];
  const printed = [];
  const skipped = [];
  const failed = [];
  const order = [];
  const queue = [];

  for (const file of files) {
    if (!file.valid) {
      skipped.push({ name: file.name, reason: file.reason || "not a PDF" });
      journal.push({ job: file.name, state: State.SKIPPED, attempts: 0, reason: file.reason || "not a PDF" });
      continue;
    }
    queue.push({ file, attempts: 0, left: file.fails || 0 });
    order.push(file.name);
  }

  while (queue.length) {
    const job = queue.shift();
    job.attempts += 1;
    if (job.left > 0) {
      job.left -= 1;
      if (job.attempts < attempts) {
        journal.push({ job: job.file.name, state: State.PENDING, attempts: job.attempts, reason: "the printer refused it" });
        queue.push(job);           // a retry goes to the back, not the front
        continue;
      }
      journal.push({ job: job.file.name, state: State.FAILED, attempts: job.attempts, reason: "the printer refused it" });
      failed.push(job.file.name);
      continue;
    }
    journal.push({ job: job.file.name, state: State.DONE, attempts: job.attempts, reason: "" });
    printed.push(job.file.name);
  }

  return { order, printed, failed, skipped, journal };
}

/* The same batch taken as a stack instead, to show why a printer is not one. */
export function runStack(files) {
  const stack = [...files];                       // pushed in the order given
  const order = [];
  while (stack.length) order.push(stack.pop().name);   // last in, first out
  return order;
}

export function journalText(journal) {
  return journal
    .map((line) => JSON.stringify({ job_id: line.job, state: line.state, attempts: line.attempts, reason: line.reason }))
    .join("\n");
}
