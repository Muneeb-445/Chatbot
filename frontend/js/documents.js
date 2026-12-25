import { apiFetch } from "./api.js";
import { el, showToast } from "./dom.js";
import { onViewOpen, switchView } from "./navigation.js";

let docPollTimer = null;

export async function uploadPdfFile(file) {
  const form = new FormData();
  form.append("file", file);
  showToast(`Uploading ${file.name}...`, "info");
  const res = await apiFetch("/api/documents", { method: "POST", body: form });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    showToast(data.detail || "Upload failed.", "error");
    return;
  }
  showToast(`${file.name} uploaded and processing.`, "success");
  loadDocuments();
}

async function loadDocuments() {
  const res = await apiFetch("/api/documents");
  if (!res.ok) return;
  const docs = await res.json();
  const list = el("doc-list");
  const empty = el("doc-empty");
  list.innerHTML = "";

  if (docs.length === 0) {
    empty.classList.remove("hidden");
    return;
  }
  empty.classList.add("hidden");

  let anyProcessing = false;
  docs.forEach((d) => {
    if (d.status === "uploading" || d.status === "processing") anyProcessing = true;

    const row = document.createElement("div");
    row.className = "doc-row";

    const info = document.createElement("div");
    info.className = "doc-info";
    const name = document.createElement("div");
    name.className = "doc-name";
    name.textContent = d.filename;
    const meta = document.createElement("div");
    meta.className = "doc-meta";
    const sizeKb = Math.max(1, Math.round(d.file_size / 1024));
    meta.textContent = d.error_message
      ? d.error_message
      : `${sizeKb} KB${d.page_count ? ` · ${d.page_count} pages` : ""}`;
    info.appendChild(name);
    info.appendChild(meta);

    const right = document.createElement("div");
    right.style.display = "flex";
    right.style.alignItems = "center";
    right.style.gap = "8px";

    const badge = document.createElement("span");
    badge.className = `status-badge status-${d.status}`;
    badge.textContent = d.status;
    right.appendChild(badge);

    if (d.status === "ready") {
      const askBtn = document.createElement("button");
      askBtn.className = "btn btn-sm";
      askBtn.type = "button";
      askBtn.textContent = "Ask about this";
      askBtn.addEventListener("click", () => {
        switchView("chat");
        el("chat-input").value = `Summarize ${d.filename} and highlight key points.`;
        el("chat-input").focus();
      });
      right.appendChild(askBtn);
    }

    const delBtn = document.createElement("button");
    delBtn.className = "btn btn-sm";
    delBtn.type = "button";
    delBtn.textContent = "Delete";
    delBtn.addEventListener("click", async () => {
      const dRes = await apiFetch(`/api/documents/${d.id}`, { method: "DELETE" });
      if (dRes.ok) {
        showToast("Document deleted.", "success");
        loadDocuments();
      }
    });
    right.appendChild(delBtn);

    row.appendChild(info);
    row.appendChild(right);
    list.appendChild(row);
  });

  if (docPollTimer) clearTimeout(docPollTimer);
  if (anyProcessing) {
    docPollTimer = setTimeout(loadDocuments, 1500);
  }
}

export function initDocuments() {
  el("doc-dropzone").addEventListener("click", () => el("doc-file-input").click());
  el("doc-file-input").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (file) await uploadPdfFile(file);
    e.target.value = "";
  });
  el("doc-dropzone").addEventListener("dragover", (e) => {
    e.preventDefault();
    el("doc-dropzone").classList.add("dragover");
  });
  el("doc-dropzone").addEventListener("dragleave", () => {
    el("doc-dropzone").classList.remove("dragover");
  });
  el("doc-dropzone").addEventListener("drop", async (e) => {
    e.preventDefault();
    el("doc-dropzone").classList.remove("dragover");
    const file = e.dataTransfer?.files?.[0];
    if (file) await uploadPdfFile(file);
  });

  onViewOpen("documents", loadDocuments);
}
