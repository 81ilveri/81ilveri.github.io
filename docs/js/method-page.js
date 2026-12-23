// Data and method page. Texts come from texts.js and src/i18n.py (data/texts.json);
// the few figures shown (years, gaps, the Kırıkkale example) come from the data files.

import { addTexts, applyShell, escapeHtml, fetchJSON, formatNumber, formatPercent, langFromURL, markdown, t } from "./common.js";

const $ = (id) => document.getElementById(id);
const EXAMPLE = { plate: "71", from: 2023, to: 2025 };   // Kırıkkale: real index 2023 -> 2025

let P, C, lang;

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
  });
  document.title = t(lang, "title_method");
  const span = { first: P.years[0], last: P.years[P.years.length - 1] };
  list("sources", ["m_src_gdp", "m_src_total", "m_src_index", "m_src_map", "m_src_raw"], span);
  list("definitions", ["m_def_pc", "m_def_index", "m_def_pop", "m_def_real", "m_def_dots"]);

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

async function main() {
  const [provinces, conv, texts] = await Promise.all([
    fetchJSON("data/provinces.json"), fetchJSON("data/convergence.json"), fetchJSON("data/texts.json"),
  ]);
  P = provinces;
  C = conv;
  addTexts(texts);
  lang = langFromURL();
  render();
}

main().catch((error) => {
  console.error(error);
  document.querySelector(".content").insertAdjacentHTML("afterbegin",
    `<p role="alert">Veri yüklenemedi / Could not load the data: ${escapeHtml(error.message)}</p>`);
});
