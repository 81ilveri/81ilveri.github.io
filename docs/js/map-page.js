// Map page: two provinces compared, dotted map, ranking list. Two topics:
// - Üretim (gdp): GDP per capita, data/provinces.json
// - Eğitim (edu): mean years of schooling, or university graduates by sex, data/education.json
// Every number comes from the JSON files written by src/export_web.py.

import {
  applyShell, escapeHtml, fetchJSON, formatNumber, formatPercent, langFromURL, t, trLocative,
} from "./common.js";

const DEFAULT_A = "34";   // İstanbul
const DEFAULT_B = "63";   // Şanlıurfa
const LOW = 50;           // GDP dot colours: below half the Türkiye average ...
const HIGH = 100;         // ... between half and the average, above the average
const YEARS_BELOW = 10;   // education, mean years: "up to 1 year below Türkiye", in tenths of a year
const MEN_AHEAD = 5;      // education, by sex: men ahead by this many points or more -> pink
const SPARK_W = 120;      // sparkline drawing (same frame as the design)
const SPARK_H = 40;
// "25-34" -> "25–34", with a word joiner so the line never breaks after the dash
const ageText = (band) => band.replace("-", "–\u2060");
const AGE_PARAM = { "25-34": "25-34", "25+": "25plus" };   // age band <-> value in the URL
const phone = matchMedia("(max-width: 799px)");

const $ = (id) => document.getElementById(id);

let P, M, E, S, state;
const byPlate = new Map();   // GDP records
const eduBy = new Map();     // education records
const sparkRange = {};       // per series: [min, max] over all provinces and years

// --- State and URL -------------------------------------------------------------------
// Old links have no "topic": they open Üretim exactly as before.

const isEdu = () => state.topic === "edu";
const isSex = () => isEdu() && state.edu === "sex";

// The years the current view can show.
function years() {
  if (!isEdu()) return P.years;
  return state.edu === "sex" ? E.share_years : E.years;
}

const validYear = (year) => (years().includes(year) ? year : years()[years().length - 1]);

function readState() {
  const q = new URLSearchParams(location.search);
  const valid = (plate) => byPlate.has(plate);
  let a = valid(q.get("a")) ? q.get("a") : DEFAULT_A;
  let b = valid(q.get("b")) ? q.get("b") : DEFAULT_B;
  if (a === b) [a, b] = [DEFAULT_A, DEFAULT_B];
  const age = Object.keys(AGE_PARAM).find((band) => AGE_PARAM[band] === q.get("age"));
  state = {
    lang: langFromURL(),
    topic: q.get("topic") === "edu" ? "edu" : "gdp",
    a, b,
    year: Number(q.get("year")),
    basis: q.get("basis") === "real" ? "real" : "current",
    edu: q.get("view") === "sex" ? "sex" : "years",
    age: E.bands.includes(age) ? age : E.bands[0],
    view: ["top", "bottom", "all"].includes(q.get("list")) ? q.get("list") : "top",
  };
  state.year = validYear(state.year);
}

function writeURL() {
  let q;
  if (!isEdu()) {
    q = new URLSearchParams({ lang: state.lang, a: state.a, b: state.b, year: state.year, basis: state.basis });
  } else {
    q = new URLSearchParams({ lang: state.lang, topic: "edu", view: state.edu, a: state.a, b: state.b, year: state.year });
    if (state.edu === "sex") q.set("age", AGE_PARAM[state.age]);
  }
  if (state.view !== "top") q.set("list", state.view);
  history.replaceState(null, "", `?${q}`);
}

function set(changes) {
  Object.assign(state, changes);
  state.year = validYear(state.year);   // e.g. 2008 has no education data: use the last year
  writeURL();
  render();
}

// Tapping a row or a dot: the province becomes the second one (the first stays as reference).
function pick(plate) {
  if (plate !== state.a && plate !== state.b) set({ b: plate });
}

// --- Values ---------------------------------------------------------------------------

