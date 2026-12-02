const MONTHS = ["All", "Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

const studioStatus = document.getElementById("studioStatus");
const monthPills = document.getElementById("monthPills");
const eventSearch = document.getElementById("eventSearch");
const eventSelect = document.getElementById("eventSelect");
const festivalNameInput = document.getElementById("festivalName");
const eventIdInput = document.getElementById("eventId");

const photoInput = document.getElementById("photoInput");
const dropzone = document.getElementById("dropzone");
const uploadPreview = document.getElementById("uploadPreview");
const uploadPlaceholder = document.getElementById("uploadPlaceholder");

const logoInput = document.getElementById("logoInput");
const logoPreview = document.getElementById("logoPreview");
const logoPlaceholder = document.getElementById("logoPlaceholder");

const previewCutoutBtn = document.getElementById("previewCutoutBtn");
const removeBgToggle = document.getElementById("removeBgToggle");
const posterForm = document.getElementById("posterForm");
const generateBtn = document.getElementById("generateBtn");

const variantStrip = document.getElementById("variantStrip");
const emptyState = document.getElementById("emptyState");
const loader = document.getElementById("loader");
const loaderText = document.getElementById("loaderText");
const posterCanvas = document.getElementById("posterCanvas");
const ctx = posterCanvas.getContext("2d");
const cutoutResultImg = document.getElementById("cutoutResultImg");

const canvasEditorBar = document.getElementById("canvasEditorBar");
const regenerateVariationBtn = document.getElementById("regenerateVariationBtn");
const layerPills = document.getElementById("layerPills");
const layerInspector = document.getElementById("layerInspector");
const textEditorWrap = document.getElementById("textEditorWrap");
const layerTextInput = document.getElementById("layerTextInput");
const layerSizeSlider = document.getElementById("layerSizeSlider");
const layerSizeVal = document.getElementById("layerSizeVal");
const colorPickerWrap = document.getElementById("colorPickerWrap");
const layerColorPicker = document.getElementById("layerColorPicker");
const cardOpacitySlider = document.getElementById("cardOpacitySlider");
const cardOpacityVal = document.getElementById("cardOpacityVal");
const resetLayerBtn = document.getElementById("resetLayerBtn");

const metaBar = document.getElementById("metaBar");
const metaInfo = document.getElementById("metaInfo");
const downloadCanvasPngBtn = document.getElementById("downloadCanvasPngBtn");
const downloadCanvasJpgBtn = document.getElementById("downloadCanvasJpgBtn");
const downloadPdfLink = document.getElementById("downloadPdfLink");
const shareBtn = document.getElementById("shareBtn");

let selectedPhoto = null;
let selectedLogo = null;
let selectedMonth = 1;
let allEventsCache = [];

let studioState = {
  cutout_id: null,
  cutout_url: null,
  logo_id: null,
  logo_url: null,
  variants: [],
  activeIdx: 0,
};

// Canva-Style Interactive Canvas Editor State
let canvasState = {
  width: 1080,
  height: 1080,
  bgImg: null,
  portraitImg: null,
  logoImg: null,
  cardBox: null,
  cardOpacity: 0.80,
  palette: {},
  layers: [],        // unified draggable/resizable layers: portrait, logo, text items
  initialLayers: [], // snapshot for Reset Layout
  selectedId: null,
  dragging: false,
  resizing: false,
  dragOffsetX: 0,
  dragOffsetY: 0,
  resizeStartW: 0,
  resizeStartH: 0,
  resizeStartFont: 32,
  resizeStartMouseX: 0,
};

/**
 * Safely reads response text before JSON parsing so empty or non-JSON
 * error responses always surface a clear status and message.
 */
async function fetchJsonSafe(url, options) {
  const response = await fetch(url, options);
  const rawText = await response.text();

  if (!rawText || !rawText.trim()) {
    throw new Error(`HTTP ${response.status}: Server returned an empty response.`);
  }

  let data;
  try {
    data = JSON.parse(rawText);
  } catch {
    const snippet = rawText.trim().slice(0, 220);
    throw new Error(`HTTP ${response.status}: ${snippet}`);
  }

  if (!response.ok) {
    const detail = (data && (data.detail || data.message)) || rawText.trim().slice(0, 220);
    throw new Error(`HTTP ${response.status}: ${detail}`);
  }

  return data;
}

function loadImageAsync(url) {
  return new Promise((resolve) => {
    if (!url) return resolve(null);
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = `${url}${url.includes("?") ? "&" : "?"}t=${Date.now()}`;
  });
}

function bindChoiceCards(containerId, hiddenInputId) {
  const container = document.getElementById(containerId);
  const input = document.getElementById(hiddenInputId);
  container.querySelectorAll(".choice-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      container.querySelectorAll(".choice-card").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      input.value = btn.dataset.value;
    });
  });
}

