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
const photoBgStatus = document.getElementById("photoBgStatus");
const clearPhotoBtn = document.getElementById("clearPhotoBtn");

const logoInput = document.getElementById("logoInput");
const logoDropzone = document.getElementById("logoDropzone");
const logoPreview = document.getElementById("logoPreview");
const logoPlaceholder = document.getElementById("logoPlaceholder");
const logoBgStatus = document.getElementById("logoBgStatus");
const clearLogoBtn = document.getElementById("clearLogoBtn");

const secondaryLogoInput = document.getElementById("secondaryLogoInput");
const secondaryLogoDropzone = document.getElementById("secondaryLogoDropzone");
const secondaryLogoPreview = document.getElementById("secondaryLogoPreview");
const secondaryLogoPlaceholder = document.getElementById("secondaryLogoPlaceholder");
const secondaryLogoBgStatus = document.getElementById("secondaryLogoBgStatus");
const clearSecondaryLogoBtn = document.getElementById("clearSecondaryLogoBtn");
const archetypeHint = document.getElementById("archetypeHint");
const pillOpacityWrap = document.getElementById("pillOpacityWrap");

const ARCHETYPE_HINTS = {
  personal: "Archetype A (Leader / Personal): Top crest & silk ribbons, sunburst cultural art, stacked headline & scalloped bottom banner with waist-up portrait.",
  organization: "Archetype A (Organization / Leader): Top crest & silk ribbons, sunburst cultural art, stacked headline & scalloped bottom banner.",
  professional: "Archetype B (Professional / Specialist): Warm ivory editorial canvas, top-left quote & 3 pillar icons, waist-up portrait with Identity Pill Card, and 4-column service footer.",
  business: "Archetype C (Business / Brand): Warm parchment framed by marigold & mango-leaf toran, hanging brass lamps, calligraphy headline & dual-logo corporate lockup footer.",
};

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
const fontPickerWrap = document.getElementById("fontPickerWrap");
const layerFontSelect = document.getElementById("layerFontSelect");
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
let selectedSecondaryLogo = null;
let selectedMonth = 1;
let allEventsCache = [];

let studioState = {
  cutout_id: null,
  cutout_url: null,
  logo_id: null,
  logo_url: null,
  secondary_logo_id: null,
  secondary_logo_url: null,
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
  secondaryLogoImg: null,
  identityPill: null,
  cardOpacity: 1.0,
  palette: {},
  layers: [],        // unified draggable/resizable layers: portrait, logos, text items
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

function bindChoiceCards(containerId, hiddenInputId, onChange = null) {
  const container = document.getElementById(containerId);
  const input = document.getElementById(hiddenInputId);
  container.querySelectorAll(".choice-card").forEach((btn) => {
    btn.addEventListener("click", () => {
      container.querySelectorAll(".choice-card").forEach((b) => b.classList.remove("active"));
      btn.classList.add("active");
      input.value = btn.dataset.value;
      if (onChange) onChange(btn.dataset.value);
    });
  });
}

async function init() {
  bindChoiceCards("profileChoices", "profileType", (val) => {
    if (archetypeHint && ARCHETYPE_HINTS[val]) {
      archetypeHint.textContent = ARCHETYPE_HINTS[val];
    }
  });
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

// =========================================================================
// UNIFIED BACKGROUND REMOVAL FOR ALL 3 UPLOADS (PORTRAIT + PRIMARY + PARTNER)
// Runs a real neural segmentation model in the browser (0 MB Render RAM)
// with fast server-side /api/remove-bg fallback for flat/vector logos & offline.
// =========================================================================
let _bgRemovalModulePromise = null;

function getClientNeuralBgRemover() {
  if (!_bgRemovalModulePromise) {
    _bgRemovalModulePromise = import("https://cdn.jsdelivr.net/npm/@imgly/background-removal@1.5.5/+esm")
      .then((mod) => mod.removeBackground || (mod.default && mod.default.removeBackground) || mod.default || null)
      .catch((err) => {
        console.warn("Client neural BG model unavailable, using fast server fallback:", err);
        return null;
      });
  }
  return _bgRemovalModulePromise;
}

function fileToImage(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = (e) => {
      URL.revokeObjectURL(url);
      reject(e);
    };
    img.src = url;
  });
}

