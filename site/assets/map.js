// Statewide pin map. Recency is shown by SHADE only (hues belong to species).
(function () {
  var script = document.currentScript;
  var $ = function (id) { return document.getElementById(id); };
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  var fmt = function (d) { return MONTHS[+d.slice(5, 7) - 1] + " " + (+d.slice(8)) + ", " + d.slice(0, 4); };
  var num = function (n) { return n.toLocaleString("en-US"); };
  var D, S = { species: -1, county: "", sel: -1 }, pinEls = [];

  function draw() {
    var map = $("map"), frag = document.createDocumentFragment();
    D.pins.forEach(function (p, i) {
      // p = [name, town, county, x%, y%, cat, date, qty, sp, size, fish, n, [species], acres, path]
      var b = document.createElement("button");
      b.type = "button"; b.className = "pin";
      b.style.left = p[3] + "%"; b.style.top = p[4] + "%";
      b.setAttribute("aria-label", p[0] + ", " + p[1] + ": last stocked " + fmt(p[6]));
      b.addEventListener("click", function () { S.sel = i; update(); });
      pinEls.push(b); frag.appendChild(b);
    });
    D.counties.forEach(function (c) {
      var b = document.createElement("button");
      b.type = "button"; b.className = "county-label"; b.textContent = c[0];
      b.style.left = c[1] + "%"; b.style.top = c[2] + "%";
      b.addEventListener("click", function () { S.county = S.county === c[0] ? "" : c[0]; update(); });
      frag.appendChild(b);
    });
    map.appendChild(frag);
    $("map-species").innerHTML = '<button class="pill" type="button" data-sp="-1"><span class="dot" style="background:#CFCBC0"></span>All species</button>' +
      D.species.map(function (s, i) { return '<button class="pill" type="button" data-sp="' + i + '"><span class="dot" style="background:' + s[1] + '"></span>' + s[0] + "</button>"; }).join("");
    $("map-species").addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { S.species = +b.dataset.sp; update(); } });
    $("latest").addEventListener("click", function (e) { var a = e.target.closest("[data-i]"); if (a) { e.preventDefault(); S.sel = +a.dataset.i; update(); } });
  }

  function update() {
    var counts = [0, 0, 0], visible = [];
    D.pins.forEach(function (p, i) {
      var show = S.species < 0 || p[12].indexOf(S.species) >= 0, el = pinEls[i], on = i === S.sel, c = D.cats[p[5]];
      el.hidden = !show;
      if (!show) return;
      visible.push(i); counts[p[5]]++;
      var dim = S.county && p[2] !== S.county;
      var size = on ? 16 : (p[5] === 0 ? 9 : 7);
      el.style.width = el.style.height = size + "px";
      el.style.background = c[1];
      el.style.border = on ? "3px solid #FFFFFF" : "1px solid " + c[2];
      el.style.boxShadow = on ? "0 0 0 2px #16201B" : "none";
      el.style.opacity = on ? 1 : (dim ? 0.18 : 0.85);
      el.style.zIndex = on ? 5 : (p[5] === 0 ? 3 : 2);
      el.setAttribute("aria-pressed", on);
    });
    document.querySelectorAll(".county-label").forEach(function (b) { b.setAttribute("aria-pressed", b.textContent === S.county); });
    document.querySelectorAll("#map-species button").forEach(function (b) { b.setAttribute("aria-pressed", +b.dataset.sp === S.species); });
    $("legend").innerHTML = D.cats.map(function (c, i) {
      return '<div class="legend-row"><span><span class="swatch" style="background:' + c[1] + ";border-color:" + (c[2] === "#FFFFFF" ? c[1] : c[2]) + '"></span>' + esc(c[0]) + '</span><span class="faint num">' + num(counts[i]) + "</span></div>";
    }).join("");
    var latest = visible.slice().sort(function (a, b) { return D.pins[a][6] < D.pins[b][6] ? 1 : -1; }).slice(0, 6);
    $("latest").innerHTML = latest.map(function (i) {
      var p = D.pins[i];
      return '<a href="' + p[14] + '" data-i="' + i + '"><span><span class="water-link" style="color:var(--green)">' + esc(p[0]) + '</span><span class="sub">' + esc(p[1]) + '</span></span><span class="num">' + fmt(p[6]).replace(/, \d{4}$/, "") + "</span></a>";
    }).join("");
    var p = D.pins[S.sel], box = $("pick");
    if (p && !pinEls[S.sel].hidden) {
      var c = D.cats[p[5]];
      box.hidden = false;
      box.innerHTML = '<span class="sp" style="font-size:13px;font-weight:600;color:var(--muted)"><span class="swatch" style="background:' + c[1] + ";border-color:" + (c[2] === "#FFFFFF" ? c[1] : c[2]) + '"></span>' + esc(c[0]) + "</span>" +
        '<h2 style="margin:8px 0 4px">' + esc(p[0]) + '</h2><p class="muted" style="margin:0">' + esc(p[1]) + " · " + esc(p[2]) + " County" + (p[13] ? " · " + num(p[13]) + " acres" : "") + "</p>" +
        '<p style="margin:12px 0 0;padding-top:12px;border-top:1px solid var(--line-2)"><span class="faint">Last stocked</span> <strong>' + fmt(p[6]) + "</strong><br>" + num(p[7]) + " " + D.species[p[8]][0].toLowerCase() + ", " + p[9] + ' in<br><span class="muted">' + num(p[10]) + " fish in " + p[11] + (p[11] === 1 ? " stocking" : " stockings") + " since " + D.since + "</span></p>" +
        '<p style="margin:14px 0 0;display:flex;flex-wrap:wrap;gap:8px"><a class="btn btn-primary" href="' + p[14] + '">View lake page</a>' + (document.body.dataset.alerts === "open"
          ? '<button type="button" class="alert-btn pick" style="min-height:44px" data-s="' + p[14].split("/").filter(Boolean).pop() + '" data-n="' + esc(p[0]) + '" data-k="lake"><span class="box" aria-hidden="true"></span><span class="lbl">Alert me</span></button>'
          : '<a class="btn btn-secondary" href="' + p[14] + '#alert">Alert me</a>') + "</p>";
      if (window.SRPicks) window.SRPicks.sync();
    } else { box.hidden = true; }
    var sp = S.species < 0 ? "" : " with " + D.species[S.species][0].toLowerCase();
    $("map-summary").textContent = num(visible.length) + " lakes and ponds stocked since " + D.since + sp + "." + (S.county ? " Highlighting " + S.county + " County; click its name again to clear." : " Click a pin for details, or a county name to highlight it.");
  }

  fetch(script.dataset.src).then(function (r) { return r.json(); }).then(function (d) {
    D = d; draw();
    S.sel = D.pins.reduce(function (best, p, i) { return best < 0 || p[6] > D.pins[best][6] ? i : best; }, -1);
    update();
  });
})();