async function init() {
  bindChoiceCards("profileChoices", "profileType");
  bindChoiceCards("planChoices", "planTier");

  MONTHS.forEach((label, idx) => {
    const b = document.createElement("button");
    b.type = "button";
    b.className = `month-pill${idx === selectedMonth ? " active" : ""}`;
    b.textContent = label;
    b.addEventListener("click", () => {
      selectedMonth = idx;
      monthPills.querySelectorAll(".month-pill").forEach((el) => el.classList.remove("active"));
      b.classList.add("active");
      loadEvents();
    });
    monthPills.appendChild(b);
  });

  try {
    const h = await fetchJsonSafe("/api/health");
    studioStatus.textContent = `Studio Online · ${h.total_events} Events Ready`;
  } catch {
    studioStatus.textContent = "Studio Offline";
  }

  await loadEvents();
}

async function loadEvents() {
  const params = new URLSearchParams();
  if (selectedMonth >= 1 && selectedMonth <= 12) params.set("month", String(selectedMonth));
  if (eventSearch.value.trim()) params.set("search", eventSearch.value.trim());

  try {
    const data = await fetchJsonSafe(`/api/event-library?${params.toString()}`);
    allEventsCache = data.events || [];
    eventSelect.innerHTML = "";
    allEventsCache.forEach((ev) => {
      const opt = document.createElement("option");
      opt.value = ev.id;
      opt.textContent = `[${ev.month.slice(0, 3)}] ${ev.short_name} (${ev.date_period})`;
      eventSelect.appendChild(opt);
    });
    if (allEventsCache.length > 0) {
      applySelectedEvent(allEventsCache[0]);
    }
  } catch (err) {
    console.error("Failed loading event library:", err);
  }
}

function applySelectedEvent(ev) {
  if (!ev) return;
  eventIdInput.value = ev.id;
  festivalNameInput.value = ev.short_name;
}

eventSelect.addEventListener("change", () => {
  const found = allEventsCache.find((e) => e.id === eventSelect.value);
  applySelectedEvent(found);
});
eventSearch.addEventListener("input", () => loadEvents());

function handlePhoto(file) {
  if (!file) return;
  selectedPhoto = file;
  const reader = new FileReader();
  reader.onload = (e) => {
    uploadPreview.src = e.target.result;
    uploadPreview.classList.remove("hidden");
    uploadPlaceholder.classList.add("hidden");
  };
  reader.readAsDataURL(file);
  previewCutoutBtn.disabled = false;
}

photoInput.addEventListener("change", (e) => handlePhoto(e.target.files[0]));
dropzone.addEventListener("dragover", (e) => { e.preventDefault(); dropzone.classList.add("dragover"); });
dropzone.addEventListener("dragleave", () => dropzone.classList.remove("dragover"));
dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  dropzone.classList.remove("dragover");
  if (e.dataTransfer.files.length) handlePhoto(e.dataTransfer.files[0]);
});

logoInput.addEventListener("change", (e) => {
  const f = e.target.files[0];
  if (!f) return;
  selectedLogo = f;
  const reader = new FileReader();
  reader.onload = (ev) => {
    logoPreview.src = ev.target.result;
    logoPreview.classList.remove("hidden");
    logoPlaceholder.classList.add("hidden");
  };
  reader.readAsDataURL(f);
});