async function inspectAndResizeUpload(file, maxEdge = 1024) {
  const img = await fileToImage(file);
  const scale = Math.min(1, maxEdge / Math.max(img.width, img.height, 1));
  const w = Math.max(1, Math.round(img.width * scale));
  const h = Math.max(1, Math.round(img.height * scale));
  const c = document.createElement("canvas");
  c.width = w;
  c.height = h;
  const g = c.getContext("2d", { willReadFrequently: true });
  g.drawImage(img, 0, 0, w, h);
  const pixels = g.getImageData(0, 0, w, h).data;
  let transparentCount = 0;
  const step = Math.max(4, Math.floor(pixels.length / 40000) * 4);
  let sampled = 0;
  for (let i = 3; i < pixels.length; i += step) {
    sampled++;
    if (pixels[i] < 240) transparentCount++;
  }
  const hasTransparency = sampled > 0 && transparentCount / sampled > 0.025;
  const blob = await new Promise((res) => c.toBlob(res, "image/png"));
  const resizedFile = new File([blob], `${(file.name || "upload").replace(/\.[^.]+$/, "")}.png`, { type: "image/png" });
  return { resizedFile, hasTransparency, dataUrl: c.toDataURL("image/png") };
}

async function dataUrlToPngFile(dataUrl, baseName) {
  const resp = await fetch(dataUrl);
  const blob = await resp.blob();
  return new File([blob], `${baseName}.png`, { type: "image/png" });
}

async function serverRemoveBg(file, mode) {
  const fd = new FormData();
  fd.append("image", file);
  fd.append("mode", mode);
  const data = await fetchJsonSafe("/api/remove-bg", { method: "POST", body: fd });
  const cleanFile = await dataUrlToPngFile(data.cutout_base64, `${mode}_clean`);
  return { cleanFile, dataUrl: data.cutout_base64 };
}

const uploadSlots = {
  photo: {
    mode: "portrait",
    input: photoInput,
    dropzone: dropzone,
    preview: uploadPreview,
    placeholder: uploadPlaceholder,
    statusEl: photoBgStatus,
    clearBtn: clearPhotoBtn,
    rawFile: null,
    processedFile: null,
    pendingPromise: null,
  },
  logo: {
    mode: "logo",
    input: logoInput,
    dropzone: logoDropzone,
    preview: logoPreview,
    placeholder: logoPlaceholder,
    statusEl: logoBgStatus,
    clearBtn: clearLogoBtn,
    rawFile: null,
    processedFile: null,
    pendingPromise: null,
  },
  secondary_logo: {
    mode: "logo",
    input: secondaryLogoInput,
    dropzone: secondaryLogoDropzone,
    preview: secondaryLogoPreview,
    placeholder: secondaryLogoPlaceholder,
    statusEl: secondaryLogoBgStatus,
    clearBtn: clearSecondaryLogoBtn,
    rawFile: null,
    processedFile: null,
    pendingPromise: null,
  },
};

function syncLegacyUploadVars() {
  selectedPhoto = removeBgToggle.checked
    ? (uploadSlots.photo.processedFile || uploadSlots.photo.rawFile)
    : uploadSlots.photo.rawFile;
  selectedLogo = removeBgToggle.checked
    ? (uploadSlots.logo.processedFile || uploadSlots.logo.rawFile)
    : uploadSlots.logo.rawFile;
  selectedSecondaryLogo = removeBgToggle.checked
    ? (uploadSlots.secondary_logo.processedFile || uploadSlots.secondary_logo.rawFile)
    : uploadSlots.secondary_logo.rawFile;
  previewCutoutBtn.disabled = !uploadSlots.photo.rawFile;
}

function setSlotStatus(slot, text, stateClass = "") {
  if (!slot.statusEl) return;
  if (!text) {
    slot.statusEl.classList.add("hidden");
    slot.statusEl.textContent = "";
    slot.statusEl.className = "bg-status hidden";
    return;
  }
  slot.statusEl.textContent = text;
  slot.statusEl.className = `bg-status ${stateClass}`.trim();
}

