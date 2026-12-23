// Map page: two provinces compared, dotted map, ranking list.
// Every number comes from data/provinces.json and data/map.json (written by src/export_web.py).

import { applyShell, escapeHtml, fetchJSON, formatNumber, langFromURL, t } from "./common.js";

const DEFAULT_A = "34";   // İstanbul
const DEFAULT_B = "63";   // Şanlıurfa
const LOW = 50;           // dot colours: below half the Türkiye average ...
const HIGH = 100;         // ... between half and the average, above the average
const SPARK_W = 120;      // sparkline drawing (same frame as the design)
const SPARK_H = 40;
const phone = matchMedia("(max-width: 799px)");

const $ = (id) => document.getElementById(id);

let P, M, state;
const byPlate = new Map();
const sparkRange = {};    // per price basis: [min, max] of the index over all provinces and years

// --- State and URL -------------------------------------------------------------------

function readState() {
  const q = new URLSearchParams(location.search);
  const years = P.years;
  const valid = (plate) => byPlate.has(plate);
  let a = valid(q.get("a")) ? q.get("a") : DEFAULT_A;
  let b = valid(q.get("b")) ? q.get("b") : DEFAULT_B;
  if (a === b) [a, b] = [DEFAULT_A, DEFAULT_B];
  const year = Number(q.get("year"));
  return {
    lang: langFromURL(),
    a, b,
    year: years.includes(year) ? year : years[years.length - 1],
    basis: q.get("basis") === "real" ? "real" : "current",
    view: ["top", "bottom", "all"].includes(q.get("list")) ? q.get("list") : "top",
  };
}

function writeURL() {
  const q = new URLSearchParams({ lang: state.lang, a: state.a, b: state.b, year: state.year, basis: state.basis });
  if (state.view !== "top") q.set("list", state.view);
  history.replaceState(null, "", `?${q}`);
}

function set(changes) {
  Object.assign(state, changes);
  writeURL();
  render();
}

// Tapping a row or a dot: the province becomes the second one (the first stays as reference).
function pick(plate) {
  if (plate !== state.a && plate !== state.b) set({ b: plate });
}

// --- Values ---------------------------------------------------------------------------

const yearIndex = () => P.years.indexOf(state.year);
const level = (p) => (state.basis === "real" ? p.real_tl : p.tl);
const index = (p) => (state.basis === "real" ? p.real_rel : p.rel);
const money = (value) => t(state.lang, "currency", { value: formatNumber(value, state.lang) });
const idx = (value) => formatNumber(value, state.lang, 1);

function ranked() {
  const i = yearIndex();
  return [...P.provinces].sort((x, y) => index(y)[i] - index(x)[i]);
}

// --- Rendering ----------------------------------------------------------------------------

function render() {
  const lang = state.lang;
  applyShell(lang, P.years, (l) => set({ lang: l }));
  document.title = t(lang, "title_map");
  renderControls();
  renderCompare();
  renderMap();
  renderList();
  fitText();
}

function renderControls() {
  const names = [...P.provinces].sort((x, y) => x.name.localeCompare(y.name, "tr"));
  for (const [id, key] of [["province-a", "a"], ["province-b", "b"]]) {
    const select = $(id);
    if (!select.options.length) {
      select.innerHTML = names.map((p) => `<option value="${p.plate}">${escapeHtml(p.name)}</option>`).join("");
    }
    select.value = state[key];
  }
  for (const button of document.querySelectorAll("[data-basis]")) {
    button.setAttribute("aria-pressed", String(button.dataset.basis === state.basis));
  }
  for (const button of document.querySelectorAll("[data-view]")) {
    button.setAttribute("aria-pressed", String(button.dataset.view === state.view));
  }
  const slider = $("year");
  slider.min = P.years[0];
  slider.max = P.years[P.years.length - 1];
  slider.value = state.year;
  $("year-val").textContent = state.year;
  $("year-first").textContent = P.years[0];
  $("year-last").textContent = P.years[P.years.length - 1];
}

