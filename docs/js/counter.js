// Visitor counter: GoatCounter (no cookies). Loaded on its own, so nothing on the page
// depends on it: if it is blocked or fails, the site works as usual.
// - counts each page once per load; later changes of the address (province, year,
//   topic) use history.replaceState, which GoatCounter does not count
// - sends the path only (e.g. /index.html), never the ?... part (see below)
// - not loaded at all on this computer (localhost) or from a file
(function () {
  var ENDPOINT = "https://81il.goatcounter.com/count";
  var SCRIPT = "https://gc.zgo.at/count.js";
  var local = /(localhost$|^127\.|^10\.|^172\.(1[6-9]|2[0-9]|3[0-1])\.|^192\.168\.|^0\.0\.0\.0$|^\[::1\]$)/;
  if (location.protocol !== "https:" && location.protocol !== "http:") return;
  if (local.test(location.hostname)) return;

  // count.js would also send the query string in a field of its own ("q"): we count
  // ourselves (no_onload) and empty that field, so only the path leaves the browser.
  window.goatcounter = { no_onload: true, path: function () { return location.pathname; } };
  var script = document.createElement("script");
  script.onload = function () {
    var gc = window.goatcounter;
    if (!gc || typeof gc.get_data !== "function" || typeof gc.count !== "function") return;
    var getData = gc.get_data;
    gc.get_data = function (vars) {
      var data = getData(vars);
      data.q = "";
      return data;
    };
    // as count.js does: count once, when the page is (or first becomes) visible
    if (document.visibilityState === "visible") return gc.count();
    document.addEventListener("visibilitychange", function once() {
      if (document.visibilityState !== "visible") return;
      document.removeEventListener("visibilitychange", once);
      gc.count();
    });
  };
  script.async = true;
  script.src = SCRIPT;
  script.setAttribute("data-goatcounter", ENDPOINT);
  document.head.appendChild(script);
})();