function setTab(tabName) {
  document.querySelectorAll(".tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === tabName));
  if (tabName === "editor" && canvasState.bgImg) {
    posterCanvas.classList.remove("hidden");
    cutoutResultImg.classList.add("hidden");
  } else if (tabName === "cutout" && cutoutResultImg.src) {
    cutoutResultImg.classList.remove("hidden");
    posterCanvas.classList.add("hidden");
  }
}

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));

function showLoading(msg) {
  emptyState.classList.add("hidden");
  posterCanvas.classList.add("hidden");
  cutoutResultImg.classList.add("hidden");
  loaderText.textContent = msg;
  loader.classList.remove("hidden");
}

// =========================================================================
// CANVA-STYLE HTML5 CANVAS RENDERING & INTERACTION
// =========================================================================
function hexToRgba(hex, alpha01) {
  const h = (hex || "#1b0b14").replace("#", "");
  if (h.length !== 6) return `rgba(27, 11, 20, ${alpha01})`;
  const r = parseInt(h.slice(0, 2), 16);
  const g = parseInt(h.slice(2, 4), 16);
  const b = parseInt(h.slice(4, 6), 16);
  return `rgba(${r}, ${g}, ${b}, ${alpha01})`;
}

function drawRoundedRect(c, x, y, w, h, r) {
  const rad = Math.min(r, w / 2, h / 2);
  c.beginPath();
  c.moveTo(x + rad, y);
  c.lineTo(x + w - rad, y);
  c.quadraticCurveTo(x + w, y, x + w, y + rad);
  c.lineTo(x + w, y + h - rad);
  c.quadraticCurveTo(x + w, y + h, x + w - rad, y + h);
  c.lineTo(x + rad, y + h);
  c.quadraticCurveTo(x, y + h, x, y + h - rad);
  c.lineTo(x, y + rad);
  c.quadraticCurveTo(x, y, x + rad, y);
  c.closePath();
}

function wrapCanvasLines(c, text, maxW) {
  const lines = [];
  for (const para of String(text || "").split("\n")) {
    const words = para.split(/\s+/).filter(Boolean);
    if (!words.length) continue;
    let cur = "";
    for (const w of words) {
      const test = cur ? `${cur} ${w}` : w;
      if (c.measureText(test).width <= maxW) {
        cur = test;
      } else {
        if (cur) lines.push(cur);
        cur = w;
      }
    }
    if (cur) lines.push(cur);
  }
  return lines;
}

function measureLayerBounds(layer) {
  if (layer.type === "image") {
    return { x: layer.x, y: layer.y, w: layer.w, h: layer.h };
  }
  const family = layer.serif ? 'Georgia, "Times New Roman", serif' : '"Segoe UI", Arial, sans-serif';
  ctx.font = `${layer.bold ? "700 " : "400 "}${layer.fontSize}px ${family}`;
  const lines = wrapCanvasLines(ctx, layer.text, layer.maxWidth || 500);
  const lineH = Math.round(layer.fontSize * 1.3);
  const maxLineW = lines.reduce((acc, l) => Math.max(acc, ctx.measureText(l).width), 80);
  return {
    x: layer.x,
    y: layer.y,
    w: Math.min(layer.maxWidth || 500, Math.ceil(maxLineW) + 12),
    h: Math.max(lineH, lines.length * lineH),
    lines,
    lineH,
  };
}

function drawCoverImage(c, img, targetW, targetH) {
  const sw = img.naturalWidth || img.width;
  const sh = img.naturalHeight || img.height;
  const targetRatio = targetW / targetH;
  const srcRatio = sw / sh;
  let sx = 0, sy = 0, sWidth = sw, sHeight = sh;
  if (srcRatio > targetRatio) {
    sWidth = sh * targetRatio;
    sx = (sw - sWidth) / 2;
  } else {
    sHeight = sw / targetRatio;
    sy = (sh - sHeight) / 2;
  }
  c.drawImage(img, sx, sy, sWidth, sHeight, 0, 0, targetW, targetH);
}

