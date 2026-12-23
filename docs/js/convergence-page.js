// Convergence page: same content and findings as views/convergence_view.py (Streamlit).
// Numbers come from data/convergence.json, wording from src/i18n.py (data/texts.json).
// The sentences that describe results are picked with the same rules as the Python page.

import {
  addTexts, applyShell, escapeHtml, fetchJSON, formatInterval, formatNumber, formatPercent,
  formatPValue, langFromURL, markdown, t,
} from "./common.js";

const $ = (id) => document.getElementById(id);
const phone = matchMedia("(max-width: 799px)");
const SVG = "http://www.w3.org/2000/svg";

let C, years, state, site;

// --- State and URL -------------------------------------------------------------------

function readState() {
  const q = new URLSearchParams(location.search);
  const periods = C.series.nominal.beta.map(periodLabel);
  return {
    lang: langFromURL(),
    series: q.get("series") === "real" ? "real" : "nominal",
    period: periods.includes(q.get("period")) ? q.get("period") : periods[0],
  };
}

function set(changes) {
  Object.assign(state, changes);
  const q = new URLSearchParams({ lang: state.lang, series: state.series, period: state.period });
  history.replaceState(null, "", `?${q}`);
  render();
}

// --- Formatting (same helpers and decimals as the Python page) ------------------------

const periodLabel = (r) => `${r.start}–${r.end}`;
const num = (v, d = 4) => formatNumber(v, state.lang, d);
const pct = (v, d) => formatPercent(v, state.lang, d);
const pval = (p) => formatPValue(p, state.lang);
const tx = (key, values) => t(state.lang, key, values);

function table(id, name, columns, rows) {
  const wrap = $(id);
  wrap.setAttribute("aria-label", tx("table_scroll", { name }));
  wrap.innerHTML = `<table><thead><tr>${columns.map((c) => `<th scope="col">${escapeHtml(c)}</th>`).join("")}</tr></thead>`
    + `<tbody>${rows.map((r) => `<tr>${r.map((v, k) => (k === 0
      ? `<th scope="row">${escapeHtml(v)}</th>`
      // data-label: on phones each row is shown as a small card with "label: value" lines
      : `<td data-label="${escapeHtml(columns[k])}">${escapeHtml(v)}</td>`)).join("")}</tr>`).join("")}</tbody></table>`;
}

// --- Page ---------------------------------------------------------------------------------

function render() {
  applyShell(state.lang, years, (l) => set({ lang: l }), "source", site);
  document.title = tx("title_convergence");
  for (const b of document.querySelectorAll("[data-series]")) {
    b.setAttribute("aria-pressed", String(b.dataset.series === state.series));
  }
  renderBrief();
  renderToggles();
  const s = C.series[state.series];
  renderSigma(s.sigma);
  renderBeta(s.beta);
  renderNominalReal();
  renderMigration();
  renderPrice();
  $("notes").innerHTML = markdown(tx("notes"));
}

// "In short": three plain sentences, built from the real series. A sentence is shown only
// when the results behind it hold; without the first one the box is hidden.
function renderBrief() {
  const sigma = C.series.real.sigma;
  const full = C.series.real.beta[0];
  const pop = C.population[0];
  const first = sigma[0];
  const last = sigma[sigma.length - 1];
  const narrowed = last.sd_log < first.sd_log && full.beta < 0 && full.p < C.alpha;
  $("brief").hidden = !narrowed;
  if (!narrowed) return;
  const items = [
    tx("brief_gap", { start: first.year }),
    tx("brief_real", { start: first.year, end: last.year, drop: pct(1 - last.sd_log / first.sd_log, 0) }),
  ];
  if (pop.p < C.alpha && pop.beta_pop > 0 && pop.beta_pc < 0 && pop.part !== null) {
    items.push(tx("brief_population", { part: pct(pop.part, 0) }));
  }
  $("brief-list").innerHTML = items.map((x) => `<li>${escapeHtml(x)}</li>`).join("");
}

// Phones: detailed tables start closed behind a button (CSS hides the button on desktop).
function renderToggles() {
  for (const button of document.querySelectorAll(".table-toggle")) {
    const open = button.getAttribute("aria-expanded") === "true";
    button.textContent = tx(open ? "table_hide" : "table_show");
  }
}

function renderSigma(sigma) {
  const first = sigma[0];
  const last = sigma[sigma.length - 1];
  const summary = tx("sigma_summary", {
    start: first.year, end: last.year,
    sd_start: num(first.sd_log, 3), sd_end: num(last.sd_log, 3),
    change: pct(last.sd_log / first.sd_log - 1, 1),
    cv_start: num(first.cv, 3), cv_end: num(last.cv, 3),
  });
  $("sigma-summary").textContent = summary;
  sigmaChart(sigma, summary);
}

