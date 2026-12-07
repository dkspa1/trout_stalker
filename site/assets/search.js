// Homepage water search: type a lake, pond, river or town and see when it was last
// stocked, with an Alert me button on each result (handled by picks.js).
// Data is the same /<state>/waters.json the report table uses, loaded on first use.
(function () {
  var script = document.currentScript;
  var input = document.getElementById("home-q");
  var out = document.getElementById("home-results");
  if (!input || !out) return;
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var fmt = function (d) { return MONTHS[+d.slice(5, 7) - 1] + " " + (+d.slice(8)) + ", " + d.slice(0, 4); };
  var num = function (n) { return n.toLocaleString("en-US"); };
  var norm = function (s) { return String(s).toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/[^a-z0-9 ]+/g, " ").replace(/\s+/g, " ").trim(); };
  var MAX = 8, D = null, loading = null, rows = [];
  var state = document.body.dataset.state || "maine";

  function load() {
    if (!loading) loading = fetch(script.dataset.src).then(function (r) { return r.json(); }).then(function (d) {
      D = d;
      rows = d.waters.map(function (w) {
        var last = w[7].reduce(function (a, e) { return !a || e[1] > a[1] ? e : a; }, null);
        var fish = w[7].reduce(function (a, e) { return a + e[2]; }, 0);
        return { w: w, name: norm(w[0]), town: norm(w[9] || w[1]), last: last, fish: fish };
      });
    });
    return loading;
  }

  function score(r, q) {
    // Lower is better: name starts with it, a word in the name starts with it, town, then anywhere.
    if (r.name.indexOf(q) === 0) return 0;
    if (r.name.indexOf(" " + q) >= 0) return 1;
    if (r.town.indexOf(q) === 0 || r.town.indexOf(" " + q) >= 0) return 2;
    if (r.name.indexOf(q) >= 0 || r.town.indexOf(q) >= 0) return 3;
    return -1;
  }

  function render() {
    var raw = input.value, q = norm(raw);
    if (!q) { out.hidden = true; out.innerHTML = ""; return; }
    if (!D) { load().then(render); return; }
    var hits = [];
    rows.forEach(function (r) { var s = score(r, q); if (s >= 0) hits.push({ r: r, s: s }); });
    // Ties: bigger, better-known waters (more fish over the two seasons) first.
    hits.sort(function (a, b) { return a.s - b.s || b.r.fish - a.r.fish; });
    var alertsOpen = document.body.dataset.alerts === "open", html = "";
    if (!hits.length) {
      html = '<p class="muted hs-empty">No stocked water matches “' + esc(raw.trim()) + '”. Try the town name, or <a href="/' + state + '/">browse the full report</a>.</p>';
    } else {
      html = '<ul class="hs-list">' + hits.slice(0, MAX).map(function (h) {
        var w = h.r.w, e = h.r.last, slug = w[5].split("/").filter(Boolean).pop();
        var sp = D.species[e[0]];
        return '<li class="hs-row"><a class="hs-main" href="' + w[5] + '"><span class="hs-name">' + esc(w[0]) + "</span>" +
          '<span class="hs-where">' + esc(w[1]) + ", " + esc(w[2]) + " County</span>" +
          '<span class="hs-last"><span class="dot" style="background:' + sp[1] + '"></span>Last stocked ' + fmt(e[1]) + " · " + num(e[2]) + " " + esc(sp[0].toLowerCase()) + (e[5] ? " in " + esc(e[5]) : "") + "</span></a>" +
          (alertsOpen
            ? '<button type="button" class="alert-btn pick" data-s="' + esc(slug) + '" data-n="' + esc(w[0]) + '" data-k="' + esc(w[3]) + '"><span class="box" aria-hidden="true"></span><span class="lbl">Alert me</span></button>'
            : '<a class="alert-btn" href="' + w[5] + '#alert">Alert me</a>') + "</li>";
      }).join("") + "</ul>";
      if (hits.length > MAX) html += '<p class="hs-more"><a href="/' + state + "/?q=" + encodeURIComponent(raw.trim()) + '#table">See all ' + hits.length + " matches in the full report</a></p>";
    }
    out.innerHTML = html;
    out.hidden = false;
    if (window.SRPicks) window.SRPicks.sync();
  }

  input.addEventListener("focus", load, { once: true });
  input.addEventListener("input", render);
  input.form && input.form.addEventListener("submit", function (e) {
    e.preventDefault();  // Enter opens the top result
    var first = out.querySelector(".hs-main");
    if (first) window.location.href = first.getAttribute("href");
  });
  if (input.value) render();  // browser restored the text after Back
})();