function renderCanvas(includeSelection = true) {
  const { width, height, bgImg, cardBox, palette, cardOpacity, layers, selectedId } = canvasState;
  posterCanvas.width = width;
  posterCanvas.height = height;

  ctx.clearRect(0, 0, width, height);

  // 1. Draw AI-generated scenic backdrop at exact aspect ratio
  if (bgImg) {
    drawCoverImage(ctx, bgImg, width, height);
  } else {
    ctx.fillStyle = "#160d2e";
    ctx.fillRect(0, 0, width, height);
  }

  // 2. Draw frosted/ornate card panel if opacity > 0
  if (cardBox && cardOpacity > 0.01) {
    ctx.save();
    drawRoundedRect(ctx, cardBox.x, cardBox.y, cardBox.w, cardBox.h, Math.max(20, Math.min(width, height) * 0.025));
    ctx.fillStyle = hexToRgba(palette.card_bg_hex || "#1B0B14", cardOpacity);
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = palette.border_hex || "#FFD166";
    ctx.stroke();
    ctx.restore();
  }

  // 3. Draw image layers first (portrait & logo), then text layers on top
  const ordered = [
    ...layers.filter((l) => l.type === "image"),
    ...layers.filter((l) => l.type === "text"),
  ];

  for (const layer of ordered) {
    if (layer.type === "image" && layer.img) {
      ctx.save();
      if (layer.id === "portrait") {
        ctx.shadowColor = "rgba(0, 0, 0, 0.42)";
        ctx.shadowBlur = 22;
        ctx.shadowOffsetX = 4;
        ctx.shadowOffsetY = 6;
        ctx.drawImage(layer.img, layer.x, layer.y, layer.w, layer.h);
      } else if (layer.id === "logo") {
        drawRoundedRect(ctx, layer.x, layer.y, layer.w, layer.h, 16);
        ctx.fillStyle = "rgba(255, 252, 245, 0.92)";
        ctx.fill();
        ctx.lineWidth = 3;
        ctx.strokeStyle = palette.border_hex || "#FFD166";
        ctx.stroke();
        const pad = 10;
        ctx.drawImage(layer.img, layer.x + pad, layer.y + pad, Math.max(8, layer.w - pad * 2), Math.max(8, layer.h - pad * 2));
      }
      ctx.restore();
    } else if (layer.type === "text" && layer.text && layer.text.trim()) {
      const m = measureLayerBounds(layer);
      const family = layer.serif ? 'Georgia, "Times New Roman", serif' : '"Segoe UI", Arial, sans-serif';
      ctx.save();
      ctx.font = `${layer.bold ? "700 " : "400 "}${layer.fontSize}px ${family}`;
      ctx.fillStyle = layer.color || "#FFFFFF";
      ctx.textBaseline = "top";
      ctx.shadowColor = "rgba(0, 0, 0, 0.25)";
      ctx.shadowBlur = 4;
      let cy = layer.y;
      for (const line of m.lines) {
        ctx.fillText(line, layer.x, cy);
        cy += m.lineH;
      }
      ctx.restore();
    }
  }

  // 4. Draw Canva-style selection box & bottom-right resize handle
  if (includeSelection && selectedId) {
    const sel = layers.find((l) => l.id === selectedId);
    if (sel) {
      const b = measureLayerBounds(sel);
      ctx.save();
      ctx.strokeStyle = "#FFD466";
      ctx.lineWidth = Math.max(2, Math.round(width / 420));
      ctx.setLineDash([10, 6]);
      ctx.strokeRect(b.x - 6, b.y - 6, b.w + 12, b.h + 12);
      ctx.setLineDash([]);

      // Corner resize handle
      const hs = Math.max(14, Math.round(width / 70));
      ctx.fillStyle = "#FFD466";
      ctx.strokeStyle = "#140b26";
      ctx.lineWidth = 2;
      ctx.fillRect(b.x + b.w + 6 - hs / 2, b.y + b.h + 6 - hs / 2, hs, hs);
      ctx.strokeRect(b.x + b.w + 6 - hs / 2, b.y + b.h + 6 - hs / 2, hs, hs);
      ctx.restore();
    }
  }
}

