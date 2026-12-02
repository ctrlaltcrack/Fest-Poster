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
const posterResultImg = document.getElementById("posterResultImg");
const cutoutResultImg = document.getElementById("cutoutResultImg");

const editBar = document.getElementById("editBar");
const quickFormatSwitch = document.getElementById("quickFormatSwitch");
const applyEditBtn = document.getElementById("applyEditBtn");
const metaBar = document.getElementById("metaBar");
const metaInfo = document.getElementById("metaInfo");
const downloadPngLink = document.getElementById("downloadPngLink");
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
  variants: [],
  activeIdx: 0,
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
    const sankranti = allEventsCache.find((e) => e.short_name.toLowerCase().includes("sankranti"));
    if (sankranti && !eventSearch.value.trim() && selectedMonth === 1) {
      eventSelect.value = sankranti.id;
      applySelectedEvent(sankranti);
    } else if (allEventsCache.length > 0) {
      applySelectedEvent(allEventsCache[0]);
    }
  } catch (err) {
    console.error("Failed loading event library:", err);
  }
}

function applySelectedEvent(ev) {
  if (!ev) return;
  eventIdInput.value = ev.id;
  const baseName = ev.short_name;
  festivalNameInput.value = baseName.toLowerCase().startsWith("happy") ? baseName : `Happy ${baseName}`;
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
  if (tabName === "active" && posterResultImg.src) {
    posterResultImg.classList.remove("hidden");
    cutoutResultImg.classList.add("hidden");
  } else if (tabName === "cutout" && cutoutResultImg.src) {
    cutoutResultImg.classList.remove("hidden");
    posterResultImg.classList.add("hidden");
  }
}

document.querySelectorAll(".tab").forEach((b) => b.addEventListener("click", () => setTab(b.dataset.tab)));

function showLoading(msg) {
  emptyState.classList.add("hidden");
  posterResultImg.classList.add("hidden");
  cutoutResultImg.classList.add("hidden");
  loaderText.textContent = msg;
  loader.classList.remove("hidden");
}

function renderActiveVariant(idx) {
  studioState.activeIdx = idx;
  const v = studioState.variants[idx];
  if (!v) return;

  variantStrip.querySelectorAll(".variant-thumb").forEach((el, i) => {
    el.classList.toggle("active", i === idx);
  });

  posterResultImg.src = `${v.poster_url}?t=${Date.now()}`;
  loader.classList.add("hidden");
  setTab("active");

  quickFormatSwitch.value = v.output_format;
  editBar.classList.remove("hidden");
  metaBar.classList.remove("hidden");

  metaInfo.textContent = `${v.variant_label} · ${v.width}×${v.height}px (${v.dpi} DPI)`;
  downloadPngLink.href = v.download_png_url;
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
    card.addEventListener("click", () => renderActiveVariant(idx));
    variantStrip.appendChild(card);
  });
}

previewCutoutBtn.addEventListener("click", async () => {
  if (!selectedPhoto) return;
  showLoading("Preparing clean portrait cutout...");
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
    downloadPngLink.href = `${data.cutout_url}?download=1`;
  } catch (err) {
    loader.classList.add("hidden");
    emptyState.classList.remove("hidden");
    alert(err.message);
  } finally {
    previewCutoutBtn.disabled = false;
  }
});

posterForm.addEventListener("submit", async (e) => {
  e.preventDefault();
  const mode = document.getElementById("styleSelect").value;
  showLoading(
    mode === "all"
      ? "Designing Poster A (Traditional), Poster B (Modern) & Poster C (Premium)..."
      : "Designing your custom festival poster..."
  );
  generateBtn.disabled = true;

  const fd = new FormData(posterForm);
  fd.set("remove_background", removeBgToggle.checked ? "true" : "false");
  fd.set("use_remote_backdrop", "true");
  if (selectedPhoto) fd.append("photo", selectedPhoto);
  if (selectedLogo) fd.append("logo", selectedLogo);

  try {
    const data = await fetchJsonSafe("/api/posters/create", { method: "POST", body: fd });

    studioState.cutout_id = data.cutout_id;
    studioState.cutout_url = data.cutout_url;
    studioState.logo_id = data.logo_id;
    studioState.variants = data.variants || [];
    studioState.activeIdx = 0;

    if (data.cutout_url) {
      cutoutResultImg.src = `${data.cutout_url}?t=${Date.now()}`;
    }

    rebuildVariantStrip();
    renderActiveVariant(0);
  } catch (err) {
    loader.classList.add("hidden");
    emptyState.classList.remove("hidden");
    alert(err.message);
  } finally {
    generateBtn.disabled = false;
  }
});

applyEditBtn.addEventListener("click", async () => {
  const active = studioState.variants[studioState.activeIdx];
  if (!active) return;

  showLoading("Updating your poster preview...");
  applyEditBtn.disabled = true;

  const fd = new FormData(posterForm);
  fd.set("bg_id", active.bg_id);
  fd.set("style", active.style);
  fd.set("output_format", quickFormatSwitch.value);
  if (studioState.cutout_id) fd.set("cutout_id", studioState.cutout_id);
  if (studioState.logo_id) fd.set("logo_id", studioState.logo_id);

  try {
    const updated = await fetchJsonSafe("/api/posters/update", { method: "POST", body: fd });
    studioState.variants[studioState.activeIdx] = updated;
    rebuildVariantStrip();
    renderActiveVariant(studioState.activeIdx);
  } catch (err) {
    loader.classList.add("hidden");
    alert(err.message);
  } finally {
    applyEditBtn.disabled = false;
  }
});

shareBtn.addEventListener("click", async () => {
  const active = studioState.variants[studioState.activeIdx];
  if (!active) return;
  const caption = `${festivalNameInput.value}!\n${document.getElementById("greetingMessage").value}\n— ${document.getElementById("personName").value}`;
  try {
    if (navigator.share) {
      await navigator.share({ title: festivalNameInput.value, text: caption, url: window.location.origin + active.poster_url });
    } else {
      await navigator.clipboard.writeText(caption);
      shareBtn.textContent = "✅ Caption Copied!";
      setTimeout(() => (shareBtn.textContent = "📤 Share / Copy Caption"), 2000);
    }
  } catch {
    await navigator.clipboard.writeText(caption);
  }
});

init();
