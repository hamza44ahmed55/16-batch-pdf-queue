import { runQueue, runStack, journalText } from "./queue.js";

/* The batch is invented for this page: four files that print and one that is not
   a PDF at all. No real document is in here, and nothing leaves the tab. */
const FILES = [
  { name: "a.pdf", valid: true },
  { name: "b.pdf", valid: true },
  { name: "c.pdf", valid: false, reason: { ar: "مش PDF: الملف مش بيبدأ بعلامة \u2066%PDF-\u2069", en: "not a PDF: the file does not start with %PDF-" } },
  { name: "d.pdf", valid: true },
  { name: "e.pdf", valid: true, fails: 2 },
];

const COPY = {
  ar: {
    lang: "ar", toggle: "EN", toggleLabel: "English",
    title: "طابور الطباعة",
    subtitle: "ملف واحد بايظ بيوقف الدفعة كلها، والورق اللي اتطبع قبله خلص.",
    files: "الملفات", run: "الطابور", vs: "طابور ولا مكدس", journal: "السجل", why: "ليه الطابور مش مكدس",
    queueLabel: "طابور: اللي دخل الأول بيطلع الأول",
    stackLabel: "مكدس: اللي دخل الآخر بيطلع الأول",
    stats: (printed, skipped, failed) =>
      `${printed} اتطبعوا، ${skipped} اتخطّى، ${failed} فشل.`,
    skippedLabel: (reason) => `اتخطّى قبل الطابعة: ${reason}`,
    tries: (n) => (n === 1 ? "محاولة واحدة" : n === 2 ? "محاولتين" : `${n} محاولات`),
    vsNote: "نفس الملفات: الطابور بيطبعها بالترتيب اللي جت بيه، والمكدس بيطبعها بالمقلوب. الطابعة عايزة الترتيب.",
    journalNote: "كل سطر اتكتب لحظة ما الملف اتغيّر، والملف اللي خلص مش بيتطبع تاني لو الدفعة اتعادت.",
    badge: "المشروع 16 من 100",
    valid: "PDF سليم", invalid: "مش PDF", flaky: "بيرفض مرتين",
    printedTag: (n) => (n === 1 ? "من أول مرة" : `بعد ${n} محاولات`),
    notes: [
      ["الطابور بيحفظ الترتيب", "الملف اللي دخل الأول بيطلع الأول، وده اللي الطابعة محتاجاه. المكدس بيطلع الأخير الأول، وده مفيد للتراجع مش للطباعة."],
      ["الملف البايظ بيتفحص قبل الطابعة", "الملف بيتقرأ أول بايتاته وآخر علامة فيه قبل ما يتوقف في الطابور، فالبايظ بيتخطّى ومعاه سبب مقروء بدل ما يوقف الدفعة."],
      ["إعادة المحاولة بترجع آخر الطابور", "الملف اللي الطابعة رفضته بيرجع آخر الصف، فالملفات اللي بعده بتاخد دورها، وبعد عدد المحاولات بيتسجل فاشل والطابور بيكمل."],
      ["السجل بيمنع التكرار", "كل تغيير بيتكتب في سطر، فلو الدفعة اتقطعت تكمل من مكانها: اللي خلص مش بيتطبع تاني."],
    ],
  },
  en: {
    lang: "en", toggle: "العربية", toggleLabel: "Arabic",
    title: "The print queue",
    subtitle: "One broken file stops the whole batch, and the paper before it is already spent.",
    files: "The files", run: "The queue", vs: "Queue or stack", journal: "The journal", why: "Why a queue, not a stack",
    queueLabel: "Queue: first in, first out",
    stackLabel: "Stack: last in, first out",
    stats: (printed, skipped, failed) => `${printed} printed, ${skipped} skipped, ${failed} failed.`,
    skippedLabel: (reason) => `Skipped before the printer: ${reason}`,
    tries: (n) => (n === 1 ? "one try" : `${n} tries`),
    vsNote: "The same files: a queue prints them in the order they came, a stack prints them backwards. A printer wants the order.",
    journalNote: "One line per change, written as it happens: a file that is already done is not printed again when the batch runs a second time.",
    badge: "Project 16 of 100",
    valid: "a real PDF", invalid: "not a PDF", flaky: "refused twice",
    printedTag: (n) => (n === 1 ? "first try" : `after ${n} tries`),
    notes: [
      ["A queue keeps the order", "the file that went in first comes out first, which is what a printer needs. A stack hands back the last one first, which is right for undo and wrong for a print line."],
      ["The broken file is caught first", "the first bytes and the end marker are read before the file is queued, so a broken file is skipped with a readable reason instead of stopping the batch."],
      ["A retry goes to the back", "a file the printer refuses goes to the back of the line, so the files after it get their turn; after the last try it is marked failed and the queue keeps moving."],
      ["The journal stops the repeats", "every change is one line, so an interrupted batch resumes where it stopped: what is already done is not printed again."],
    ],
  },
};