function renderBeta(results) {
  const tabs = $("periods");
  tabs.innerHTML = results.map((r) => {
    const label = periodLabel(r);
    return `<button type="button" data-period="${label}" aria-pressed="${label === state.period}">${label}</button>`;
  }).join("");
  const chosen = results.find((r) => periodLabel(r) === state.period);
  $("beta-x").textContent = tx(state.series === "nominal" ? "beta_x" : "beta_x_real", { year: chosen.start });
  betaChart(chosen);

  table("beta-table", tx("beta_table_heading"),
    ["col_period", "col_beta", "col_ci", "col_p", "col_r2", "col_lambda", "col_n"].map((k) => tx(k)),
    results.map((r) => [periodLabel(r), num(r.beta), formatInterval(r.ci_low, r.ci_high, state.lang),
      pval(r.p), num(r.r2, 2), pct(r.lambda, 2), String(r.n)]));
}

// Sentence for one period, chosen from significance and size of the two slopes
// (compare_reading in views/convergence_view.py).
function compareReading(nom, real) {
  const nomSig = nom.p < C.alpha && nom.beta < 0;
  const realSig = real.p < C.alpha && real.beta < 0;
  const values = { period: periodLabel(nom), nom: num(nom.beta), real: num(real.beta), p_nom: pval(nom.p), p_real: pval(real.p) };
  if (realSig && !nomSig) return tx("nr_reading_hidden", values);
  if (nomSig && !realSig) return tx("nr_reading_price_only", values);
  if (nomSig && realSig) {
    if (real.beta > nom.beta) return tx("nr_reading_weaker", { ...values, kept: pct(real.beta / nom.beta, 0) });
    return tx("nr_reading_stronger", values);
  }
  return tx("nr_reading_none", values);
}

function renderNominalReal() {
  const sn = C.series.nominal.sigma;
  const sr = C.series.real.sigma;
  const L = sn.length - 1;
  $("nr-sigma").textContent = tx("nr_sigma", {
    start: sn[0].year, end: sn[L].year,
    nom_start: num(sn[0].sd_log, 3), nom_end: num(sn[L].sd_log, 3), nom_change: pct(sn[L].sd_log / sn[0].sd_log - 1, 1),
    real_start: num(sr[0].sd_log, 3), real_end: num(sr[L].sd_log, 3), real_change: pct(sr[L].sd_log / sr[0].sd_log - 1, 1),
  });
  const nominal = C.series.nominal.beta;
  const real = C.series.real.beta;
  table("nr-table", tx("nr_heading"),
    ["col_period", "col_beta_nominal", "col_p_nominal", "col_beta_real", "col_p_real", "col_lambda_nominal", "col_lambda_real"].map((k) => tx(k)),
    nominal.map((n, k) => [periodLabel(n), num(n.beta), pval(n.p), num(real[k].beta), pval(real[k].p), pct(n.lambda, 2), pct(real[k].lambda, 2)]));
  // the sub-periods (all but the first, full period)
  $("nr-readings").innerHTML = nominal.slice(1).map((n, k) => `<p>${markdown(compareReading(n, real[k + 1]))}</p>`).join("");
  $("nr-caveats").innerHTML = markdown(tx("nr_caveats", { chain_gap: pct(C.gaps.chain, 2), pop_gap: pct(C.gaps.population, 3) }));
}

function renderMigration() {
  const checks = C.population;
  table("mig-table", tx("mig_heading"),
    ["col_period", "col_beta_pop", "col_p", "col_beta_gdp", "col_beta_pc", "col_migration"].map((k) => tx(k)),
    checks.map((c) => [periodLabel(c), num(c.beta_pop), pval(c.p), num(c.beta_gdp), num(c.beta_pc), c.part === null ? "" : pct(c.part, 0)]));
  const full = checks[0];
  const text = full.p < C.alpha && full.beta_pop > 0 && full.beta_pc < 0
    ? tx("mig_reading", { period: periodLabel(full), beta_pop: num(full.beta_pop), p: pval(full.p), part: pct(full.part, 0) })
    : tx("mig_reading_none", { period: periodLabel(full) });
  $("mig-reading").innerHTML = markdown(text);
}

function renderPrice() {
  const recent = (list) => list.find((r) => r.start === C.recent[0] && r.end === C.recent[1]);
  const nom = recent(C.series.nominal.beta);
  const real = recent(C.series.real.beta);
  const values = { period: periodLabel(nom), nom: num(nom.beta), real: num(real.beta), p_real: pval(real.p) };
  const realSig = real.p < C.alpha && real.beta < 0;
  let text;
  if (realSig && nom.beta < 0 && real.beta > nom.beta) {   // real slope less negative: weaker
    const kept = real.beta / nom.beta;
    text = tx("price_real_weaker", { ...values, kept: pct(kept, 0), price: pct(1 - kept, 0) });
  } else if (!realSig) {
    text = tx("price_real_none", values);
  } else {
    text = tx("price_real_stronger", values);
  }
  $("price-preliminary").innerHTML = markdown(tx("price_preliminary"));
  $("price-reading").textContent = text;
}

