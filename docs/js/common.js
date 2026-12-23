// Shared by every page: texts, number format, language switch, page links.

import { TEXTS } from "./texts.js";

export const LANGS = ["tr", "en"];

export function t(lang, key, values = {}) {
  const text = TEXTS[lang][key];
  if (text === undefined) throw new Error(`missing text: ${lang}.${key}`);
  return text.replace(/\{(\w+)\}/g, (_, name) => values[name]);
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
export function applyShell(lang, years, onLang) {
  document.documentElement.lang = lang;
  for (const el of document.querySelectorAll("[data-t]")) el.textContent = t(lang, el.dataset.t);
  for (const el of document.querySelectorAll("[data-t-aria]")) el.setAttribute("aria-label", t(lang, el.dataset.tAria));
  for (const el of document.querySelectorAll("[data-source]")) {
    el.textContent = t(lang, "source", { first: years[0], last: years[years.length - 1] });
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