const $ = (id) => document.getElementById(id);
let lang = location.hash === "#en" ? "en" : "ar";

function esc(text) {
  return String(text).replace(/[&<>"']/g, (ch) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[ch]));
}

function render() {
  const copy = COPY[lang];
  const result = runQueue(FILES);
  const valid = FILES.filter((file) => file.valid).map((file) => file.name);
  const tries = new Map();
  for (const line of result.journal) {
    if (line.state === "done") tries.set(line.job, line.attempts);
  }

  document.documentElement.lang = copy.lang;
  document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.title = lang === "ar" ? "طابور الطباعة · The print queue" : "The print queue · طابور الطباعة";
  for (const [id, key] of [["title","title"],["subtitle","subtitle"],["files-heading","files"],["run-heading","run"],
    ["vs-heading","vs"],["journal-heading","journal"],["why-heading","why"],["queue-label","queueLabel"],
    ["stack-label","stackLabel"],["vs-note","vsNote"],["journal-note","journalNote"],["badge","badge"]]) {
    $(id).textContent = copy[key];
  }
  $("lang").textContent = copy.toggle;
  $("lang").setAttribute("aria-label", copy.toggleLabel);

  $("files").innerHTML = FILES.map((file) => {
    const tag = !file.valid ? `<span class="tag skip">${esc(copy.invalid)}</span>`
      : file.fails ? `<span class="tag retry">${esc(copy.flaky)}</span>`
      : `<span class="tag ok">${esc(copy.valid)}</span>`;
    return `<li><span class="name">${esc(file.name)}</span>${tag}</li>`;
  }).join("");

  $("stats").innerHTML = `<b class="num">${result.printed.length}</b> ${esc(copy.stats("", result.skipped.length, result.failed.length)).trim()}`;
  $("printed").innerHTML = result.printed.map((name) => {
    const attempts = tries.get(name) || 1;
    return `<li><span class="name">${esc(name)}</span><span class="tag ok">${esc(copy.printedTag(attempts))}</span></li>`;
  }).join("");
  const skippedFile = FILES.find((file) => !file.valid);
  $("skipped").textContent = result.skipped.length && skippedFile ? copy.skippedLabel(skippedFile.reason[lang]) : "";

  $("queue-order").innerHTML = valid.map((name) => `<li>${esc(name)}</li>`).join("");
  $("stack-order").innerHTML = runStack(valid.map((name) => ({ name }))).map((name) => `<li>${esc(name)}</li>`).join("");
  $("journal").textContent = journalText(result.journal);
  $("notes").innerHTML = copy.notes.map(([head, body]) => `<li><b>${esc(head)}.</b> ${esc(body)}</li>`).join("");
}

$("lang").addEventListener("click", () => {
  lang = lang === "ar" ? "en" : "ar";
  render();
  $("lang").focus();
});

render();
