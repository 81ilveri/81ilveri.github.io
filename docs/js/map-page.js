// Map page: two provinces compared, dotted map, ranking list. Four categories ("topics"):
// - Ekonomi (gdp, called Üretim before): GDP per capita, data/provinces.json
// - Eğitim (edu): mean years of schooling, or university graduates by sex, data/education.json
// - Çalışma (work): labour force participation of women and men, data/work.json. The split by
//   sex is published for 26 regions, not by province, so this topic compares no provinces: it
//   shows Türkiye, or the one region the visitor picks ("İlini bul", the map or the list).
// - Sağlık (health): doctors or hospital beds per 100,000 people, data/health.json
// Every number comes from the JSON files written by src/export_web.py.

import {
  applyShell, escapeHtml, fetchJSON, formatNumber, formatPercent, langFromURL, t, trLocative, WORK_SCALE,
} from "./common.js";

const DEFAULT_A = "34";   // İstanbul
const DEFAULT_B = "63";   // Şanlıurfa
const LOW = 50;           // GDP dot colours: below half the Türkiye average ...
const HIGH = 100;         // ... between half and the average, above the average
const YEARS_BELOW = 10;   // education, mean years: "up to 1 year below Türkiye", in tenths of a year
const MEN_AHEAD = 5;      // education, by sex: men ahead by this many points or more -> pink
const HEALTH_LOW = 2 / 3; // health: below two thirds of the Türkiye value -> pink
const HEALTH_DIGITS = { doctors: 1, beds: 0 };   // health: decimals shown (and compared)
const { RATE_STEP, GAP_STEP, HALF } = WORK_SCALE;   // work: colour steps and the pink/mint limit
const PINK = [242, 120, 154];   // var(--lo)
const MINT = [147, 221, 185];   // var(--hi)
const SPARK_W = 120;      // sparkline drawing (same frame as the design)
const SPARK_H = 40;
// "25-34" -> "25–34", with a word joiner so the line never breaks after the dash
const ageText = (band) => band.replace("-", "–\u2060");
const AGE_PARAM = { "25-34": "25-34", "25+": "25plus" };   // age band <-> value in the URL
const phone = matchMedia("(max-width: 799px)");

const $ = (id) => document.getElementById(id);

let P, M, E, W, H, S, state;
const byPlate = new Map();   // GDP records
const eduBy = new Map();     // education records
const regionOf = new Map();  // work: plate -> its region record
const healthBy = new Map();  // health records
const workScale = {};        // work: colour bins {rate, gap}: [{from, to, colour}], and sparkline ranges
const sparkRange = {};       // per series: [min, max] over all provinces and years

// --- State and URL -------------------------------------------------------------------
// Old links have no "topic": they open Üretim exactly as before.

const isEdu = () => state.topic === "edu";
const isSex = () => isEdu() && state.edu === "sex";
const isWork = () => state.topic === "work";
const WORK_VIEWS = ["female", "male", "gap"];
const isHealth = () => state.topic === "health";
const HEALTH_VIEWS = ["doctors", "beds"];

// The years the current view can show.
function years() {
  if (isWork()) return W.years;
  if (isHealth()) return H.years;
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
    topic: ["edu", "work", "health"].includes(q.get("topic")) ? q.get("topic") : "gdp",
    a, b,
    year: Number(q.get("year")),
    basis: q.get("basis") === "real" ? "real" : "current",
    edu: q.get("view") === "sex" ? "sex" : "years",
    work: WORK_VIEWS.includes(q.get("view")) ? q.get("view") : "female",
    place: valid(q.get("place")) ? q.get("place") : null,   // work: the chosen province, or none
    health: HEALTH_VIEWS.includes(q.get("view")) ? q.get("view") : "doctors",
    age: E.bands.includes(age) ? age : E.bands[0],
    view: ["top", "bottom", "all"].includes(q.get("list")) ? q.get("list") : "top",
  };
  state.year = validYear(state.year);
}