const yearIndex = () => years().indexOf(state.year);
const level = (p) => (state.basis === "real" ? p.real_tl : p.tl);
const index = (p) => (state.basis === "real" ? p.real_rel : p.rel);
const money = (value) => t(state.lang, "currency", { value: formatNumber(value, state.lang) });
const idx = (value) => formatNumber(value, state.lang, 1);
const one = (value) => formatNumber(value, state.lang, 1);
const tenths = (value) => Math.round(value * 10);             // compare years at one decimal
const share = (value) => formatPercent(value / 100, state.lang, 1);
const meanYears = (plate) => (plate === "TR" ? E.turkey : eduBy.get(plate)).mean[yearIndex()];
const grad = (plate) => {
  const g = eduBy.get(plate).grad[state.age];
  return { f: g.female[yearIndex()], m: g.male[yearIndex()] };
};
// a signed number of points: +9,3 / −0,6 (a real minus sign)
const signed = (value) => (value > 0 ? "+" : value < 0 ? "\u2212" : "") + formatNumber(Math.abs(value), state.lang, 1);

// Dot colour class for a province in the current view: "lo", "mid" or "hi".
function colourClass(plate) {
  if (!isEdu()) {
    const v = index(byPlate.get(plate))[yearIndex()];
    return v < LOW ? "lo" : v <= HIGH ? "mid" : "hi";
  }
  if (state.edu === "years") {
    const gap = tenths(meanYears("TR")) - tenths(meanYears(plate));
    return gap <= 0 ? "hi" : gap <= YEARS_BELOW ? "mid" : "lo";
  }
  const { f, m } = grad(plate);
  return f > m ? "hi" : m - f < MEN_AHEAD ? "mid" : "lo";
}

function ranked() {
  const i = yearIndex();
  if (!isEdu()) return [...P.provinces].sort((x, y) => index(y)[i] - index(x)[i]);
  const byName = (x, y) => x.name.localeCompare(y.name, "tr");
  if (state.edu === "years") {
    return [...E.provinces].sort((x, y) => y.mean[i] - x.mean[i] || byName(x, y));
  }
  const gap = (p) => grad(p.plate).f - grad(p.plate).m;
  return [...E.provinces].sort((x, y) => gap(y) - gap(x) || byName(x, y));
}

// --- Rendering ----------------------------------------------------------------------------

function render() {
  const lang = state.lang;
  applyShell(lang, isEdu() ? E.years : P.years, (l) => set({ lang: l }), isEdu() ? "source_edu" : "source", S);
  document.title = t(lang, "title_map");
  renderControls();
  renderCompare();
  renderMap();
  renderList();
  fitText();
}

function press(selector, attribute, value) {
  for (const button of document.querySelectorAll(selector)) {
    button.setAttribute("aria-pressed", String(button.dataset[attribute] === value));
  }
}

function renderControls() {
  const lang = state.lang;
  const names = [...P.provinces].sort((x, y) => x.name.localeCompare(y.name, "tr"));
  for (const [id, key] of [["province-a", "a"], ["province-b", "b"]]) {
    const select = $(id);
    if (!select.options.length) {
      select.innerHTML = names.map((p) => `<option value="${p.plate}">${escapeHtml(p.name)}</option>`).join("");
    }
    select.value = state[key];
  }
  press("[data-topic]", "topic", state.topic);
  press("[data-basis]", "basis", state.basis);
  press("[data-edu]", "edu", state.edu);
  press("[data-view]", "view", state.view);
  document.querySelector(".basis:not(.edu-view)").hidden = isEdu();
  document.querySelector(".edu-view").hidden = !isEdu();

  // year: a slider, or (women and men) two buttons for age and two for year
  $("slider-box").hidden = isSex();
  $("sex-controls").hidden = !isSex();
  if (isSex()) {
    $("age-seg").innerHTML = E.bands.map((band) =>
      `<button type="button" data-age="${band}" aria-pressed="${band === state.age}">${ageText(band)}</button>`).join("");
    $("year-seg").innerHTML = E.share_years.map((year) =>
      `<button type="button" data-year="${year}" aria-pressed="${year === state.year}">${year}</button>`).join("");
  } else {
    const ys = years();
    const slider = $("year");
    slider.min = ys[0];
    slider.max = ys[ys.length - 1];
    slider.value = state.year;
    $("year-val").textContent = state.year;
    $("year-first").textContent = ys[0];
    $("year-last").textContent = ys[ys.length - 1];
  }

  const legend = !isEdu() ? "legend" : state.edu === "years" ? "edu_legend" : "sex_legend";
  for (const part of ["lo", "mid", "hi"]) $(`legend-${part}`).textContent = t(lang, `${legend}_${part}`);
  $("list-note").textContent = t(lang, !isEdu() ? "list_note" : state.edu === "years" ? "edu_note" : "sex_note");
}

