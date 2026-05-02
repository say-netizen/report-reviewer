let selectedFile = null;

const dropZone   = document.getElementById("dropZone");
const fileInput  = document.getElementById("fileInput");
const fileInfo   = document.getElementById("fileInfo");
const fileNameEl = document.getElementById("fileName");
const submitBtn  = document.getElementById("submitBtn");
const loading    = document.getElementById("loading");
const error      = document.getElementById("error");
const errorMsg   = document.getElementById("errorMessage");
const results    = document.getElementById("results");

dropZone.addEventListener("dragover",  (e) => { e.preventDefault(); dropZone.classList.add("drag-over"); });
dropZone.addEventListener("dragleave", ()  => dropZone.classList.remove("drag-over"));
dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("drag-over");
  const f = e.dataTransfer.files[0];
  f && f.name.toLowerCase().endsWith(".pdf") ? setFile(f) : showError("PDFファイルのみ対応しています");
});
fileInput.addEventListener("change", (e) => { if (e.target.files[0]) setFile(e.target.files[0]); });

function setFile(file) {
  selectedFile = file;
  fileNameEl.textContent = file.name;
  fileInfo.classList.remove("hidden");
  submitBtn.disabled = false;
  hideError();
  results.classList.add("hidden");
}

function clearFile() {
  selectedFile = null;
  fileInput.value = "";
  fileInfo.classList.add("hidden");
  submitBtn.disabled = true;
}

async function submitFile() {
  if (!selectedFile) return;
  loading.classList.remove("hidden");
  results.classList.add("hidden");
  hideError();
  submitBtn.disabled = true;

  try {
    const fd = new FormData();
    fd.append("file", selectedFile);
    const res  = await fetch("/api/review", { method: "POST", body: fd });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || "添削中にエラーが発生しました");
    renderResults(data);
  } catch (e) {
    showError(e.message);
  } finally {
    loading.classList.add("hidden");
    submitBtn.disabled = false;
  }
}

// ── grade config ──────────────────────────────────────────
const GRADE_CONFIG = {
  A: { bg: "#dcfce7", color: "#15803d", barColor: "#22c55e" },
  B: { bg: "#dbeafe", color: "#1d4ed8", barColor: "#3b82f6" },
  C: { bg: "#fef3c7", color: "#b45309", barColor: "#f59e0b" },
  D: { bg: "#ffedd5", color: "#c2410c", barColor: "#f97316" },
  F: { bg: "#fee2e2", color: "#dc2626", barColor: "#ef4444" },
};

function renderResults(data) {
  const grade  = data.grade || "C";
  const cfg    = GRADE_CONFIG[grade] || GRADE_CONFIG.C;
  const score  = data.score || 0;

  // Score card
  const badge = document.getElementById("gradeBadge");
  badge.textContent = grade;
  badge.style.background = cfg.bg;
  badge.style.color = cfg.color;

  document.getElementById("scoreNum").textContent = score;
  document.getElementById("resultFilename").textContent = data.filename || "";

  const bar = document.getElementById("scoreBar");
  bar.style.background = cfg.barColor;
  setTimeout(() => { bar.style.width = score + "%"; }, 50);

  document.getElementById("summary").textContent = data.summary || "";

  // Category scores
  const catEl = document.getElementById("categoryScores");
  catEl.innerHTML = "";
  (data.categories || []).forEach(cat => {
    const pct = Math.round((cat.score / 20) * 100);
    catEl.insertAdjacentHTML("beforeend", `
      <div>
        <div class="flex justify-between text-sm mb-1">
          <span class="font-medium text-gray-700">${esc(cat.name)}</span>
          <span class="font-bold" style="color:${cfg.barColor}">${cat.score}<span class="text-gray-400 font-normal">/20</span></span>
        </div>
        <div class="score-bar-track">
          <div class="score-bar-fill" style="background:${cfg.barColor}; width:${pct}%"></div>
        </div>
        <p class="text-xs text-gray-500 mt-1 leading-relaxed">${esc(cat.feedback)}</p>
      </div>
    `);
  });

  // Good points
  const goodEl = document.getElementById("goodPoints");
  goodEl.innerHTML = "";
  (data.good_points || []).forEach(pt => {
    goodEl.insertAdjacentHTML("beforeend", `
      <div class="comment-card comment-good">
        <p class="text-sm text-gray-700 leading-relaxed">${esc(pt)}</p>
      </div>
    `);
  });

  // Issues (Word comment style)
  const issueEl = document.getElementById("issueCards");
  issueEl.innerHTML = "";
  (data.issues || []).forEach(issue => {
    issueEl.insertAdjacentHTML("beforeend", `
      <div class="comment-card comment-issue">
        <span class="inline-block text-xs font-bold px-2 py-0.5 rounded-full mb-2"
              style="background:#fef3c7; color:#b45309;">${esc(issue.category)}</span>
        <p class="text-sm text-gray-800 font-medium leading-relaxed">${esc(issue.problem)}</p>
        <div class="mt-2 pt-2 border-t border-amber-100 flex gap-2">
          <span class="text-amber-400 shrink-0 text-sm">→</span>
          <p class="text-sm text-gray-600 leading-relaxed">${esc(issue.suggestion)}</p>
        </div>
      </div>
    `);
  });

  // Advice
  const adviceEl = document.getElementById("adviceCards");
  adviceEl.innerHTML = "";
  (data.advice || []).forEach((adv, i) => {
    adviceEl.insertAdjacentHTML("beforeend", `
      <div class="comment-card comment-advice flex gap-3">
        <span class="font-black text-blue-400 shrink-0">${i + 1}.</span>
        <p class="text-sm text-gray-700 leading-relaxed">${esc(adv)}</p>
      </div>
    `);
  });

  results.classList.remove("hidden");
  results.scrollIntoView({ behavior: "smooth", block: "start" });
}

function esc(str) {
  return String(str || "")
    .replace(/&/g,"&amp;").replace(/</g,"&lt;")
    .replace(/>/g,"&gt;").replace(/"/g,"&quot;");
}

function showError(msg) {
  errorMsg.textContent = msg;
  error.classList.remove("hidden");
  error.scrollIntoView({ behavior: "smooth", block: "start" });
}

function hideError() { error.classList.add("hidden"); }

function resetForm() {
  clearFile();
  results.classList.add("hidden");
  hideError();
  window.scrollTo({ top: 0, behavior: "smooth" });
}