function getCanvasCoords(evt) {
  const rect = posterCanvas.getBoundingClientRect();
  const scaleX = posterCanvas.width / rect.width;
  const scaleY = posterCanvas.height / rect.height;
  const clientX = evt.touches ? evt.touches[0].clientX : evt.clientX;
  const clientY = evt.touches ? evt.touches[0].clientY : evt.clientY;
  return {
    x: (clientX - rect.left) * scaleX,
    y: (clientY - rect.top) * scaleY,
  };
}

function hitTestHandle(pt, layer) {
  const b = measureLayerBounds(layer);
  const hx = b.x + b.w + 6;
  const hy = b.y + b.h + 6;
  const tol = Math.max(22, posterCanvas.width / 36);
  return Math.abs(pt.x - hx) <= tol && Math.abs(pt.y - hy) <= tol;
}

function selectLayer(id) {
  canvasState.selectedId = id;
  layerPills.querySelectorAll(".layer-pill").forEach((el) => {
    el.classList.toggle("active", el.dataset.layerId === id);
  });

  const layer = canvasState.layers.find((l) => l.id === id);
  if (!layer) {
    layerInspector.classList.add("hidden");
    renderCanvas(true);
    return;
  }

  layerInspector.classList.remove("hidden");
  if (layer.type === "text") {
    textEditorWrap.classList.remove("hidden");
    colorPickerWrap.classList.remove("hidden");
    layerTextInput.value = layer.text;
    layerSizeSlider.min = 14;
    layerSizeSlider.max = 120;
    layerSizeSlider.value = Math.round(layer.fontSize);
    layerSizeVal.textContent = `${Math.round(layer.fontSize)}px`;
    layerColorPicker.value = layer.color || "#ffffff";
  } else {
    textEditorWrap.classList.add("hidden");
    colorPickerWrap.classList.add("hidden");
    layerSizeSlider.min = 80;
    layerSizeSlider.max = Math.round(canvasState.width * 0.95);
    layerSizeSlider.value = Math.round(layer.w);
    layerSizeVal.textContent = `${Math.round(layer.w)}px`;
  }
  renderCanvas(true);
}

function rebuildLayerPills() {
  layerPills.innerHTML = "";
  canvasState.layers.forEach((l) => {
    const btn = document.createElement("button");
    btn.type = "button";
    btn.className = `layer-pill${l.id === canvasState.selectedId ? " active" : ""}`;
    btn.dataset.layerId = l.id;
    btn.textContent = l.type === "image" ? `🖼️ ${l.label}` : `T ${l.label}`;
    btn.addEventListener("click", () => selectLayer(l.id));
    layerPills.appendChild(btn);
  });
}

function onPointerDown(evt) {
  if (!canvasState.layers.length) return;
  const pt = getCanvasCoords(evt);

  // Check resize handle of currently selected layer first
  if (canvasState.selectedId) {
    const cur = canvasState.layers.find((l) => l.id === canvasState.selectedId);
    if (cur && hitTestHandle(pt, cur)) {
      canvasState.resizing = true;
      canvasState.resizeStartMouseX = pt.x;
      canvasState.resizeStartW = cur.w || 300;
      canvasState.resizeStartH = cur.h || 300;
      canvasState.resizeStartFont = cur.fontSize || 32;
      evt.preventDefault();
      return;
    }
  }

  // Hit-test topmost layer first (text layers on top of image layers)
  const hitOrder = [
    ...canvasState.layers.filter((l) => l.type === "text").reverse(),
    ...canvasState.layers.filter((l) => l.type === "image").reverse(),
  ];

  for (const layer of hitOrder) {
    const b = measureLayerBounds(layer);
    if (pt.x >= b.x - 8 && pt.x <= b.x + b.w + 8 && pt.y >= b.y - 8 && pt.y <= b.y + b.h + 8) {
      selectLayer(layer.id);
      canvasState.dragging = true;
      canvasState.dragOffsetX = pt.x - layer.x;
      canvasState.dragOffsetY = pt.y - layer.y;
      evt.preventDefault();
      return;
    }
  }

  // Clicked empty background -> deselect
  selectLayer(null);
}