function renderCompare() {
  const lang = state.lang;
  const i = yearIndex();
  const a = byPlate.get(state.a);
  const b = byPlate.get(state.b);
  $("map").setAttribute("aria-label", t(lang, "map_label", { a: a.name, b: b.name }));

  $("bars").hidden = !isSex();
  $("sex-note").hidden = !isSex();
  $("cmp-names").hidden = isSex();
  $("ratio-box").hidden = isSex();
  $("real-note").hidden = true;
  if (isSex()) return renderBars();

  if (isEdu()) {
    // mean years: the higher province first, and the difference in years
    const [hi, lo] = meanYears(a.plate) >= meanYears(b.plate) ? [a, b] : [b, a];
    for (const [id, p] of [["cmp-hi", hi], ["cmp-lo", lo]]) {
      const box = $(id);
      box.querySelector(".cmp-name").textContent = p.name;
      box.querySelector(".cmp-val").textContent = t(lang, "years_value", { value: one(meanYears(p.plate)) });
      box.querySelector(".cmp-unit").hidden = true;
    }
    const gap = (tenths(meanYears(hi.plate)) - tenths(meanYears(lo.plate))) / 10;
    const x = one(gap);
    $("ratio").textContent = gap === 0 ? t(lang, "years_same") : t(lang, "years_apart", { x });
    $("ratio-sr").textContent = t(lang, "years_apart_sr", {
      hi: hi.name, a: one(meanYears(hi.plate)), lo: lo.name, b: one(meanYears(lo.plate)), x,
    });
    return;
  }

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
}

// Women and men: two bars per province (share of university graduates, 0 to 100 %),
// and one sentence on how many provinces women lead in.
function renderBars() {
  const lang = state.lang;
  const age = ageText(state.age);
  const bar = (label, value, kind) => `
    <div class="bar-row">
      <span class="bar-label">${label}</span>
      <span class="bar-track" aria-hidden="true"><span class="bar-fill ${kind}" style="width:${value.toFixed(2)}%"></span></span>
      <span class="bar-val">${share(value)}</span>
    </div>`;
  const group = (plate) => {
    const { f, m } = grad(plate);
    return `<div class="bar-group"><div class="bar-name">${escapeHtml(eduBy.get(plate).name)}</div>`
      + bar(t(lang, "women"), f, "f") + bar(t(lang, "men"), m, "m") + "</div>";
  };
  $("bars").innerHTML = `<p class="bars-title">${t(lang, "sex_title", { age, year: state.year })}</p>`
    + group(state.a) + group(state.b);
  $("sex-note").textContent = aheadSentence();
}

function aheadSentence() {
  const lang = state.lang;
  const ageKey = state.age === "25+" ? "sex_age_25plus" : `sex_age_${state.age.replace("-", "_")}`;
  const [first, last] = E.share_years;
  const [then, now] = E.women_ahead[state.age];
  const when = (year) => (lang === "tr" ? trLocative(year) : year);
  const place = (plates) => {
    const name = eduBy.get(plates[0]).name;
    return lang === "tr" ? trLocative(name) : name;
  };
  const clause = (plates, year, past, short) => {
    const values = { year: when(year), n: plates.length };
    if (plates.length === 0) return t(lang, past ? "ahead_none_past" : "ahead_none", values);
    if (plates.length === 1) return t(lang, past ? "ahead_one_past" : "ahead_one", { ...values, place: place(plates) });
    return t(lang, past ? "ahead_many_past" : short ? "ahead_many_short" : "ahead_many", values);
  };
  // "… 2011'de 2 ilde öndeydi, 2025'te 77 ilde.": the verb is not repeated after a number
  return t(lang, "sex_sentence", {
    age: t(lang, ageKey),
    first: clause(then, first, true),
    second: clause(now, last, false, then.length > 1),
  });
}

let hovered = null;
const COLOURS = { lo: "var(--lo)", mid: "#FFFFFF", hi: "var(--hi)" };

