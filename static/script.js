let selectedFile = null;

const dropZone = document.getElementById("dropZone");
const fileInput = document.getElementById("fileInput");
const fileInfo = document.getElementById("fileInfo");
const fileNameEl = document.getElementById("fileName");
const submitBtn = document.getElementById("submitBtn");
const loading = document.getElementById("loading");
const error = document.getElementById("error");
const errorMessage = document.getElementById("errorMessage");
const results = document.getElementById("results");
const reviewContent = document.getElementById("reviewContent");
const resultFileName = document.getElementById("resultFileName");

dropZone.addEventListener("dragover", (e) => {
  e.preventDefault();
  dropZone.classList.add("drag-over");
});

dropZone.addEventListener("dragleave", () => {
  dropZone.classList.remove("drag-over");
});

dropZone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropZone.classList.remove("drag-over");
  const file = e.dataTransfer.files[0];
  if (file && file.name.toLowerCase().endsWith(".pdf")) {
    setFile(file);
  } else {
    showError("PDFファイルのみ対応しています");
  }
});

fileInput.addEventListener("change", (e) => {
  if (e.target.files[0]) setFile(e.target.files[0]);
});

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

  const formData = new FormData();
  formData.append("file", selectedFile);

  try {
    const res = await fetch("/api/review", { method: "POST", body: formData });
    const data = await res.json();

    if (!res.ok) throw new Error(data.detail || "添削中にエラーが発生しました");

    reviewContent.innerHTML = marked.parse(data.review);
    resultFileName.textContent = data.filename;
    results.classList.remove("hidden");
    results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showError(err.message);
  } finally {
    loading.classList.add("hidden");
    submitBtn.disabled = false;
  }
}

function showError(msg) {
  errorMessage.textContent = msg;
  error.classList.remove("hidden");
  error.scrollIntoView({ behavior: "smooth", block: "start" });
}

function hideError() {
  error.classList.add("hidden");
}

function resetForm() {
  clearFile();
  results.classList.add("hidden");
  hideError();
  window.scrollTo({ top: 0, behavior: "smooth" });
}
