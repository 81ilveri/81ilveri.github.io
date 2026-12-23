// Shared by every page: texts, number format, language switch, page links.

import { TEXTS } from "./texts.js";

export const LANGS = ["tr", "en"];

// Work topic, map colours: used by the map and described on the data and method page.
// Women and men share one scale in steps of RATE_STEP points: below HALF pink, HALF or more
// mint. The gap between men and women is coloured in steps of GAP_STEP points.
export const WORK_SCALE = { RATE_STEP: 10, GAP_STEP: 5, HALF: 50 };

export function t(lang, key, values = {}) {
  const text = TEXTS[lang][key];
  if (text === undefined) throw new Error(`missing text: ${lang}.${key}`);
  // as in src/i18n.py: "p = < 0,001" reads oddly, write "p < 0,001"
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name]).replace("p = <", "p <");
}

// Add the texts of src/i18n.py (docs/data/texts.json). Texts of the site itself win
// where both have the same key.
export function addTexts(more) {
  for (const lang of LANGS) TEXTS[lang] = { ...more[lang], ...TEXTS[lang] };
}

// The i18n texts use a little Markdown: **bold** and "- " list lines.
export function markdown(text) {
  const inline = (s) => escapeHtml(s).replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
  const lines = text.split("\n");
  if (lines.every((l) => l.startsWith("- "))) {
    return `<ul>${lines.map((l) => `<li>${inline(l.slice(2))}</li>`).join("")}</ul>`;
  }
  return lines.map(inline).join("<br>");
}

// 1142649 -> "1.142.649" (tr) / "1,142,649" (en); 4.32 with 1 decimal -> "4,3" / "4.3".
// Written by hand rather than with Intl, so the result is the same in every browser.
export function formatNumber(value, lang, decimals = 0) {
  const [whole, fraction] = Math.abs(value).toFixed(decimals).split(".");
  const group = lang === "tr" ? "." : ",";
  const point = lang === "tr" ? "," : ".";
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, group);
  return (value < 0 ? "-" : "") + grouped + (fraction ? point + fraction : "");
}

// Same rules as src/i18n.py: Turkish writes the % sign first (-%0,16), English after (-0.16%).
export function formatPercent(value, lang, decimals = 1) {
  const number = formatNumber(Math.abs(value) * 100, lang, decimals);
  const sign = value < 0 ? "-" : "";
  // U+2060 (word joiner) keeps "-%27,4" on one line: browsers may break after a hyphen
  return lang === "tr" ? `${sign}${sign ? "\u2060" : ""}%${number}` : `${sign}${number}%`;
}

export function formatInterval(low, high, lang, decimals = 4) {
  const sep = lang === "tr" ? "; " : ", ";
  return `[${formatNumber(low, lang, decimals)}${sep}${formatNumber(high, lang, decimals)}]`;
}

export function formatPValue(p, lang) {
  return p < 0.001 ? `< ${formatNumber(0.001, lang, 3)}` : formatNumber(p, lang, 3);
}

// Turkish locative suffix by vowel harmony and the last sound:
// "Muğla" -> "Muğla’da", "Kırıkkale" -> "Kırıkkale’de", 2011 -> "2011’de", 2025 -> "2025’te".
const ONES = ["", "bir", "iki", "üç", "dört", "beş", "altı", "yedi", "sekiz", "dokuz"];
const TENS = ["", "on", "yirmi", "otuz", "kırk", "elli", "altmış", "yetmiş", "seksen", "doksan"];

function locativeSuffix(word) {
  const lower = word.toLocaleLowerCase("tr");
  const lastVowel = [...lower].reverse().find((c) => "aıoueiöü".includes(c));
  const back = "aıou".includes(lastVowel);
  const hard = "fstkçşhp".includes(lower.at(-1));
  return (hard ? "t" : "d") + (back ? "a" : "e");
}

export function trLocative(nameOrNumber) {
  let word = String(nameOrNumber);
  if (typeof nameOrNumber === "number") {
    // the suffix follows the last word of the number as it is read aloud
    const n = nameOrNumber;
    word = n % 10 ? ONES[n % 10] : n % 100 ? TENS[(n % 100) / 10] : n % 1000 ? "yüz" : "bin";
  }
  return `${nameOrNumber}’${locativeSuffix(word)}`;
}

export function escapeHtml(text) {
  return String(text).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
}

export async function fetchJSON(path) {
  const response = await fetch(path);
  if (!response.ok) throw new Error(`${path}: ${response.status}`);
  return response.json();
}

export function langFromURL() {
  const lang = new URLSearchParams(location.search).get("lang");
  return LANGS.includes(lang) ? lang : "tr";
}

// Fill every element marked data-t / data-t-aria, set the page language, and point
// the page links and the TR/EN links at the right URLs. onLang(lang) runs when the
// visitor switches language (the page re-renders itself, no reload).
// site: data/site.json (the years each source covers), for the source line in the menu.
export function applyShell(lang, years, onLang, sourceKey = "source", site = null) {
  document.documentElement.lang = lang;
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(lang, el.dataset.t);
  for (const el of document.querySelectorAll("[data-t-aria]")) el.setAttribute("aria-label", t(lang, el.dataset.tAria));
  for (const el of document.querySelectorAll("[data-source]")) {
    el.textContent = t(lang, sourceKey, { first: years[0], last: years[years.length - 1] });
  }
  for (const el of document.querySelectorAll("[data-source-site]")) {
    if (!site) throw new Error("applyShell: data/site.json is needed for the source line");
    const [g1, g2] = site.gdp_years;
    const [e1, e2] = site.edu_years;
    const [w1, w2] = site.work_years;
    const [h1, h2] = site.health_years;
    el.textContent = t(lang, "source_site", { g1, g2, e1, e2, w1, w2, h1, h2 });
  }
  for (const a of document.querySelectorAll("a[data-page]")) {
    a.href = `${a.dataset.page}?lang=${lang}`;
  }
  for (const a of document.querySelectorAll("a[data-lang]")) {
    const url = new URL(location.href);
    url.searchParams.set("lang", a.dataset.lang);
    a.href = url.search;
    if (a.dataset.lang === lang) a.setAttribute("aria-current", "true");
    else a.removeAttribute("aria-current");
    a.onclick = (event) => {
      event.preventDefault();
      if (a.dataset.lang !== lang) onLang(a.dataset.lang);
    };
  }
}
