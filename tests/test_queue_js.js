/* The page's copy of the queue has to follow the same rules as the Python one. */

import assert from "node:assert/strict";
import { runQueue, runStack, journalText } from "../docs/queue.js";

let passed = 0;
function check(name, fn) {
  try {
    fn();
    passed += 1;
  } catch (error) {
    console.error(`FAIL ${name}: ${error.message}`);
    process.exitCode = 1;
  }
}

const file = (name, extra = {}) => ({ name, valid: true, ...extra });

check("files print in the order they were given", () => {
  const result = runQueue([file("a"), file("b"), file("c")]);
  assert.deepEqual(result.printed, ["a", "b", "c"]);
});

check("a file that is not a pdf is skipped with its reason", () => {
  const result = runQueue([file("a"), file("notes.txt", { valid: false, reason: "not a PDF" })]);
  assert.deepEqual(result.printed, ["a"]);
  assert.equal(result.skipped.length, 1);
  assert.equal(result.skipped[0].reason, "not a PDF");
});

check("a broken file does not stop the rest of the batch", () => {
  const result = runQueue([file("a"), file("x", { valid: false }), file("b")]);
  assert.deepEqual(result.printed, ["a", "b"]);
});

check("a file the printer refuses once still prints", () => {
  const result = runQueue([file("a", { fails: 1 })], { attempts: 3 });
  assert.deepEqual(result.printed, ["a"]);
  assert.equal(result.failed.length, 0);
});

check("a retry goes to the back of the line", () => {
  const result = runQueue([file("a", { fails: 1 }), file("b"), file("c")], { attempts: 3 });
  assert.deepEqual(result.printed, ["b", "c", "a"]);
});

check("a file that never prints is marked failed after the attempts", () => {
  const result = runQueue([file("a", { fails: 9 })], { attempts: 2 });
  assert.deepEqual(result.failed, ["a"]);
  assert.deepEqual(result.printed, []);
});

check("a failure does not stop the others", () => {
  const result = runQueue([file("a", { fails: 9 }), file("b")], { attempts: 1 });
  assert.deepEqual(result.failed, ["a"]);
  assert.deepEqual(result.printed, ["b"]);
});

check("every job gets a journal line in order", () => {
  const result = runQueue([file("a"), file("b", { valid: false })]);
  assert.equal(result.journal.length, 2);
  assert.equal(result.journal[0].state, "skipped");
  assert.equal(result.journal[1].state, "done");
});

check("the journal says how many tries a file needed", () => {
  const result = runQueue([file("a", { fails: 2 })], { attempts: 3 });
  const done = result.journal.filter((line) => line.state === "done")[0];
  assert.equal(done.attempts, 3);
});

check("the journal text is one json object per line", () => {
  const text = journalText(runQueue([file("a")]).journal);
  const lines = text.split("\n");
  assert.equal(lines.length, 1);
  assert.equal(JSON.parse(lines[0]).state, "done");
});

check("a stack would print the batch backwards", () => {
  const files = [file("a"), file("b"), file("c")];
  assert.deepEqual(runStack(files), ["c", "b", "a"]);
});

check("the queue order and the stack order differ", () => {
  const files = [file("a"), file("b"), file("c")];
  assert.notDeepEqual(runQueue(files).printed, runStack(files));
});

check("an empty batch prints nothing", () => {
  const result = runQueue([]);
  assert.deepEqual(result.printed, []);
  assert.deepEqual(result.order, []);
});

check("attempts below one is refused", () => {
  assert.throws(() => runQueue([file("a")], { attempts: 0 }));
});

console.log(`browser engine: ${passed} checks passed`);
if (process.exitCode) console.error("some checks failed");
