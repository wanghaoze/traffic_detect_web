"use strict";

const MAX = window.MAX_CANDIDATES || 8;
const selected = new Set();

const galleryEl = document.getElementById("gallery");
const selInfoEl = document.getElementById("selInfo");
const runBtn = document.getElementById("runBtn");
const reloadBtn = document.getElementById("reloadBtn");
const statusEl = document.getElementById("status");
const resultsEl = document.getElementById("results");

function escapeHtml(value) {
  return String(value)
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#039;");
}

function icon(name) {
  const icons = {
    download:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="M7 10l5 5 5-5"/><path d="M12 15V3"/></svg>',
    zoomIn:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/><path d="M11 8v6"/><path d="M8 11h6"/></svg>',
    zoomOut:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="11" cy="11" r="8"/><path d="M21 21l-4.3-4.3"/><path d="M8 11h6"/></svg>',
    fit:
      '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M8 3H5a2 2 0 0 0-2 2v3"/><path d="M16 3h3a2 2 0 0 1 2 2v3"/><path d="M8 21H5a2 2 0 0 1-2-2v-3"/><path d="M16 21h3a2 2 0 0 0 2-2v-3"/></svg>',
  };
  return icons[name] || "";
}

function setPageMode(hasResults) {
  document.body.classList.toggle("has-results", hasResults);
}

function updateSelInfo() {
  selInfoEl.textContent = `已选 ${selected.size} 张`;
  runBtn.disabled = selected.size === 0;
}

function toggle(card, name) {
  if (selected.has(name)) {
    selected.delete(name);
    card.classList.remove("selected");
  } else {
    if (selected.size >= MAX) {
      alert(`最多只能选择 ${MAX} 张`);
      return;
    }
    selected.add(name);
    card.classList.add("selected");
  }
  updateSelInfo();
}

async function loadCandidates() {
  galleryEl.innerHTML = '<p class="empty">加载中…</p>';
  selected.clear();
  updateSelInfo();
  try {
    const res = await fetch("/api/candidates");
    const data = await res.json();
    const imgs = data.images || [];
    if (imgs.length === 0) {
      galleryEl.innerHTML =
        '<p class="empty">候选目录为空。请把 5-8 张测试图片放进 candidates/ 目录后点「刷新」。</p>';
      return;
    }
    galleryEl.innerHTML = "";
    imgs.forEach((name) => {
      const card = document.createElement("div");
      const safeName = escapeHtml(name);
      card.className = "card";
      card.innerHTML = `
        <div class="check">✓</div>
        <img src="/candidates/${encodeURIComponent(name)}" alt="${safeName}" loading="lazy">
        <div class="name" title="${safeName}">${safeName}</div>`;
      card.addEventListener("click", () => toggle(card, name));
      galleryEl.appendChild(card);
    });
  } catch (e) {
    galleryEl.innerHTML = `<p class="err">加载候选失败：${e}</p>`;
  }
}

function imageFigure(title, src, downloadName, alt) {
  const safeTitle = escapeHtml(title);
  const safeSrc = escapeHtml(src);
  const safeDownloadName = escapeHtml(downloadName);
  const safeAlt = escapeHtml(alt);

  return `
    <figure class="image-panel" data-zoom="1">
      <figcaption>
        <span>${safeTitle}</span>
        <div class="image-tools">
          <a class="icon-btn" href="${safeSrc}" download="${safeDownloadName}" title="下载" aria-label="下载">
            ${icon("download")}
          </a>
          <button class="icon-btn" type="button" data-action="zoom-out" title="缩小" aria-label="缩小">
            ${icon("zoomOut")}
          </button>
          <span class="zoom-readout">100%</span>
          <button class="icon-btn" type="button" data-action="zoom-in" title="放大" aria-label="放大">
            ${icon("zoomIn")}
          </button>
          <button class="icon-btn" type="button" data-action="fit" title="适配" aria-label="适配">
            ${icon("fit")}
          </button>
        </div>
      </figcaption>
      <div class="image-stage">
        <img src="${safeSrc}" alt="${safeAlt}">
      </div>
    </figure>`;
}

function renderResults(results) {
  resultsEl.innerHTML = "";
  if (!results || results.length === 0) {
    resultsEl.innerHTML = '<p class="empty">无结果。</p>';
    setPageMode(false);
    return;
  }
  setPageMode(true);
  results.forEach((r) => {
    const card = document.createElement("div");
    card.className = "result-card";
    const safeInput = escapeHtml(r.input);
    if (r.error) {
      card.innerHTML = `<h3>${safeInput}</h3><p class="err">错误：${escapeHtml(r.error)}</p>`;
      resultsEl.appendChild(card);
      return;
    }
    const dets = r.detections
      .map(
        (d) =>
          `<li><span class="c">${escapeHtml(d.cls)}</span> ${(d.conf * 100).toFixed(1)}%</li>`
      )
      .join("");
    const originalSrc = `/candidates/${encodeURIComponent(r.input)}`;
    const resultSrc = `/outputs/${encodeURIComponent(r.output)}?t=${Date.now()}`;
    card.innerHTML = `
      <div class="result-head">
        <h3>${safeInput}</h3>
        <div class="meta">检出 ${r.count} 个目标 · 推理 ${r.speed_ms} ms</div>
      </div>
      <div class="result-imgs">
        ${imageFigure("原图", originalSrc, r.input, `${r.input} 原图`)}
        ${imageFigure("检测结果", resultSrc, r.output, `${r.input} 检测结果`)}
      </div>
      <ul class="det-list">${dets || '<li class="empty">无检测目标</li>'}</ul>`;
    resultsEl.appendChild(card);
  });
}

function updateZoom(panel, zoom) {
  const nextZoom = Math.min(3, Math.max(0.5, zoom));
  panel.dataset.zoom = String(nextZoom);
  panel.style.setProperty("--zoom", nextZoom);
  panel.classList.toggle("is-zoomed", nextZoom > 1);
  const readout = panel.querySelector(".zoom-readout");
  if (readout) readout.textContent = `${Math.round(nextZoom * 100)}%`;
}

resultsEl.addEventListener("click", (event) => {
  const control = event.target.closest("[data-action]");
  if (!control) return;

  const panel = control.closest(".image-panel");
  if (!panel) return;

  const current = Number(panel.dataset.zoom || 1);
  const action = control.dataset.action;
  if (action === "zoom-in") updateZoom(panel, current + 0.25);
  if (action === "zoom-out") updateZoom(panel, current - 0.25);
  if (action === "fit") updateZoom(panel, 1);
});

async function run() {
  if (selected.size === 0) return;
  runBtn.disabled = true;
  statusEl.textContent = "正在推理（首次会加载模型，请稍候）…";
  resultsEl.innerHTML = "";
  try {
    const res = await fetch("/api/detect", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ images: Array.from(selected) }),
    });
    const data = await res.json();
    if (!res.ok) {
      statusEl.textContent = "";
      resultsEl.innerHTML = `<p class="err">${data.error || "请求失败"}</p>`;
      return;
    }
    statusEl.textContent = "完成。";
    renderResults(data.results);
  } catch (e) {
    statusEl.textContent = "";
    resultsEl.innerHTML = `<p class="err">请求出错：${e}</p>`;
  } finally {
    runBtn.disabled = false;
  }
}

runBtn.addEventListener("click", run);
reloadBtn.addEventListener("click", loadCandidates);
updateSelInfo();
loadCandidates();