function onPointerMove(evt) {
  if (!canvasState.dragging && !canvasState.resizing) return;
  const layer = canvasState.layers.find((l) => l.id === canvasState.selectedId);
  if (!layer) return;

  const pt = getCanvasCoords(evt);
  if (canvasState.dragging) {
    layer.x = Math.round(pt.x - canvasState.dragOffsetX);
    layer.y = Math.round(pt.y - canvasState.dragOffsetY);
    renderCanvas(true);
  } else if (canvasState.resizing) {
    const dx = pt.x - canvasState.resizeStartMouseX;
    if (layer.type === "image") {
      const ratio = canvasState.resizeStartH / Math.max(1, canvasState.resizeStartW);
      const newW = Math.max(60, Math.min(canvasState.width, Math.round(canvasState.resizeStartW + dx)));
      layer.w = newW;
      layer.h = Math.round(newW * ratio);
      layerSizeSlider.value = newW;
      layerSizeVal.textContent = `${newW}px`;
    } else {
      const newSize = Math.max(14, Math.min(120, Math.round(canvasState.resizeStartFont + dx * 0.14)));
      layer.fontSize = newSize;
      layerSizeSlider.value = newSize;
      layerSizeVal.textContent = `${newSize}px`;
    }
    renderCanvas(true);
  }
  evt.preventDefault();
}

function onPointerUp() {
  canvasState.dragging = false;
  canvasState.resizing = false;
}

posterCanvas.addEventListener("mousedown", onPointerDown);
window.addEventListener("mousemove", onPointerMove);
window.addEventListener("mouseup", onPointerUp);
posterCanvas.addEventListener("touchstart", onPointerDown, { passive: false });
window.addEventListener("touchmove", onPointerMove, { passive: false });
window.addEventListener("touchend", onPointerUp);

layerTextInput.addEventListener("input", () => {
  const layer = canvasState.layers.find((l) => l.id === canvasState.selectedId);
  if (layer && layer.type === "text") {
    layer.text = layerTextInput.value;
    renderCanvas(true);
  }
});

layerSizeSlider.addEventListener("input", () => {
  const layer = canvasState.layers.find((l) => l.id === canvasState.selectedId);
  if (!layer) return;
  const val = Number(layerSizeSlider.value);
  if (layer.type === "text") {
    layer.fontSize = val;
    layerSizeVal.textContent = `${val}px`;
  } else {
    const ratio = layer.h / Math.max(1, layer.w);
    layer.w = val;
    layer.h = Math.round(val * ratio);
    layerSizeVal.textContent = `${val}px`;
  }
  renderCanvas(true);
});

layerColorPicker.addEventListener("input", () => {
  const layer = canvasState.layers.find((l) => l.id === canvasState.selectedId);
  if (layer && layer.type === "text") {
    layer.color = layerColorPicker.value;
    renderCanvas(true);
  }
});

cardOpacitySlider.addEventListener("input", () => {
  const pct = Number(cardOpacitySlider.value);
  canvasState.cardOpacity = pct / 100;
  cardOpacityVal.textContent = `${pct}%`;
  renderCanvas(true);
});

resetLayerBtn.addEventListener("click", () => {
  canvasState.layers = canvasState.initialLayers.map((l) => ({ ...l }));
  const alpha = Number(canvasState.palette.card_alpha || 205);
  canvasState.cardOpacity = Math.round((alpha / 255) * 100) / 100;
  cardOpacitySlider.value = Math.round(canvasState.cardOpacity * 100);
  cardOpacityVal.textContent = `${cardOpacitySlider.value}%`;
  selectLayer(canvasState.layers[0]?.id || null);
});