// --- Charts (plain SVG, drawn at the box's real width so text stays readable) ------------

function svgEl(name, attrs, text) {
  const el = document.createElementNS(SVG, name);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
}

function niceTicks(min, max, count) {
  const raw = (max - min) / count;
  const mag = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
  const ticks = [];
  for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) ticks.push(Math.round(v / step) * step);
  return { ticks, step };
}

function decimalsFor(step) {
  return Math.max(0, -Math.floor(Math.log10(step) + 1e-9));
}

// Frame shared by both charts: axes, grid and a hover tooltip for the nearest point.
function frame(box, height, margin) {
  const svg = box.querySelector("svg");
  svg.replaceChildren();
  const width = box.clientWidth;
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("width", width);
  svg.setAttribute("height", height);
  // centre the axis titles under the plot area, not under the whole box
  for (const title of box.querySelectorAll(".axis-x")) {
    title.style.paddingLeft = `${margin.l}px`;
    title.style.paddingRight = `${margin.r}px`;
  }
  return { svg, width, height, x0: margin.l, x1: width - margin.r, y0: height - margin.b, y1: margin.t };
}

function attachTip(box, points, html) {
  const svg = box.querySelector("svg");
  const tip = box.querySelector(".chart-tip");
  const show = (event) => {
    const rect = svg.getBoundingClientRect();
    const mx = event.clientX - rect.left;
    const my = event.clientY - rect.top;
    let best = null;
    let bestD = 28 ** 2;
    for (const p of points) {
      const d = (p.x - mx) ** 2 + (p.y - my) ** 2;
      if (d < bestD) [best, bestD] = [p, d];
    }
    if (!best) { tip.hidden = true; return; }
    tip.innerHTML = html(best);
    tip.hidden = false;
    // SVG elements have no offsetLeft/offsetTop, so measure both boxes instead
    const frame = box.getBoundingClientRect();
    const half = tip.offsetWidth / 2;
    const left = Math.min(Math.max(best.x + rect.left - frame.left, half + 4), box.clientWidth - half - 4);
    tip.style.left = `${left}px`;
    tip.style.top = `${best.y + rect.top - frame.top}px`;
  };
  svg.onpointermove = show;
  svg.onclick = show;
  svg.onpointerleave = (e) => { if (e.pointerType === "mouse") tip.hidden = true; };
}

function sigmaChart(sigma, summary) {
  const box = $("sigma-chart");
  const f = frame(box, phone.matches ? 260 : 340, { l: 44, r: 12, t: 12, b: 30 });
  f.svg.setAttribute("aria-label", summary);
  const first = sigma[0].year;
  const last = sigma[sigma.length - 1].year;
  const top = Math.max(...sigma.map((r) => Math.max(r.sd_log, r.cv))) * 1.1;
  const X = (year) => f.x0 + ((year - first + 0.5) / (last - first + 1)) * (f.x1 - f.x0);
  const Y = (v) => f.y0 - (v / top) * (f.y0 - f.y1);

  const { ticks, step } = niceTicks(0, top, 4);
  for (const v of ticks) {
    f.svg.append(svgEl("line", { x1: f.x0, x2: f.x1, y1: Y(v), y2: Y(v), class: "grid" }));
    f.svg.append(svgEl("text", { x: f.x0 - 8, y: Y(v) + 5, class: "tick", "text-anchor": "end" }, num(v, decimalsFor(step))));
  }
  const every = phone.matches ? 7 : 3;
  for (let y = first; y <= last; y += 1) {
    if ((y - first) % every === 0 || y === last) {
      f.svg.append(svgEl("text", { x: X(y), y: f.y0 + 22, class: "tick", "text-anchor": "middle" }, y));
    }
  }
  const points = [];
  for (const [key, cls] of [["sd_log", "deep"], ["cv", "lo"]]) {
    const pts = sigma.map((r) => [X(r.year), Y(r[key])]);
    f.svg.append(svgEl("polyline", { points: pts.map((p) => p.join(",")).join(" "), class: `series ${cls}` }));
    for (const [x, y] of pts) f.svg.append(svgEl("circle", { cx: x, cy: y, r: 3.5, class: `dot ${cls}` }));
  }
  for (const r of sigma) points.push({ x: X(r.year), y: Y(r.sd_log), r });
  for (const r of sigma) points.push({ x: X(r.year), y: Y(r.cv), r });
  attachTip(box, points, (p) => `<strong>${p.r.year}</strong><br>${escapeHtml(tx("sigma_sd_log"))}: ${num(p.r.sd_log, 3)}<br>${escapeHtml(tx("sigma_cv"))}: ${num(p.r.cv, 3)}`);
}