function renderCompare() {
  const lang = state.lang;
  const i = yearIndex();
  const a = byPlate.get(state.a);
  const b = byPlate.get(state.b);
  // the higher of the two is named first
  const [hi, lo] = level(a)[i] >= level(b)[i] ? [a, b] : [b, a];
  const unit = state.basis === "real" ? t(lang, "real_unit", { year: P.real_reference_year }) : "";
  for (const [id, p] of [["cmp-hi", hi], ["cmp-lo", lo]]) {
    const box = $(id);
    box.querySelector(".cmp-name").textContent = p.name;
    box.querySelector(".cmp-val").textContent = money(level(p)[i]);
    box.querySelector(".cmp-unit").textContent = unit;
    box.querySelector(".cmp-unit").hidden = !unit;
  }
  const x = formatNumber(level(hi)[i] / level(lo)[i], lang, 1);
  $("ratio").textContent = t(lang, "times", { x });
  $("ratio-sr").textContent = t(lang, "times_sr", { hi: hi.name, lo: lo.name, x });

  // In the real view, explain the gap to the current-price ratio, but only when the
  // two ratios differ as shown (rounded to one decimal).
  const [nh, nl] = hi.tl[i] >= lo.tl[i] ? [hi, lo] : [lo, hi];
  const nominalX = formatNumber(nh.tl[i] / nl.tl[i], lang, 1);
  const note = $("real-note");
  note.hidden = state.basis !== "real" || nominalX === x;
  if (!note.hidden) note.textContent = t(lang, "real_note", { x: nominalX });
  $("map").setAttribute("aria-label", t(lang, "map_label", { a: a.name, b: b.name }));
}

let hovered = null;

function renderMap() {
  const i = yearIndex();
  const paths = { lo: "", mid: "", hi: "", hover: "" };
  for (const [x, y, plate] of M.dots) {
    const v = index(byPlate.get(plate))[i];
    const d = `M${x} ${y}h0`;
    paths[v < LOW ? "lo" : v <= HIGH ? "mid" : "hi"] += d;
    if (plate === hovered) paths.hover += d;
  }
  const hoverColour = () => {
    if (!hovered) return "none";
    const v = index(byPlate.get(hovered))[i];
    return v < LOW ? "var(--lo)" : v <= HIGH ? "#FFFFFF" : "var(--hi)";
  };
  const marker = (plate) => {
    const [x, y] = M.markers[plate];
    return `<circle cx="${x}" cy="${y}" r="9" fill="var(--deep)" stroke="#FFFFFF" stroke-width="3"/>`
      + `<circle cx="${x}" cy="${y}" r="3.5" fill="#FFFFFF"/>`;
  };
  const dotPath = (d, colour, width) =>
    `<path d="${d}" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" fill="none"/>`;
  $("map").innerHTML =
    dotPath(paths.mid, "#FFFFFF", 4.4) + dotPath(paths.lo, "var(--lo)", 4.4) + dotPath(paths.hi, "var(--hi)", 4.4)
    + (paths.hover ? dotPath(paths.hover, hoverColour(), 6.6) : "")
    + marker(state.a) + marker(state.b);
}

function sparkline(p) {
  const values = index(p);
  const [min, max] = sparkRange[state.basis];
  const n = values.length;
  const pt = (v, k) => [(k * SPARK_W) / (n - 1), (SPARK_H * (max - v)) / (max - min)];
  const points = values.map((v, k) => pt(v, k).map((c) => c.toFixed(1)).join(",")).join(" ");
  const [cx, cy] = pt(values[yearIndex()], yearIndex());
  const r = phone.matches ? 6 : 4.5;
  return `<svg class="spark" viewBox="-3 -3 130 46" aria-hidden="true"><polyline points="${points}"/>`
    + `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}"/></svg>`;
}

function renderList() {
  const lang = state.lang;
  const i = yearIndex();
  const order = ranked();
  let rows = order.map((p, k) => [k + 1, p]);
  if (state.view === "top") rows = rows.slice(0, 5);
  if (state.view === "bottom") rows = rows.slice(-5).reverse();

  const titleKey = state.basis === "real" ? "list_title_real" : "list_title";
  $("list-title").textContent = t(lang, titleKey, { year: state.year, ref: P.real_reference_year });

  const first = P.years[0];
  const list = $("list");
  list.classList.toggle("long", state.view === "all");
  list.classList.toggle("wide-rank", state.view !== "top");
  document.querySelector(".content").classList.toggle("long", state.view === "all");
  list.innerHTML = rows.map(([rank, p]) => `
    <button type="button" class="row" data-plate="${p.plate}">
      <span class="rank">${rank}</span>
      <span class="who"><span class="name">${escapeHtml(p.name)}</span><span class="val">${money(level(p)[i])}</span></span>
      ${sparkline(p)}
      <span class="idx"><span class="big">${idx(index(p)[i])}</span><span class="since">${t(lang, "since", { year: first, value: idx(index(p)[0]) })}</span></span>
    </button>`).join("");
}

// --- Long names: shrink the font until the name fits on one line --------------------------