// =========================================================================
// LOAD ACTIVE GENERATED VARIANT INTO INTERACTIVE CANVAS
// =========================================================================
async function loadVariantIntoEditor(idx) {
  studioState.activeIdx = idx;
  const v = studioState.variants[idx];
  if (!v) return;

  variantStrip.querySelectorAll(".variant-thumb").forEach((el, i) => {
    el.classList.toggle("active", i === idx);
  });

  const meta = v.editor_layers || {};
  const [bgImg, portraitImg, logoImg] = await Promise.all([
    loadImageAsync(v.bg_url),
    loadImageAsync(studioState.cutout_url),
    loadImageAsync(studioState.logo_url),
  ]);

  canvasState.width = meta.width || v.width || 1080;
  canvasState.height = meta.height || v.height || 1080;
  canvasState.bgImg = bgImg;
  canvasState.portraitImg = portraitImg;
  canvasState.logoImg = logoImg;
  canvasState.cardBox = meta.card_box || null;
  canvasState.palette = meta.palette || {};
  const alphaVal = Number(canvasState.palette.card_alpha || 205);
  canvasState.cardOpacity = Math.round((alphaVal / 255) * 100) / 100;
  cardOpacitySlider.value = Math.round(canvasState.cardOpacity * 100);
  cardOpacityVal.textContent = `${cardOpacitySlider.value}%`;

  const layers = [];
  if (portraitImg && meta.portrait_layer) {
    layers.push({
      id: "portrait",
      type: "image",
      label: "Portrait Cutout",
      img: portraitImg,
      x: meta.portrait_layer.x,
      y: meta.portrait_layer.y,
      w: meta.portrait_layer.w,
      h: meta.portrait_layer.h,
    });
  }
  if (logoImg && meta.logo_layer) {
    layers.push({
      id: "logo",
      type: "image",
      label: "Organization Logo",
      img: logoImg,
      x: meta.logo_layer.x,
      y: meta.logo_layer.y,
      w: meta.logo_layer.w,
      h: meta.logo_layer.h,
    });
  }
  for (const tl of meta.text_layers || []) {
    layers.push({
      id: tl.id,
      type: "text",
      label: tl.label,
      text: tl.text,
      x: tl.x,
      y: tl.y,
      maxWidth: tl.maxWidth,
      fontSize: tl.fontSize,
      color: tl.color,
      bold: Boolean(tl.bold),
      serif: Boolean(tl.serif),
    });
  }

  canvasState.layers = layers;
  canvasState.initialLayers = layers.map((l) => ({ ...l }));

  loader.classList.add("hidden");
  posterCanvas.classList.remove("hidden");
  setTab("editor");
  rebuildLayerPills();
  selectLayer(layers[0]?.id || null);

  canvasEditorBar.classList.remove("hidden");
  metaBar.classList.remove("hidden");
  metaInfo.textContent = `${v.variant_label} · Layout: ${v.archetype} · ${v.width}×${v.height}px (${v.dpi} DPI)`;
  downloadPdfLink.href = v.print_pdf_url;

  document.getElementById("chipGen").classList.add("active");
  document.getElementById("chipEdit").classList.add("active");
  document.getElementById("chipShare").classList.add("active");
}

function rebuildVariantStrip() {
  variantStrip.innerHTML = "";
  if (studioState.variants.length <= 1) {
    variantStrip.classList.add("hidden");
    return;
  }
  variantStrip.classList.remove("hidden");
  studioState.variants.forEach((v, idx) => {
    const card = document.createElement("div");
    card.className = `variant-thumb${idx === studioState.activeIdx ? " active" : ""}`;
    card.innerHTML = `<img src="${v.poster_url}?t=${Date.now()}" alt="${v.variant_label}" /><span>${v.variant_label}</span>`;
    card.addEventListener("click", () => loadVariantIntoEditor(idx));
    variantStrip.appendChild(card);
  });
}