function betaChart(result) {
  const box = $("beta-chart");
  const f = frame(box, phone.matches ? 300 : 400, { l: 48, r: 12, t: 12, b: 30 });
  f.svg.setAttribute("aria-label", `${tx("beta_heading")} ${periodLabel(result)}: β = ${num(result.beta)}`);
  const pts = result.points;   // [name, start index, end index, growth]
  const lo = Math.min(...pts.map((p) => p[1])) * 0.9;
  const hi = Math.max(...pts.map((p) => p[1])) * 1.1;
  const gs = pts.map((p) => p[3] * 100);
  const pad = (Math.max(...gs) - Math.min(...gs)) * 0.08;
  const gmin = Math.min(...gs, 0) - pad;
  const gmax = Math.max(...gs, 0) + pad;
  const X = (v) => f.x0 + (Math.log(v / lo) / Math.log(hi / lo)) * (f.x1 - f.x0);
  const Y = (g) => f.y0 - ((g - gmin) / (gmax - gmin)) * (f.y0 - f.y1);

  const { ticks, step } = niceTicks(gmin, gmax, 5);
  for (const g of ticks) {
    f.svg.append(svgEl("line", { x1: f.x0, x2: f.x1, y1: Y(g), y2: Y(g), class: "grid" }));
    f.svg.append(svgEl("text", { x: f.x0 - 8, y: Y(g) + 5, class: "tick", "text-anchor": "end" }, num(g, decimalsFor(step))));
  }
  for (const v of [25, 50, 100, 200].filter((v) => v >= lo && v <= hi)) {
    f.svg.append(svgEl("text", { x: X(v), y: f.y0 + 22, class: "tick", "text-anchor": "middle" }, v));
  }
  // reference lines: national average (x = 100) and no relative growth (y = 0)
  if (lo < 100 && hi > 100) f.svg.append(svgEl("line", { x1: X(100), x2: X(100), y1: f.y1, y2: f.y0, class: "ref" }));
  f.svg.append(svgEl("line", { x1: f.x0, x2: f.x1, y1: Y(0), y2: Y(0), class: "ref" }));

  const r = phone.matches ? 4 : 5;
  const points = pts.map(([name, start, end, growth]) => ({ x: X(start), y: Y(growth * 100), name, start, end, growth }));
  for (const p of points) f.svg.append(svgEl("circle", { cx: p.x, cy: p.y, r, class: "pt" }));
  // fitted line: growth = a + beta * ln(index / 100)
  const fit = (v) => (result.intercept + result.beta * Math.log(v / 100)) * 100;
  const xs = [Math.min(...pts.map((p) => p[1])), Math.max(...pts.map((p) => p[1]))];
  f.svg.append(svgEl("line", { x1: X(xs[0]), y1: Y(fit(xs[0])), x2: X(xs[1]), y2: Y(fit(xs[1])), class: "fit" }));

  attachTip(box, points, (p) => `<strong>${escapeHtml(p.name)}</strong><br>`
    + `${escapeHtml(tx("beta_hover_start", { year: result.start }))}: ${num(p.start, 1)}<br>`
    + `${escapeHtml(tx("beta_hover_end", { year: result.end }))}: ${num(p.end, 1)}<br>`
    + `${escapeHtml(tx("beta_hover_growth"))}: ${pct(p.growth, 2)}`);
}

// --- Start ----------------------------------------------------------------------------------

async function main() {
  const [conv, texts, siteData] = await Promise.all([
    fetchJSON("data/convergence.json"), fetchJSON("data/texts.json"), fetchJSON("data/site.json"),
  ]);
  site = siteData;
  C = conv;
  years = C.series.nominal.sigma.map((r) => r.year);
  addTexts(texts);
  state = readState();

  for (const b of document.querySelectorAll("[data-series]")) {
    b.addEventListener("click", () => set({ series: b.dataset.series }));
  }
  for (const button of document.querySelectorAll(".table-toggle")) {
    button.addEventListener("click", () => {
      const open = button.getAttribute("aria-expanded") !== "true";
      button.setAttribute("aria-expanded", String(open));
      $(button.getAttribute("aria-controls")).classList.toggle("collapsed", !open);
      renderToggles();
    });
  }
  $("periods").addEventListener("click", (e) => {
    const b = e.target.closest("[data-period]");
    if (b) set({ period: b.dataset.period });
  });
  let resizing = 0;
  addEventListener("resize", () => {
    cancelAnimationFrame(resizing);
    resizing = requestAnimationFrame(render);
  });
  render();
}

main().catch((error) => {
  console.error(error);
  document.querySelector(".content").insertAdjacentHTML("afterbegin",
    `<p role="alert">Veri yüklenemedi / Could not load the data: ${escapeHtml(error.message)}</p>`);
});