function clearUploadSlot(slotKey) {
  const slot = uploadSlots[slotKey];
  if (!slot) return;
  slot.rawFile = null;
  slot.processedFile = null;
  slot.pendingPromise = null;
  if (slot.input) slot.input.value = "";
  if (slot.preview) {
    slot.preview.src = "";
    slot.preview.classList.add("hidden");
  }
  if (slot.placeholder) slot.placeholder.classList.remove("hidden");
  if (slot.clearBtn) slot.clearBtn.classList.add("hidden");
  setSlotStatus(slot, "");
  if (slotKey === "photo") {
    studioState.cutout_id = null;
    studioState.cutout_url = null;
  } else if (slotKey === "logo") {
    studioState.logo_id = null;
    studioState.logo_url = null;
  } else if (slotKey === "secondary_logo") {
    studioState.secondary_logo_id = null;
    studioState.secondary_logo_url = null;
  }
  syncLegacyUploadVars();
}

async function processUploadSlot(slotKey, file) {
  const slot = uploadSlots[slotKey];
  if (!slot || !file) return;

  slot.rawFile = file;
  slot.processedFile = null;
  if (slot.clearBtn) slot.clearBtn.classList.remove("hidden");
  if (slot.placeholder) slot.placeholder.classList.add("hidden");
  if (slot.preview) {
    slot.preview.classList.remove("hidden");
    slot.preview.src = URL.createObjectURL(file);
  }
  syncLegacyUploadVars();

  if (!removeBgToggle.checked) {
    setSlotStatus(slot, "Original Ready", "done");
    return;
  }

  const task = (async () => {
    try {
      setSlotStatus(slot, "⏳ Analyzing image...", "busy");
      const maxEdge = slot.mode === "portrait" ? 1024 : 768;
      const { resizedFile, hasTransparency, dataUrl } = await inspectAndResizeUpload(file, maxEdge);

      if (hasTransparency) {
        slot.processedFile = resizedFile;
        slot.preview.src = dataUrl;
        setSlotStatus(slot, "✅ Transparent PNG", "done");
        syncLegacyUploadVars();
        return;
      }

      if (slot.mode === "logo") {
        // Logos: crisp border-seeded edge removal preserves sharp brand typography;
        // if background is complex/photographic, automatically invoke client-side neural model!
        setSlotStatus(slot, "⏳ Removing Logo BG...", "busy");
        const srv = await serverRemoveBg(resizedFile, "logo");
        const srvCheck = await inspectAndResizeUpload(srv.cleanFile, maxEdge);
        if (srvCheck.hasTransparency) {
          slot.processedFile = srv.cleanFile;
          slot.preview.src = srv.dataUrl;
          setSlotStatus(slot, "✅ Logo BG Removed", "done");
          syncLegacyUploadVars();
          return;
        }
        const removeBg = await getClientNeuralBgRemover();
        if (removeBg) {
          setSlotStatus(slot, "⏳ Neural BG Model...", "busy");
          const outBlob = await removeBg(resizedFile);
          const neuralFile = new File([outBlob], `${slotKey}_cutout.png`, { type: "image/png" });
          slot.processedFile = neuralFile;
          slot.preview.src = URL.createObjectURL(outBlob);
          setSlotStatus(slot, "✅ BG Removed", "done");
        } else {
          slot.processedFile = srv.cleanFile;
          slot.preview.src = srv.dataUrl;
          setSlotStatus(slot, "✅ Logo Ready", "done");
        }
        syncLegacyUploadVars();
        return;
      }

      // Portrait: run client-side neural segmentation model (0 MB server RAM!), fallback to server /api/remove-bg
      setSlotStatus(slot, "⏳ Neural BG Removal...", "busy");
      const removeBg = await getClientNeuralBgRemover();
      if (removeBg) {
        try {
          const outBlob = await removeBg(resizedFile);
          const neuralFile = new File([outBlob], "portrait_cutout.png", { type: "image/png" });
          slot.processedFile = neuralFile;
          slot.preview.src = URL.createObjectURL(outBlob);
          setSlotStatus(slot, "✅ BG Removed", "done");
          syncLegacyUploadVars();
          return;
        } catch (neuralErr) {
          console.warn("Neural portrait BG removal fell back to server:", neuralErr);
        }
      }
      const srv = await serverRemoveBg(resizedFile, "portrait");
      slot.processedFile = srv.cleanFile;
      slot.preview.src = srv.dataUrl;
      setSlotStatus(slot, "✅ Cutout Ready", "done");
      syncLegacyUploadVars();
    } catch (err) {
      console.warn(`Background removal fallback for ${slotKey}:`, err);
      slot.processedFile = file;
      setSlotStatus(slot, "Uploaded (Server BG)", "done");
      syncLegacyUploadVars();
    }
  })();

  slot.pendingPromise = task;
  await task;
}

