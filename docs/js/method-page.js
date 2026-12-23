// Data and method page. Texts come from texts.js and src/i18n.py (data/texts.json);
// the few figures shown (years, gaps, the Kırıkkale example, the number of regions) come from the data files.

import {
  addTexts, applyShell, escapeHtml, fetchJSON, formatNumber, formatPercent, langFromURL, markdown, t, trLocative,
  WORK_SCALE,
} from "./common.js";

const $ = (id) => document.getElementById(id);
const EXAMPLE = { plate: "71", from: 2023, to: 2025 };   // Kırıkkale: real index 2023 -> 2025
// Hakkari, Şırnak, Bingöl and Muş: unexplained jump in mean years of schooling, 2018 -> 2019
const JUMP = { plates: ["30", "73", "12", "49"], from: 2018, to: 2019 };

let P, C, E, W, H, S, lang;

function list(id, keys, values = {}) {
  $(id).innerHTML = keys.map((k) => `<li>${markdown(t(lang, k, values))}</li>`).join("");
}

function render() {
  applyShell(lang, P.years, (l) => {
    lang = l;
    const url = new URL(location.href);
    url.searchParams.set("lang", l);
    history.replaceState(null, "", url.search);
    render();
  }, "source", S);
  document.title = t(lang, "title_method");
  const span = { first: P.years[0], last: P.years[P.years.length - 1] };
  const [y1, y2] = E.share_years;
  const edu = { e1: E.years[0], e2: E.years[E.years.length - 1], y1, y2 };
  const work = {
    n: W.regions.length, w1: W.years[0], w2: W.years[W.years.length - 1],
    step: WORK_SCALE.RATE_STEP, gstep: WORK_SCALE.GAP_STEP, half: formatPercent(WORK_SCALE.HALF / 100, lang, 0),
  };
  const src = H.sources;
  const health = {
    p1: src.personnel[0], p2: src.personnel[1], b1: src.beds[0], b2: src.beds[1], v1: src.visits[0], v2: src.visits[1],
    n1: src.population[0], n2: src.population[1], y1: H.years[0], y2: H.years[H.years.length - 1],
  };
  list("sources", ["m_src_gdp", "m_src_total", "m_src_index", "m_src_edu_mean", "m_src_edu_level", "m_src_work",
    "m_src_health_personnel", "m_src_health_beds", "m_src_health_visits", "m_src_population",
    "m_src_map", "m_src_raw"], { ...span, ...edu, ...work, ...health });
  list("definitions", ["m_def_pc", "m_def_index", "m_def_pop", "m_def_real", "m_def_dots",
    "m_def_edu_mean", "m_def_edu_grad", "m_def_edu_dots", "m_def_work", "m_def_work_dots",
    "m_def_doctors", "m_def_beds", "m_def_health_dots"], { ...edu, ...work });
  renderHealthLimits();
  renderEducationLimits();
  // regions of one province (from the data): there the value is the province's own
  const single = W.regions.filter((r) => r.plates.length === 1).map((r) => r.name);
  const joined = single.length > 1
    ? `${single.slice(0, -1).join(", ")} ${lang === "tr" ? "ve" : "and"} ${single[single.length - 1]}` : single.join("");
  $("work-limits").innerHTML = markdown(["m_lim_regions", "m_lim_survey", "m_lim_work_cause"]
    .map((key) => `- ${t(lang, key, { ...work, single: joined })}`).join("\n"));

  const pct = (v, d) => formatPercent(v, lang, d);
  $("limits").innerHTML = markdown(t(lang, "nr_caveats", { chain_gap: pct(C.gaps.chain, 2), pop_gap: pct(C.gaps.population, 3) }))
    + markdown(t(lang, "notes"));

  const k = P.provinces.find((p) => p.plate === EXAMPLE.plate);
  const at = (year) => P.years.indexOf(year);
  const whole = (v) => formatNumber(v, lang, 0);
  $("kirikkale").innerHTML = markdown(t(lang, "m_kirikkale", {
    y1: EXAMPLE.from, y2: EXAMPLE.to,
    a: whole(k.real_rel[at(EXAMPLE.from)]), b: whole(k.real_rel[at(EXAMPLE.to)]), c: whole(k.rel[at(EXAMPLE.to)]),
  }));
}

// Health limits: the two populations are compared in the last year both data sets have.
function renderHealthLimits() {
  const year = Math.min(H.years[H.years.length - 1], P.years[P.years.length - 1]);
  const people = (v) => formatNumber(v, lang);
  $("health-limits").innerHTML = markdown([
    t(lang, "m_lim_health_pop", {
      year: lang === "tr" ? trLocative(year) : year,
      gdp: people(P.turkey.population[P.years.indexOf(year)]),
      adnks: people(H.turkey.population[H.years.indexOf(year)]),
    }),
    t(lang, "m_lim_health_jumps"), t(lang, "m_lim_health_where"), t(lang, "m_lim_health_cause"),
  ].map((text) => `- ${text}`).join("\n"));
}

// Education limits: the unknown-level share and the 2018 -> 2019 jump come from the data.
function renderEducationLimits() {
  const when = (year) => (lang === "tr" ? trLocative(year) : year);
  const [y1, y2] = E.share_years;
  const [a, b] = E.unknown_share["25+"].map((v) => formatPercent(v / 100, lang, 1));
  const one = (v) => formatNumber(v, lang, 1);
  const at = (year) => E.years.indexOf(year);
  const jumpers = JUMP.plates.map((plate) => E.provinces.find((p) => p.plate === plate));
  const jumps = jumpers.map((p) => Math.round((p.mean[at(JUMP.to)] - p.mean[at(JUMP.from)]) * 10) / 10);
  const names = jumpers.map((p) => p.name);
  const joined = `${names.slice(0, -1).join(", ")} ${lang === "tr" ? "ve" : "and"} ${names[names.length - 1]}`;
  $("edu-limits").innerHTML = markdown([
    t(lang, "m_lim_live"),
    t(lang, "m_lim_unknown", { y1: when(y1), y2: when(y2), a, b }),
    t(lang, "m_lim_jump", {
      names: joined, from: JUMP.from, to: JUMP.to, min: one(Math.min(...jumps)), max: one(Math.max(...jumps)),
    }),
    t(lang, "m_lim_cause"),
  ].map((text) => `- ${text}`).join("\n"));
}

async function main() {
  const [provinces, conv, texts, education, work, health, site] = await Promise.all([
    fetchJSON("data/provinces.json"), fetchJSON("data/convergence.json"), fetchJSON("data/texts.json"),
    fetchJSON("data/education.json"), fetchJSON("data/work.json"), fetchJSON("data/health.json"), fetchJSON("data/site.json"),
  ]);
  P = provinces;
  C = conv;
  E = education;
  W = work;
  H = health;
  S = site;
  addTexts(texts);
  lang = langFromURL();
  render();
}

main().catch((error) => {
  console.error(error);
  document.querySelector(".content").insertAdjacentHTML("afterbegin",
    `<p role="alert">Veri yüklenemedi / Could not load the data: ${escapeHtml(error.message)}</p>`);
});