function renderMap() {
  const paths = { lo: "", mid: "", hi: "", hover: "" };
  const classes = new Map();
  for (const [x, y, plate] of M.dots) {
    if (!classes.has(plate)) classes.set(plate, colourClass(plate));
    const d = `M${x} ${y}h0`;
    paths[classes.get(plate)] += d;
    if (plate === hovered) paths.hover += d;
  }
  const marker = (plate) => {
    const [x, y] = M.markers[plate];
    return `<circle cx="${x}" cy="${y}" r="9" fill="var(--deep)" stroke="#FFFFFF" stroke-width="3"/>`
      + `<circle cx="${x}" cy="${y}" r="3.5" fill="#FFFFFF"/>`;
  };
  const dotPath = (d, colour, width) =>
    `<path d="${d}" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" fill="none"/>`;
  $("map").innerHTML =
    dotPath(paths.mid, COLOURS.mid, 4.4) + dotPath(paths.lo, COLOURS.lo, 4.4) + dotPath(paths.hi, COLOURS.hi, 4.4)
    + (paths.hover ? dotPath(paths.hover, COLOURS[colourClass(hovered)], 6.6) : "")
    + marker(state.a) + marker(state.b);
}

function sparkline(values, range) {
  const [min, max] = range;
  const n = values.length;
  const pt = (v, k) => [(k * SPARK_W) / (n - 1), (SPARK_H * (max - v)) / (max - min)];
  const points = values.map((v, k) => pt(v, k).map((c) => c.toFixed(1)).join(",")).join(" ");
  const [cx, cy] = pt(values[yearIndex()], yearIndex());
  const r = phone.matches ? 6 : 4.5;
  return `<svg class="spark" viewBox="-3 -3 130 46" aria-hidden="true"><polyline points="${points}"/>`
    + `<circle cx="${cx.toFixed(1)}" cy="${cy.toFixed(1)}" r="${r}"/></svg>`;
}

// One list row: rank, name with a line under it, optional sparkline, big value with a small line.
const row = (rank, p, sub, spark, big, small) => `
    <button type="button" class="row" data-plate="${p.plate}">
      <span class="rank">${rank}</span>
      <span class="who"><span class="name">${escapeHtml(p.name)}</span><span class="val">${sub}</span></span>
      ${spark}
      <span class="idx"><span class="big">${big}</span><span class="since">${small}</span></span>
    </button>`;

function renderList() {
  const lang = state.lang;
  const i = yearIndex();
  const order = ranked();
  // GDP: rank by position. Education: equal values (one decimal) share a rank.
  let rows = order.map((p, k) => [k + 1, p]);
  if (isEdu() && state.edu === "years") {
    rows = order.map((p) => [1 + order.filter((q) => tenths(q.mean[i]) > tenths(p.mean[i])).length, p]);
  }
  if (state.view === "bottom") rows = rows.reverse();
  if (state.view !== "all") {
    // five rows; for mean years, also every province tied with the fifth at one decimal
    let n = 5;
    if (isEdu() && state.edu === "years") {
      const fifth = tenths(rows[4][1].mean[i]);
      while (n < rows.length && tenths(rows[n][1].mean[i]) === fifth) n += 1;
    }
    rows = rows.slice(0, n);
  }

  const age = ageText(state.age);
  if (!isEdu()) {
    const titleKey = state.basis === "real" ? "list_title_real" : "list_title";
    $("list-title").textContent = t(lang, titleKey, { year: state.year, ref: P.real_reference_year });
  } else if (state.edu === "years") {
    $("list-title").textContent = t(lang, "edu_list_title", { year: state.year });
  } else {
    $("list-title").textContent = t(lang, "sex_list_title");
  }
  $("list-sub").hidden = !isSex();
  if (isSex()) $("list-sub").textContent = t(lang, "sex_list_sub", { age, year: state.year });

  const list = $("list");
  list.classList.toggle("long", state.view === "all");
  list.classList.toggle("wide-rank", state.view !== "top");
  list.classList.toggle("edu-sex", isSex());
  document.querySelector(".content").classList.toggle("long", state.view === "all");

  if (!isEdu()) {
    const first = P.years[0];
    const key = state.basis === "real" ? "real" : "current";
    list.innerHTML = rows.map(([rank, p]) => row(rank, p, money(level(p)[i]), sparkline(index(p), sparkRange[key]),
      idx(index(p)[i]), t(lang, "since", { year: first, value: idx(index(p)[0]) }))).join("");
  } else if (state.edu === "years") {
    const first = E.years[0];
    const when = lang === "tr" ? trLocative(first) : first;
    list.innerHTML = rows.map(([rank, p]) => row(rank, p, t(lang, "edu_since", { year: when, value: one(p.mean[0]) }),
      sparkline(p.mean, sparkRange.mean), one(p.mean[i]), t(lang, "edu_unit"))).join("");
  } else {
    list.innerHTML = rows.map(([rank, p]) => {
      const { f, m } = grad(p.plate);
      return row(rank, p, t(lang, "sex_shares", { f: share(f), m: share(m) }), "",
        signed(Math.round((f - m) * 10) / 10), t(lang, "sex_unit"));
    }).join("");
  }
}