function bindUploadSlot(slotKey) {
  const slot = uploadSlots[slotKey];
  if (!slot || !slot.input) return;
  slot.input.addEventListener("change", (e) => {
    if (e.target.files && e.target.files[0]) processUploadSlot(slotKey, e.target.files[0]);
  });
  if (slot.dropzone) {
    slot.dropzone.addEventListener("dragover", (e) => { e.preventDefault(); slot.dropzone.classList.add("dragover"); });
    slot.dropzone.addEventListener("dragleave", () => slot.dropzone.classList.remove("dragover"));
    slot.dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      slot.dropzone.classList.remove("dragover");
      if (e.dataTransfer.files && e.dataTransfer.files.length) {
        processUploadSlot(slotKey, e.dataTransfer.files[0]);
      }
    });
  }
  if (slot.clearBtn) {
    slot.clearBtn.addEventListener("click", (e) => {
      e.preventDefault();
      e.stopPropagation();
      clearUploadSlot(slotKey);
    });
  }
}

bindUploadSlot("photo");
bindUploadSlot("logo");
bindUploadSlot("secondary_logo");

removeBgToggle.addEventListener("change", () => {
  for (const key of Object.keys(uploadSlots)) {
    const slot = uploadSlots[key];
    if (!slot.rawFile) continue;
    if (removeBgToggle.checked && !slot.processedFile) {
      processUploadSlot(key, slot.rawFile);
    } else if (!removeBgToggle.checked) {
      slot.preview.src = URL.createObjectURL(slot.rawFile);
      setSlotStatus(slot, "Original Ready", "done");
    } else if (slot.processedFile) {
      slot.preview.src = URL.createObjectURL(slot.processedFile);
      setSlotStatus(slot, "✅ BG Removed", "done");
    }
  }
  syncLegacyUploadVars();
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

function buildCanvasFont(layer) {
  const sz = Math.max(12, Math.round(layer.fontSize || 28));
  const variant = layer.fontVariant || (layer.serif ? "serif_bold" : layer.bold ? "sans_bold" : "sans_reg");
  switch (variant) {
    case "impact_bold":
      return `400 ${sz}px "Anton", "Poppins", Impact, sans-serif`;
    case "cinzel_bold":
      return `700 ${sz}px "Cinzel Decorative", "Playfair Display", Georgia, serif`;
    case "display_bold":
      return `700 ${sz}px "Poppins", "Segoe UI", Arial, sans-serif`;
    case "serif_bold":
      return `700 ${sz}px "Playfair Display", Georgia, "Times New Roman", serif`;
    case "serif_italic":
      return `italic 600 ${sz}px "Playfair Display", Georgia, "Times New Roman", serif`;
    case "script":
      return `400 ${sz}px "Great Vibes", "Playfair Display", Georgia, cursive`;
    case "brush_script":
      return `400 ${sz}px "Pacifico", "Great Vibes", Georgia, cursive`;
    case "sans_bold":
      return `700 ${sz}px "Poppins", "Segoe UI", Arial, sans-serif`;
    default:
      return `400 ${sz}px "Poppins", "Segoe UI", Arial, sans-serif`;
  }
}

function measureLayerBounds(layer) {
  if (layer.type === "image") {
    return { x: layer.x, y: layer.y, w: layer.w, h: layer.h };
  }
  ctx.font = buildCanvasFont(layer);
  const maxW = layer.maxWidth || 500;
  let lines = wrapCanvasLines(ctx, layer.text, maxW);
  if (layer.maxLines && lines.length > layer.maxLines) {
    lines = lines.slice(0, layer.maxLines);
  }
  const lineH = Math.round(layer.fontSize * 1.24);
  const maxLineW = lines.reduce((acc, l) => Math.max(acc, ctx.measureText(l).width), 60);
  const boxW = Math.min(maxW, Math.ceil(maxLineW) + 12);
  let bx = layer.x;
  if (layer.align === "center") {
    bx = Math.round(layer.x + (maxW - boxW) / 2);
  } else if (layer.align === "right") {
    bx = Math.round(layer.x + maxW - boxW);
  }
  return {
    x: bx,
    y: layer.y,
    w: boxW,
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
  const { width, height, bgImg, identityPill, palette, cardOpacity, layers, selectedId } = canvasState;
  posterCanvas.width = width;
  posterCanvas.height = height;

  ctx.clearRect(0, 0, width, height);

  // 1. Draw the clean decorated commercial archetype stage (parchment, toran, sunburst, banners)
  if (bgImg) {
    drawCoverImage(ctx, bgImg, width, height);
  } else {
    ctx.fillStyle = "#FFF8EC";
    ctx.fillRect(0, 0, width, height);
  }

  // 2. Draw portrait cutout layer first so Archetype B's Identity Pill cleanly overlaps lower torso
  const portraitLayers = layers.filter((l) => l.type === "image" && l.id === "portrait");
  const logoLayers = layers.filter((l) => l.type === "image" && l.id !== "portrait");
  const textLayers = layers.filter((l) => l.type === "text");

  for (const layer of portraitLayers) {
    if (!layer.img) continue;
    ctx.save();
    ctx.shadowColor = "rgba(15, 10, 18, 0.34)";
    ctx.shadowBlur = 18;
    ctx.shadowOffsetX = 4;
    ctx.shadowOffsetY = 6;
    ctx.drawImage(layer.img, layer.x, layer.y, layer.w, layer.h);
    ctx.restore();
  }

  // 3. Draw Archetype B Professional Identity Pill Card (overlaps lower torso, behind Name/Degrees)
  if (identityPill && cardOpacity > 0.01) {
    ctx.save();
    ctx.shadowColor = "rgba(10, 20, 18, 0.28)";
    ctx.shadowBlur = 14;
    ctx.shadowOffsetX = 4;
    ctx.shadowOffsetY = 6;
    drawRoundedRect(ctx, identityPill.x, identityPill.y, identityPill.w, identityPill.h, 20);
    ctx.fillStyle = hexToRgba(identityPill.fill || palette.primary || "#0E4D3A", cardOpacity);
    ctx.fill();
    ctx.shadowColor = "transparent";
    ctx.lineWidth = 2;
    ctx.strokeStyle = identityPill.border || palette.accent_gold || "#C69738";
    ctx.stroke();
    ctx.restore();
  }

  // 4. Draw Primary & Secondary Brand Logos
  for (const layer of logoLayers) {
    if (!layer.img) continue;
    ctx.save();
    if (layer.framed) {
      drawRoundedRect(ctx, layer.x, layer.y, layer.w, layer.h, 14);
      ctx.fillStyle = "rgba(255, 255, 255, 0.94)";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = palette.accent_gold || "#D4A53A";
      ctx.stroke();
      const pad = 10;
      ctx.drawImage(layer.img, layer.x + pad, layer.y + pad, Math.max(8, layer.w - pad * 2), Math.max(8, layer.h - pad * 2));
    } else {
      ctx.drawImage(layer.img, layer.x, layer.y, layer.w, layer.h);
    }
    ctx.restore();
  }

  // 5. Draw all editable text layers with exact fontVariant & alignment
  for (const layer of textLayers) {
    if (!layer.text || !layer.text.trim()) continue;
    const m = measureLayerBounds(layer);
    const maxW = layer.maxWidth || 500;
    ctx.save();
    ctx.font = buildCanvasFont(layer);
    ctx.fillStyle = layer.color || "#2A1508";
    ctx.textBaseline = "top";
    if (layer.shadow) {
      ctx.shadowColor = "rgba(30, 15, 5, 0.20)";
      ctx.shadowBlur = 4;
      ctx.shadowOffsetX = 2;
      ctx.shadowOffsetY = 2;
    }
    let cy = layer.y;
    for (const line of m.lines) {
      const lw = ctx.measureText(line).width;
      let tx = layer.x;
      if (layer.align === "center") {
        tx = layer.x + (maxW - lw) / 2;
      } else if (layer.align === "right") {
        tx = layer.x + maxW - lw;
      }
      ctx.fillText(line, tx, cy);
      cy += m.lineH;
    }
    ctx.restore();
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
    if (fontPickerWrap) fontPickerWrap.classList.remove("hidden");
    layerTextInput.value = layer.text;
    layerSizeSlider.min = 14;
    layerSizeSlider.max = 120;
    layerSizeSlider.value = Math.round(layer.fontSize);
    layerSizeVal.textContent = `${Math.round(layer.fontSize)}px`;
    layerColorPicker.value = layer.color || "#ffffff";
    if (layerFontSelect) {
      const normalized = layer.fontVariant === "sans_bold" ? "display_bold" : (layer.fontVariant || "sans_reg");
      layerFontSelect.value = [...layerFontSelect.options].some((o) => o.value === normalized) ? normalized : "serif_bold";
    }
  } else {
    textEditorWrap.classList.add("hidden");
    colorPickerWrap.classList.add("hidden");
    if (fontPickerWrap) fontPickerWrap.classList.add("hidden");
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

if (layerFontSelect) {
  layerFontSelect.addEventListener("change", () => {
    const layer = canvasState.layers.find((l) => l.id === canvasState.selectedId);
    if (layer && layer.type === "text") {
      layer.fontVariant = layerFontSelect.value;
      renderCanvas(true);
    }
  });
}

cardOpacitySlider.addEventListener("input", () => {
  const pct = Number(cardOpacitySlider.value);
  canvasState.cardOpacity = pct / 100;
  cardOpacityVal.textContent = `${pct}%`;
  renderCanvas(true);
});

resetLayerBtn.addEventListener("click", () => {
  canvasState.layers = canvasState.initialLayers.map((l) => ({ ...l }));
  canvasState.cardOpacity = 1.0;
  cardOpacitySlider.value = 100;
  cardOpacityVal.textContent = "100%";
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
  const [bgImg, portraitImg, logoImg, secondaryLogoImg] = await Promise.all([
    loadImageAsync(v.bg_url),
    loadImageAsync(studioState.cutout_url),
    loadImageAsync(studioState.logo_url),
    loadImageAsync(studioState.secondary_logo_url),
  ]);

  if (document.fonts && document.fonts.ready) {
    try { await document.fonts.ready; } catch { /* ignore */ }
  }

  canvasState.width = meta.width || v.width || 1080;
  canvasState.height = meta.height || v.height || 1080;
  canvasState.bgImg = bgImg;
  canvasState.portraitImg = portraitImg;
  canvasState.logoImg = logoImg;
  canvasState.secondaryLogoImg = secondaryLogoImg;
  canvasState.identityPill = meta.identity_pill || null;
  canvasState.palette = meta.palette || {};
  canvasState.cardOpacity = 1.0;
  cardOpacitySlider.value = 100;
  cardOpacityVal.textContent = "100%";
  if (pillOpacityWrap) {
    pillOpacityWrap.classList.toggle("hidden", !canvasState.identityPill);
  }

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
      label: "Primary Logo",
      img: logoImg,
      x: meta.logo_layer.x,
      y: meta.logo_layer.y,
      w: meta.logo_layer.w,
      h: meta.logo_layer.h,
      framed: Boolean(meta.logo_layer.framed),
    });
  }
  if (secondaryLogoImg && meta.secondary_logo_layer) {
    layers.push({
      id: "secondary_logo",
      type: "image",
      label: "Partner Logo",
      img: secondaryLogoImg,
      x: meta.secondary_logo_layer.x,
      y: meta.secondary_logo_layer.y,
      w: meta.secondary_logo_layer.w,
      h: meta.secondary_logo_layer.h,
      framed: Boolean(meta.secondary_logo_layer.framed),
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
      fontVariant: tl.fontVariant || (tl.serif ? "serif_bold" : tl.bold ? "sans_bold" : "sans_reg"),
      align: tl.align || "left",
      maxLines: tl.maxLines || 6,
      shadow: Boolean(tl.shadow),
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
  const dna = meta.style_dna || {};
  const dnaBadge = dna.art_medium_label
    ? `${dna.art_medium_label} · ${dna.color_harmony_label} · ${dna.layout_pattern}`
    : v.archetype;
  metaInfo.textContent = `${v.variant_label} · ${dnaBadge} · ${v.width}×${v.height}px (${v.dpi} DPI)`;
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
  if (!uploadSlots.photo.rawFile) return;
  showLoading("Preparing transparent portrait cutout...");
  previewCutoutBtn.disabled = true;
  try {
    if (uploadSlots.photo.pendingPromise) {
      await uploadSlots.photo.pendingPromise;
    }
    syncLegacyUploadVars();
    const fd = new FormData();
    fd.append("photo", selectedPhoto || uploadSlots.photo.rawFile);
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
  showLoading("Finishing background removal on uploaded images...");
  generateBtn.disabled = true;
  regenerateVariationBtn.disabled = true;

  // Ensure all 3 upload slots finish background removal before submitting
  await Promise.all(
    Object.values(uploadSlots)
      .map((s) => s.pendingPromise)
      .filter(Boolean)
  );
  syncLegacyUploadVars();

  showLoading(
    mode === "all"
      ? "Directing 4 unique festival scenes & layouts (Traditional, Modern, Royal, Premium)..."
      : "Directing a unique festival scene, layout & custom greeting..."
  );

  const fd = new FormData(posterForm);
  fd.set("remove_background", removeBgToggle.checked ? "true" : "false");
  fd.set("use_remote_backdrop", "true");
  if (customSeed !== null) {
    fd.set("variation_seed", String(customSeed));
  }
  if (selectedPhoto) fd.append("photo", selectedPhoto);
  if (selectedLogo) fd.append("logo", selectedLogo);
  if (selectedSecondaryLogo) fd.append("secondary_logo", selectedSecondaryLogo);

  try {
    const data = await fetchJsonSafe("/api/posters/create", { method: "POST", body: fd });
    studioState.cutout_id = data.cutout_id;
    studioState.cutout_url = data.cutout_url;
    studioState.logo_id = data.logo_id;
    studioState.logo_url = data.logo_url;
    studioState.secondary_logo_id = data.secondary_logo_id;
    studioState.secondary_logo_url = data.secondary_logo_url;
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
  const pre = canvasState.layers.find((l) => l.id === "headline_prefix")?.text || "";
  const hl = canvasState.layers.find((l) => l.id === "headline")?.text || festivalNameInput.value;
  const sig = canvasState.layers.find((l) => l.id === "significance")?.text || "";
  const gr = canvasState.layers.find((l) => l.id === "greeting" || l.id === "top_quote")?.text || "";
  const snd = canvasState.layers.find((l) => l.id === "sender_name" || l.id === "sender")?.text || "";
  const role = canvasState.layers.find((l) => l.id === "sender_role")?.text || "";
  const fullHl = [pre, hl].filter(Boolean).join(" ").trim();
  const fullSnd = [snd, role].filter(Boolean).join(" — ").trim();
  const caption = [fullHl, sig, gr, fullSnd ? `— ${fullSnd}` : ""].filter(Boolean).join("\n\n");
  try {
    await navigator.clipboard.writeText(caption);
    shareBtn.textContent = "✅ Caption Copied!";
    setTimeout(() => (shareBtn.textContent = "📤 Copy Caption"), 2000);
  } catch {
    alert(caption);
  }
});

init();