function writeURL() {
  let q;
  if (isWork()) {
    // a and b are kept so that Üretim and Eğitim open with the same two provinces
    q = new URLSearchParams({ lang: state.lang, topic: "work", view: state.work });
    if (state.place) q.set("place", state.place);
    for (const [k, v] of [["a", state.a], ["b", state.b], ["year", state.year]]) q.set(k, v);
  } else if (isHealth()) {
    q = new URLSearchParams({ lang: state.lang, topic: "health", view: state.health, a: state.a, b: state.b, year: state.year });
  } else if (!isEdu()) {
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
// Work: it selects the province's region instead.
function pick(plate) {
  if (isWork()) {
    if (regionOf.get(plate) !== selectedRegion()) set({ place: plate });
    return;
  }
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
// health: per 100,000 people, in the current view; shown (and compared) at HEALTH_DIGITS
const hval = (plate, key = state.health) => (plate === "TR" ? H.turkey : healthBy.get(plate))[key][yearIndex()];
const hround = (value) => Number(value.toFixed(HEALTH_DIGITS[state.health]));
const hfmt = (value) => formatNumber(value, state.lang, HEALTH_DIGITS[state.health]);
// work: the value of a region in the current view (or another one), in %, or points for the gap
const rate = (region, key = state.work) => region[key][yearIndex()];
const pct = (value) => formatPercent(value / 100, state.lang, 1);
// a region of one province is called by that province's name ("İstanbul"), the others
// "Antalya, Isparta, Burdur bölgesi"
const regionName = (region) => (region.plates.length === 1 ? region.name : t(state.lang, "work_region", { names: region.name }));
const selectedRegion = () => (state.place ? regionOf.get(state.place) : null);
const when = (year) => (state.lang === "tr" ? trLocative(year) : year);
// a signed number of points: +9,3 / −0,6 (a real minus sign)
const signed = (value) => (value > 0 ? "+" : value < 0 ? "\u2212" : "") + formatNumber(Math.abs(value), state.lang, 1);

// Dot colour class for a province in the current view: "lo", "mid" or "hi".
function colourClass(plate) {
  if (isHealth()) {
    // against Türkiye in the same year: average or above, below, below two thirds
    const v = hround(hval(plate));
    const tr = hround(hval("TR"));
    return v >= tr ? "hi" : v < tr * HEALTH_LOW ? "lo" : "mid";
  }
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

// Work: colour bins of one size from the lowest to the highest value of any region in any
// year, so colours mean the same in every year (and for women and men alike).
function colourBins(values, step, colourOf) {
  const lo = Math.floor(Math.min(...values) / step) * step;
  const hi = Math.max(lo + step, Math.ceil(Math.max(...values) / step) * step);
  const bins = [];
  for (let from = lo; from < hi; from += step) bins.push({ from, to: from + step });
  bins.forEach((bin, k) => { bin.colour = colourOf(bin, k, bins); });
  return bins;
}

// A colour between white (weight 0) and the full colour (weight 1).
const tint = (rgb, weight) => `rgb(${rgb.map((c) => Math.round(255 + (c - 255) * weight)).join(" ")})`;
// colour weight of bin k of n: the lightest bin (k = 0) at `light`, the last one full
const strength = (k, n, light = 0.45) => (n === 1 ? 1 : light + ((1 - light) * k) / (n - 1));

function workColour(value) {
  const bins = workScale[state.work === "gap" ? "gap" : "rate"];
  const k = bins.findIndex((bin) => value < bin.to);
  return bins[k < 0 ? bins.length - 1 : k].colour;
}

function dotColour(plate) {
  if (isWork()) return workColour(rate(regionOf.get(plate)));
  return COLOURS[colourClass(plate)];
}

function ranked() {
  const i = yearIndex();
  if (isWork()) {
    const key = state.work;
    return [...W.regions].sort((x, y) => y[key][i] - x[key][i] || x.name.localeCompare(y.name, "tr"));
  }
  if (isHealth()) {
    const key = state.health;
    return [...H.provinces].sort((x, y) => y[key][i] - x[key][i] || x.name.localeCompare(y.name, "tr"));
  }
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
  const [shellYears, sourceKey] = isWork() ? [W.years, "source_work"] : isHealth() ? [H.years, "source_health"]
    : isEdu() ? [E.years, "source_edu"] : [P.years, "source"];
  applyShell(lang, shellYears, (l) => set({ lang: l }), sourceKey, S);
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
  press("[data-work]", "work", state.work);
  press("[data-health]", "health", state.health);
  press("[data-view]", "view", state.view);
  $("basis-seg").hidden = state.topic !== "gdp";
  $("edu-seg").hidden = !isEdu();
  $("work-seg").hidden = !isWork();
  $("health-seg").hidden = !isHealth();
  // work: one "find your province" selector instead of the two provinces
  $("pair").hidden = isWork();
  $("find").hidden = !isWork();
  if (isWork()) {
    $("place").innerHTML = `<option value="">${escapeHtml(t(lang, "find"))}</option>`
      + names.map((p) => `<option value="${p.plate}">${escapeHtml(p.name)}</option>`).join("");
    $("place").value = state.place ?? "";
  }
  // the third list tab: 81 provinces, or (work) the 26 regions
  document.querySelector('[data-view="all"]').textContent = isWork()
    ? t(lang, "view_all_work", { n: W.regions.length }) : t(lang, "view_all");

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

  $("legend").hidden = isWork();
  $("ramp").hidden = !isWork();
  if (isWork()) {
    renderRamp();
  } else {
    const legend = isHealth() ? "health_legend" : !isEdu() ? "legend" : state.edu === "years" ? "edu_legend" : "sex_legend";
    for (const part of ["lo", "mid", "hi"]) $(`legend-${part}`).textContent = t(lang, `${legend}_${part}`);
  }
  const note = isWork() ? "work_note" : isHealth() ? `health_note_${state.health}` : !isEdu() ? "list_note" : state.edu === "years" ? "edu_note" : "sex_note";
  $("list-note").textContent = t(lang, note);
}

// Work legend: the colour bins in a row, their limits under them, and the reading in words.
function renderRamp() {
  const lang = state.lang;
  const gap = state.work === "gap";
  const bins = workScale[gap ? "gap" : "rate"];
  const label = (v) => (gap ? formatNumber(v, lang) : formatPercent(v / 100, lang, 0));
  $("ramp-bar").innerHTML = bins.map((bin) => `<span style="background:${bin.colour}"></span>`).join("");
  const edges = [bins[0].from, ...bins.map((bin) => bin.to)];
  $("ramp-ticks").innerHTML = edges.map((v, k) =>
    `<span style="left:${((100 * k) / bins.length).toFixed(3)}%">${label(v)}</span>`).join("");
  $("ramp-words").textContent = gap
    ? t(lang, "work_ramp_gap")
    : t(lang, "work_ramp_rate", { half: formatPercent(HALF / 100, lang, 0) });
}

function renderCompare() {
  const lang = state.lang;
  const i = yearIndex();
  const a = byPlate.get(state.a);
  const b = byPlate.get(state.b);
  $("map").setAttribute("aria-label", !isWork() ? t(lang, "map_label", { a: a.name, b: b.name })
    : selectedRegion() ? t(lang, "work_map_label", { name: regionName(selectedRegion()) }) : t(lang, "work_map_label_none"));

  $("bars").hidden = !isSex();
  $("sex-note").hidden = !isSex();
  $("cmp-names").hidden = isSex() || isWork();
  $("ratio-box").hidden = isSex() || isWork();
  $("real-note").hidden = true;
  $("work-def").hidden = !isWork();
  $("health-def").hidden = !isHealth();
  $("visits-note").hidden = true;
  $("work-panel").hidden = !isWork();
  $("work-finding").hidden = true;
  document.querySelector(".compare").classList.toggle("work", isWork());
  if (isWork()) return renderWorkPanel();
  if (isSex()) return renderBars();
  if (isHealth()) return renderHealthCompare(a, b);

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
// one bar on a 0 to 100 % scale, with its label and value
const bar = (label, value, kind) => `
    <div class="bar-row">
      <span class="bar-label">${label}</span>
      <span class="bar-track" aria-hidden="true"><span class="bar-fill ${kind}" style="width:${value.toFixed(2)}%"></span></span>
      <span class="bar-val">${share(value)}</span>
    </div>`;

function renderBars() {
  const lang = state.lang;
  const age = ageText(state.age);
  const group = (plate) => {
    const { f, m } = grad(plate);
    return `<div class="bar-group"><div class="bar-name">${escapeHtml(eduBy.get(plate).name)}</div>`
      + bar(t(lang, "women"), f, "f") + bar(t(lang, "men"), m, "m") + "</div>";
  };
  $("bars").innerHTML = `<p class="bars-title">${t(lang, "sex_title", { age, year: state.year })}</p>`
    + group(state.a) + group(state.b);
  $("sex-note").textContent = aheadSentence();
}

// Health: the higher province first, its value per 100,000 people, and the ratio ("2,4 kat").
// Doctors view: one line on visits per doctor, for Türkiye as a whole (not by province).
function renderHealthCompare(a, b) {
  const lang = state.lang;
  const key = state.health;
  $("health-def").innerHTML = escapeHtml(t(lang, "health_def"))
    + (key === "beds" ? ` ${escapeHtml(t(lang, "health_def_beds"))}` : "");
  const [hi, lo] = hval(a.plate) >= hval(b.plate) ? [a, b] : [b, a];
  for (const [id, p] of [["cmp-hi", hi], ["cmp-lo", lo]]) {
    const box = $(id);
    box.querySelector(".cmp-name").textContent = p.name;
    box.querySelector(".cmp-val").textContent = t(lang, `health_value_${key}`, { value: hfmt(hval(p.plate)) });
    box.querySelector(".cmp-unit").textContent = t(lang, "per_100k");
    box.querySelector(".cmp-unit").hidden = false;
  }
  const x = formatNumber(hval(hi.plate) / hval(lo.plate), lang, 1);
  $("ratio").textContent = t(lang, "times", { x });
  $("ratio-sr").textContent = t(lang, `health_times_sr_${key}`, {
    hi: hi.name, a: hfmt(hval(hi.plate)), lo: lo.name, b: hfmt(hval(lo.plate)), x,
  });
  const k = H.visits.years.indexOf(state.year);
  if (key === "doctors" && k >= 0) {
    $("visits-note").hidden = false;
    $("visits-note").textContent = t(lang, "visits_note", {
      year: when(state.year), value: formatNumber(H.visits.values[k], lang),
    });
  }
}

// Work: Türkiye, or the selected region: its value as the big number, its rank among the
// regions and its difference from Türkiye. Gap view: women's and men's bars as well.
function renderWorkPanel() {
  const lang = state.lang;
  const key = state.work;
  const i = yearIndex();
  $("work-def-text").textContent = t(lang, "work_def");
  $("work-regional").textContent = t(lang, "work_regional", { n: W.regions.length });
  const finding = findingSentence();
  $("work-finding").hidden = !finding;
  $("work-finding").textContent = finding;

  const region = selectedRegion();
  const unit = region ?? W.turkey;
  const big = key === "gap" ? t(lang, "points", { x: one(rate(unit)) }) : pct(rate(unit));
  let facts = [t(lang, "work_pick_hint")];
  if (region) {
    const v = (r) => tenths(r[key][i]);   // compare at one decimal, as shown
    const rank = 1 + W.regions.filter((r) => v(r) > v(region)).length;
    const tied = W.regions.some((r) => r !== region && v(r) === v(region));
    const d = (v(region) - v(W.turkey)) / 10;
    const side = d > 0 ? "above" : d < 0 ? "below" : "same";
    facts = [
      t(lang, key === "gap" ? "work_rank_gap" : "work_rank", { rank, n: W.regions.length, tie: tied ? t(lang, "work_tied") : "" }),
      t(lang, `work_vs_tr${key === "gap" ? "_gap" : ""}_${side}`, { x: one(Math.abs(d)) }),
    ];
  }
  const bars = key !== "gap" ? "" : `<div class="bar-group">`
    + bar(t(lang, "women"), rate(unit, "female"), "f") + bar(t(lang, "men"), rate(unit, "male"), "m") + "</div>";
  $("work-panel").innerHTML = `
    <p class="work-kicker">${t(lang, `work_kicker_${key}`, { year: state.year })}</p>
    <h2 class="work-name">${escapeHtml(region ? regionName(region) : t(lang, "turkey"))}</h2>
    <p class="ratio work-big" id="work-big">${big}</p>
    ${bars}
    <ul class="work-facts">${facts.map((f) => `<li>${f}</li>`).join("")}</ul>
    ${region ? `<button type="button" class="work-back" data-back>${t(lang, "back_tr")}</button>` : ""}`;
}

// "Even the region with the highest rate for women is below the region with the lowest
// rate for men": only in a year where the data says so (women_below_men, from export_web.py).
function findingSentence() {
  const lang = state.lang;
  const i = yearIndex();
  if (!W.women_below_men[i]) return "";
  const extreme = (key, pickValue) => {
    const value = pickValue(...W.regions.map((r) => r[key][i]));
    const names = W.regions.filter((r) => r[key][i] === value).map((r) => r.name).join("; ");
    return t(lang, "work_finding_part", { names, value: pct(value) });
  };
  const text = t(lang, "work_finding", { year: when(state.year), fmax: extreme("female", Math.max), mmin: extreme("male", Math.min) });
  const always = W.women_below_men.every(Boolean)
    ? ` ${t(lang, "work_finding_all", { first: W.years[0], last: W.years[W.years.length - 1] })}` : "";
  return text + always;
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

// The provinces lit up under the pointer: one province, or (work) its whole region.
function litPlates() {
  if (!hovered) return new Set();
  return new Set(isWork() ? regionOf.get(hovered).plates : [hovered]);
}

function renderMap() {
  const paths = new Map();   // colour -> dots
  const hover = new Map();
  const chosen = new Map();  // work: the dots of the selected region
  const colours = new Map();
  const lit = litPlates();
  const region = isWork() ? selectedRegion() : null;
  const inRegion = new Set(region ? region.plates : []);
  for (const [x, y, plate] of M.dots) {
    if (!colours.has(plate)) colours.set(plate, dotColour(plate));
    const colour = colours.get(plate);
    const d = `M${x} ${y}h0`;
    const target = inRegion.has(plate) ? chosen : paths;
    target.set(colour, (target.get(colour) ?? "") + d);
    if (lit.has(plate)) hover.set(colour, (hover.get(colour) ?? "") + d);
  }
  const marker = (plate) => {
    const [x, y] = M.markers[plate];
    return `<circle cx="${x}" cy="${y}" r="9" fill="var(--deep)" stroke="#FFFFFF" stroke-width="3"/>`
      + `<circle cx="${x}" cy="${y}" r="3.5" fill="#FFFFFF"/>`;
  };
  const dotPath = (d, colour, width) =>
    `<path d="${d}" stroke="${colour}" stroke-width="${width}" stroke-linecap="round" fill="none"/>`;
  const draw = (map, width) => [...map].map(([colour, d]) => dotPath(d, colour, width)).join("");
  if (!isWork()) {
    $("map").innerHTML = draw(paths, 4.4) + draw(hover, 6.6) + marker(state.a) + marker(state.b);
    return;
  }
  // work: no province markers; the selected region stands out, every other dot is dimmed
  const ring = [...chosen.values()].join("");
  $("map").innerHTML = (region ? `<g opacity="0.4">${draw(paths, 4.4)}</g>` : draw(paths, 4.4))
    + (ring ? dotPath(ring, "#FFFFFF", 7.6) : "") + draw(chosen, 5.4) + draw(hover, 6.6);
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
const row = (rank, p, sub, spark, big, small, selected = false) => `
    <button type="button" class="row${selected ? " sel" : ""}" data-plate="${p.plate}"${selected ? ' aria-current="true"' : ""}>
      <span class="rank">${rank}</span>
      <span class="who"><span class="name">${escapeHtml(p.name)}</span><span class="val">${sub}</span></span>
      ${spark}
      <span class="idx"><span class="big">${big}</span><span class="since">${small}</span></span>
    </button>`;

function renderList() {
  const lang = state.lang;
  const i = yearIndex();
  const order = ranked();
  // GDP: rank by position. Education and work: equal values (one decimal) share a rank.
  let rows = order.map((p, k) => [k + 1, p]);
  if (isEdu() && state.edu === "years") {
    rows = order.map((p) => [1 + order.filter((q) => tenths(q.mean[i]) > tenths(p.mean[i])).length, p]);
  }
  if (isWork()) {
    const v = (r) => tenths(r[state.work][i]);
    rows = order.map((r) => [1 + order.filter((q) => v(q) > v(r)).length, r]);
  }
  if (isHealth()) {
    const v = (p) => hround(p[state.health][i]);
    rows = order.map((p) => [1 + order.filter((q) => v(q) > v(p)).length, p]);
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
  if (isHealth()) {
    $("list-title").textContent = t(lang, `health_list_title_${state.health}`, { year: state.year });
  } else if (isWork()) {
    $("list-title").textContent = state.work === "gap"
      ? t(lang, "work_gap_list_title", { year: state.year })
      : t(lang, "work_list_title", { sex: t(lang, `work_${state.work}_word`), year: state.year });
  } else if (!isEdu()) {
    const titleKey = state.basis === "real" ? "list_title_real" : "list_title";
    $("list-title").textContent = t(lang, titleKey, { year: state.year, ref: P.real_reference_year });
  } else if (state.edu === "years") {
    $("list-title").textContent = t(lang, "edu_list_title", { year: state.year });
  } else {
    $("list-title").textContent = t(lang, "sex_list_title");
  }
  $("list-sub").hidden = !isSex() && !isWork();
  if (isSex()) $("list-sub").textContent = t(lang, "sex_list_sub", { age, year: state.year });
  if (isWork()) {
    $("list-sub").textContent = t(lang, state.work === "gap" ? "work_gap_list_sub" : "work_list_sub", { n: W.regions.length });
  }

  const list = $("list");
  list.classList.toggle("long", state.view === "all");
  list.classList.toggle("wide-rank", state.view !== "top");
  list.classList.toggle("edu-sex", isSex());
  list.classList.toggle("work", isWork());
  document.querySelector(".content").classList.toggle("long", state.view === "all");

  if (isHealth()) {
    const key = state.health;
    list.innerHTML = rows.map(([rank, p]) => row(rank, p,
      t(lang, "health_since", { year: when(H.years[0]), value: hfmt(p[key][0]) }),
      sparkline(p[key], sparkRange[key]), hfmt(p[key][i]), t(lang, `health_unit_${key}`))).join("");
  } else if (isWork()) {
    const key = state.work;
    // a region row: its first province stands for it when the row is tapped (see pick)
    const unit = (r) => ({ plate: r.plates[0], name: r.name });
    const sel = selectedRegion();
    list.innerHTML = rows.map(([rank, r]) => (key === "gap"
      ? row(rank, unit(r), t(lang, "sex_shares", { f: pct(rate(r, "female")), m: pct(rate(r, "male")) }),
        sparkline(r.gap, workScale.spark.gap), one(rate(r)), t(lang, "sex_unit"), r === sel)
      : row(rank, unit(r), t(lang, "work_since", { year: when(W.years[0]), value: pct(r[key][0]) }),
        sparkline(r[key], workScale.spark[key]), pct(rate(r)), t(lang, `work_${key}_word`), r === sel))).join("");
  } else if (!isEdu()) {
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
  // region names (work) wrap onto two lines instead
  const items = [...document.querySelectorAll(".pair select, .list:not(.work) .row .name")].map((el) =>
    [el, el.tagName === "SELECT" ? el.selectedOptions[0]?.text ?? "" : el.textContent]);
  if (!$("ratio-box").hidden) items.push([$("ratio-box"), $("ratio").textContent]);
  if (!$("work-panel").hidden) items.push([$("work-big"), $("work-big").textContent]);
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

function dotAt(event) {
  const svg = $("map");
  const point = new DOMPoint(event.clientX, event.clientY).matrixTransform(svg.getScreenCTM().inverse());
  let best = null;
  let bestDist = (M.step * 0.9) ** 2;
  for (const dot of M.dots) {
    const d = (dot[0] - point.x) ** 2 + (dot[1] - point.y) ** 2;
    if (d < bestDist) [best, bestDist] = [dot, d];
  }
  return best;
}

const provinceAt = (event) => dotAt(event)?.[2] ?? null;

function tipText(plate) {
  const lang = state.lang;
  const p = byPlate.get(plate);
  if (isHealth()) {
    return t(lang, `health_tip_${state.health}`, { name: p.name, value: hfmt(hval(plate)), tr: hfmt(hval("TR")) });
  }
  if (isWork()) {
    const r = regionOf.get(plate);
    if (state.work === "gap") {
      return t(lang, "work_tip_gap", { region: regionName(r), f: pct(rate(r, "female")), m: pct(rate(r, "male")), x: one(rate(r)) });
    }
    return t(lang, "work_tip", { region: regionName(r), sex: t(lang, `work_${state.work}_word`), value: pct(rate(r)) });
  }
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
  tip.classList.toggle("wrap", isWork() || isHealth());   // long texts (region names, health): let the box wrap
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
  [P, M, E, W, H, S] = await Promise.all([
    fetchJSON("data/provinces.json"), fetchJSON("data/map.json"), fetchJSON("data/education.json"),
    fetchJSON("data/work.json"), fetchJSON("data/health.json"), fetchJSON("data/site.json"),
  ]);
  for (const p of H.provinces) healthBy.set(p.plate, p);
  for (const r of W.regions) for (const plate of r.plates) regionOf.set(plate, r);
  if (regionOf.size !== P.provinces.length) throw new Error("work.json: every province needs one region");
  const rates = W.regions.flatMap((r) => [...r.female, ...r.male]);
  const gaps = W.regions.flatMap((r) => r.gap);
  workScale.rate = colourBins(rates, RATE_STEP, (bin, k, bins) => {
    // pink below half, mint from half up; darker further away from half
    const below = bins.filter((x) => x.to <= HALF);
    const above = bins.filter((x) => x.from >= HALF);
    return bin.to <= HALF
      ? tint(PINK, strength(below.length - 1 - below.indexOf(bin), below.length))
      : tint(MINT, strength(above.indexOf(bin), above.length));
  });
  // one colour from light to deep pink: the larger the gap, the darker
  workScale.gap = colourBins(gaps, GAP_STEP, (bin, k, bins) => tint(PINK, strength(k, bins.length, 0.12)));
  workScale.spark = {};   // sparklines: one range per view, so each trend stays readable
  for (const key of WORK_VIEWS) {
    const all = W.regions.flatMap((r) => r[key]);
    workScale.spark[key] = [Math.min(...all), Math.max(...all)];
  }
  for (const p of P.provinces) byPlate.set(p.plate, p);
  for (const p of E.provinces) eduBy.set(p.plate, p);
  for (const [key, field, records] of [["current", "rel", P.provinces], ["real", "real_rel", P.provinces],
    ["mean", "mean", E.provinces], ["doctors", "doctors", H.provinces], ["beds", "beds", H.provinces]]) {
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
  $("place").addEventListener("change", (e) => set({ place: e.target.value || null }));
  $("work-panel").addEventListener("click", (e) => {
    if (!e.target.closest("[data-back]")) return;
    set({ place: null });
    $("place").focus();   // the button is gone: move the focus to the selector
  });
  const onButton = (selector, handler) => {
    for (const button of document.querySelectorAll(selector)) button.addEventListener("click", () => handler(button.dataset));
  };
  onButton("[data-topic]", (d) => set({ topic: d.topic }));
  onButton("[data-basis]", (d) => set({ basis: d.basis }));
  onButton("[data-edu]", (d) => set({ edu: d.edu }));
  onButton("[data-work]", (d) => set({ work: d.work }));
  onButton("[data-health]", (d) => set({ health: d.health }));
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
    const dot = dotAt(e);
    const plate = dot?.[2] ?? null;
    setHover(plate, e);
    if (!plate) return;
    pick(plate);
    // work: a longer region name above the map can push the map down; keep the tip on the dot
    if (isWork()) {
      const at = new DOMPoint(dot[0], dot[1]).matrixTransform($("map").getScreenCTM());
      showTip({ clientX: at.x, clientY: at.y }, plate);
    }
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