// =========================================================================
// API ACTIONS (CUTOUT, CREATE POSTERS, REGENERATE VARIATION, DOWNLOAD)
// =========================================================================
previewCutoutBtn.addEventListener("click", async () => {
  if (!selectedPhoto) return;
  showLoading("Preparing waist-up portrait cutout...");
  previewCutoutBtn.disabled = true;
  const fd = new FormData();
  fd.append("photo", selectedPhoto);
  try {
    const data = await fetchJsonSafe("/api/cutout", { method: "POST", body: fd });
    cutoutResultImg.src = data.cutout_base64;
    loader.classList.add("hidden");
    setTab("cutout");
    metaBar.classList.remove("hidden");
    metaInfo.textContent = `Portrait Cutout Ready · ${data.width}×${data.height}px`;
  } catch (err) {
    loader.classList.add("hidden");
    emptyState.classList.remove("hidden");
    alert(err.message);
  } finally {
    previewCutoutBtn.disabled = false;
  }
});

async function runPosterGeneration(customSeed = null) {
  const mode = document.getElementById("styleSelect").value;
  showLoading(
    mode === "all"
      ? "Directing 4 unique festival scenes & layouts (Traditional, Modern, Royal, Premium)..."
      : "Directing a unique festival scene, layout & custom greeting..."
  );
  generateBtn.disabled = true;
  regenerateVariationBtn.disabled = true;

  const fd = new FormData(posterForm);
  fd.set("remove_background", removeBgToggle.checked ? "true" : "false");
  fd.set("use_remote_backdrop", "true");
  if (customSeed !== null) {
    fd.set("variation_seed", String(customSeed));
  }
  if (selectedPhoto) fd.append("photo", selectedPhoto);
  if (selectedLogo) fd.append("logo", selectedLogo);

  try {
    const data = await fetchJsonSafe("/api/posters/create", { method: "POST", body: fd });
    studioState.cutout_id = data.cutout_id;
    studioState.cutout_url = data.cutout_url;
    studioState.logo_id = data.logo_id;
    studioState.logo_url = data.logo_url;
    studioState.variants = data.variants || [];
    studioState.activeIdx = 0;

    if (data.cutout_url) {
      cutoutResultImg.src = `${data.cutout_url}?t=${Date.now()}`;
    }

    rebuildVariantStrip();
    await loadVariantIntoEditor(0);
  } catch (err) {
    loader.classList.add("hidden");
    emptyState.classList.remove("hidden");
    alert(err.message);
  } finally {
    generateBtn.disabled = false;
    regenerateVariationBtn.disabled = false;
  }
}

posterForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  await runPosterGeneration(null);
});

regenerateVariationBtn.addEventListener("click", async () => {
  const freshSeed = Math.floor(10000 + Math.random() * 900000);
  await runPosterGeneration(freshSeed);
});

function exportCanvas(mimeType, ext) {
  if (!canvasState.bgImg) return;
  // Render cleanly WITHOUT selection box/handles before exporting
  renderCanvas(false);
  const dataUrl = posterCanvas.toDataURL(mimeType, 0.95);
  renderCanvas(true);

  const slug = (festivalNameInput.value || "festival_poster")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_|_$/g, "");
  const a = document.createElement("a");
  a.href = dataUrl;
  a.download = `${slug}_${canvasState.width}x${canvasState.height}.${ext}`;
  document.body.appendChild(a);
  a.click();
  a.remove();
}

downloadCanvasPngBtn.addEventListener("click", () => exportCanvas("image/png", "png"));
downloadCanvasJpgBtn.addEventListener("click", () => exportCanvas("image/jpeg", "jpg"));

shareBtn.addEventListener("click", async () => {
  const hl = canvasState.layers.find((l) => l.id === "headline")?.text || festivalNameInput.value;
  const sig = canvasState.layers.find((l) => l.id === "significance")?.text || "";
  const gr = canvasState.layers.find((l) => l.id === "greeting")?.text || "";
  const snd = canvasState.layers.find((l) => l.id === "sender")?.text || "";
  const caption = [hl, sig, gr, snd ? `— ${snd}` : ""].filter(Boolean).join("\n\n");
  try {
    await navigator.clipboard.writeText(caption);
    shareBtn.textContent = "✅ Caption Copied!";
    setTimeout(() => (shareBtn.textContent = "📤 Copy Caption"), 2000);
  } catch {
    alert(caption);
  }
});

init();