// --- Long names: shrink the font until the text fits on one line --------------------------

const measure = document.createElement("canvas").getContext("2d");
const MIN_FONT = 13;

function fitText() {
  // [element whose size changes, its text]; the room is the element's own width
  const items = [...document.querySelectorAll(".pair select, .row .name")].map((el) =>
    [el, el.tagName === "SELECT" ? el.selectedOptions[0]?.text ?? "" : el.textContent]);
  if (!$("ratio-box").hidden) items.push([$("ratio-box"), $("ratio").textContent]);
  for (const [el] of items) el.style.fontSize = "";
  // read every size first, then write, so the browser lays out the page only once
  const sizes = items.map(([el, text]) => {
    const style = getComputedStyle(el);
    const size = parseFloat(style.fontSize);
    measure.font = `${style.fontWeight} ${size}px ${style.fontFamily}`;
    const room = el.clientWidth - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight);
    const width = measure.measureText(text).width;
    return width > room && room > 0 ? Math.max(MIN_FONT, Math.floor((size * room * 10) / width) / 10) : null;
  });
  items.forEach(([el], k) => { if (sizes[k]) el.style.fontSize = `${sizes[k]}px`; });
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

function tipText(plate) {
  const lang = state.lang;
  const p = byPlate.get(plate);
  if (!isEdu()) {
    const i = yearIndex();
    return t(lang, "tip", { name: p.name, index: idx(index(p)[i]), value: money(level(p)[i]) });
  }
  if (state.edu === "years") {
    return t(lang, "edu_tip", { name: p.name, value: one(meanYears(plate)), tr: one(meanYears("TR")) });
  }
  const { f, m } = grad(plate);
  return t(lang, "sex_tip", { name: p.name, f: share(f), m: share(m) });
}

function showTip(event, plate) {
  const tip = $("tip");
  if (!plate) {
    tip.hidden = true;
    return;
  }
  tip.textContent = tipText(plate);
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
  [P, M, E, S] = await Promise.all([
    fetchJSON("data/provinces.json"), fetchJSON("data/map.json"), fetchJSON("data/education.json"),
    fetchJSON("data/site.json"),
  ]);
  for (const p of P.provinces) byPlate.set(p.plate, p);
  for (const p of E.provinces) eduBy.set(p.plate, p);
  for (const [key, field, records] of [["current", "rel", P.provinces], ["real", "real_rel", P.provinces],
    ["mean", "mean", E.provinces]]) {
    const all = records.flatMap((p) => p[field]);
    sparkRange[key] = [Math.min(...all), Math.max(...all)];
  }
  readState();

  $("province-a").addEventListener("change", (e) => {
    const plate = e.target.value;
    set(plate === state.b ? { a: plate, b: state.a } : { a: plate });
  });
  $("province-b").addEventListener("change", (e) => {
    const plate = e.target.value;
    set(plate === state.a ? { b: plate, a: state.b } : { b: plate });
  });
  $("swap").addEventListener("click", () => set({ a: state.b, b: state.a }));
  const onButton = (selector, handler) => {
    for (const button of document.querySelectorAll(selector)) button.addEventListener("click", () => handler(button.dataset));
  };
  onButton("[data-topic]", (d) => set({ topic: d.topic }));
  onButton("[data-basis]", (d) => set({ basis: d.basis }));
  onButton("[data-edu]", (d) => set({ edu: d.edu }));
  onButton("[data-view]", (d) => set({ view: d.view }));
  // age and year buttons are redrawn on every render: listen on their box, keep the focus
  $("sex-controls").addEventListener("click", (e) => {
    const button = e.target.closest("button");
    if (!button) return;
    const selector = button.dataset.age ? `[data-age="${button.dataset.age}"]` : `[data-year="${button.dataset.year}"]`;
    if (button.dataset.age) set({ age: button.dataset.age });
    else set({ year: Number(button.dataset.year) });
    $("sex-controls").querySelector(selector)?.focus();
  });
  $("year").addEventListener("input", (e) => set({ year: Number(e.target.value) }));
  $("list").addEventListener("click", (e) => {
    const r = e.target.closest(".row");
    if (r) pick(r.dataset.plate);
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