const measure = document.createElement("canvas").getContext("2d");
const MIN_FONT = 13;

function fitText() {
  const elements = [...document.querySelectorAll(".pair select, .row .name")];
  for (const el of elements) el.style.fontSize = "";
  // read every size first, then write, so the browser lays out the page only once
  const sizes = elements.map((el) => {
    const style = getComputedStyle(el);
    const size = parseFloat(style.fontSize);
    measure.font = `${style.fontWeight} ${size}px ${style.fontFamily}`;
    const text = el.tagName === "SELECT" ? el.selectedOptions[0]?.text ?? "" : el.textContent;
    const room = el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const width = measure.measureText(text).width;
    return width > room && room > 0 ? Math.max(MIN_FONT, Math.floor((size * room * 10) / width) / 10) : null;
  });
  elements.forEach((el, k) => { if (sizes[k]) el.style.fontSize = `${sizes[k]}px`; });
}

// --- Map pointer: nearest dot under the pointer -------------------------------------------

function provinceAt(event) {
  const svg = $("map");
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
  let best = null;
  let bestDist = (M.step * 0.9) ** 2;
  for (const [x, y, plate] of M.dots) {
    const d = (x - point.x) ** 2 + (y - point.y) ** 2;
    if (d < bestDist) [best, bestDist] = [plate, d];
  }
  return best;
}

function showTip(event, plate) {
  const tip = $("tip");
  if (!plate) {
    tip.hidden = true;
    return;
  }
  const p = byPlate.get(plate);
  const i = yearIndex();
  tip.textContent = t(state.lang, "tip", { name: p.name, index: idx(index(p)[i]), value: money(level(p)[i]) });
  tip.hidden = false;
  const box = $("map").parentElement.getBoundingClientRect();
  const half = tip.offsetWidth / 2;
  const x = Math.min(Math.max(event.clientX - box.left, half + 4), box.width - half - 4);
  tip.style.left = `${x}px`;
  tip.style.top = `${event.clientY - box.top}px`;
}

function setHover(plate, event) {
  if (plate !== hovered) {
    hovered = plate;
    renderMap();
  }
  showTip(event, plate);
}

// --- Start ------------------------------------------------------------------------------------

async function main() {
  [P, M] = await Promise.all([fetchJSON("data/provinces.json"), fetchJSON("data/map.json")]);
  for (const p of P.provinces) byPlate.set(p.plate, p);
  for (const [basis, key] of [["current", "rel"], ["real", "real_rel"]]) {
    const all = P.provinces.flatMap((p) => p[key]);
    sparkRange[basis] = [Math.min(...all), Math.max(...all)];
  }
  state = readState();

  $("province-a").addEventListener("change", (e) => {
    const plate = e.target.value;
    set(plate === state.b ? { a: plate, b: state.a } : { a: plate });
  });
  $("province-b").addEventListener("change", (e) => {
    const plate = e.target.value;
    set(plate === state.a ? { b: plate, a: state.b } : { b: plate });
  });
  $("swap").addEventListener("click", () => set({ a: state.b, b: state.a }));
  for (const button of document.querySelectorAll("[data-basis]")) {
    button.addEventListener("click", () => set({ basis: button.dataset.basis }));
  }
  for (const button of document.querySelectorAll("[data-view]")) {
    button.addEventListener("click", () => set({ view: button.dataset.view }));
  }
  $("year").addEventListener("input", (e) => set({ year: Number(e.target.value) }));
  $("list").addEventListener("click", (e) => {
    const row = e.target.closest(".row");
    if (row) pick(row.dataset.plate);
  });

  const svg = $("map");
  svg.addEventListener("pointermove", (e) => {
    if (e.pointerType === "mouse") setHover(provinceAt(e), e);
  });
  svg.addEventListener("pointerleave", (e) => {
    if (e.pointerType === "mouse") setHover(null, e);
  });
  svg.addEventListener("click", (e) => {
    const plate = provinceAt(e);
    setHover(plate, e);
    if (plate) pick(plate);
  });
  phone.addEventListener("change", render);
  let resizing = 0;
  addEventListener("resize", () => {
    cancelAnimationFrame(resizing);
    resizing = requestAnimationFrame(fitText);
  });

  render();
  document.fonts.ready.then(fitText);   // measure again once Jost has loaded
}

main().catch((error) => {
  console.error(error);
  document.querySelector(".content").insertAdjacentHTML("afterbegin",
    `<p role="alert">Veri yüklenemedi / Could not load the data: ${escapeHtml(error.message)}</p>`);
});
