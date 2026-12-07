// "My alerts" picker: choose several waters, sign up once.
// Water picks live in this browser (localStorage) until the form is submitted, so a reader can
// collect waters across pages. Each water -> tag water:<slug>.
// Friday county email (scraper/county_digest.py): counties are never ticked by default and are NOT
// carried to other pages, so a county only gets signed up for on the page where the reader chose it.
// Each county -> tag county:<county>[:lakes|:rivers].
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  // Drop any county saved by an earlier version of this script: counties are page-only now.
  var picks = load().filter(function (p) { return p && p.s && p.s.indexOf("county:") !== 0; });
  save(picks);
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };
  var plural = function (n, one, many) { return n + " " + (n === 1 ? one : many); };

  // Small line icons in the sign-up box: lake (big outline with a ripple), pond (the same
  // shape, smaller), river (two banks bending), county (a map boundary with a town dot). Ink only: colour is reserved for species.
  var ICONS = {
    lake: '<path d="M2.6 8.4C2 4.9 5.2 2.3 8.9 2.8c2.1-.3 3.4.8 5.2.6 2.5-.3 4.3 1.7 3.9 4.2-.3 2.1.9 3.5-.9 4.9-1.9 1.5-4.6.5-6.9 1.2-2.7.7-5.6.6-6.9-1.6-.6-1-1.5-2.2-1.7-3.7z"/><path d="M7 8.4c1-.8 2-.8 3 0s2 .8 3 0"/>',
    pond: '<path d="M5.2 9.2c-.3-2.2 1.6-3.8 3.9-3.5 1.3-.2 2.1.5 3.3.4 1.6-.2 2.7 1.1 2.4 2.6-.2 1.3.5 2.2-.6 3.1-1.2.9-2.9.3-4.3.7-1.7.4-3.5.4-4.3-1-.4-.6-.9-1.4-1-2.3z"/>',
    river: '<path d="M2 2.5c4.5 0 5 4.5 8 4.5s3.5 4.5 8 4.5"/><path d="M2 6c4.5 0 5 4.5 8 4.5s3.5 4.5 8 4.5"/>',
    county: '<path d="M3.5 4.2 7.5 2.5l3 1.6 3.6-1.2 2.9 2.4-1.2 3.6 1.7 3-3.6 2-3.8-1.1-3.6 1.6-2.6-2.4 1-3.3z"/><circle cx="10" cy="8.4" r="1.3" class="fill"/>'
  };
  var icon = function (t) { return '<svg class="wicon" viewBox="0 0 20 16" aria-hidden="true">' + ICONS[t] + "</svg>"; };
  function wtype(p) {  // p: {n: name, k: "river" | "lake" | ""}
    if (p.k === "river" || (!p.k && /\b(River|Stream|Brook|Canal|Outlet|Thoroughfare)\b/i.test(p.n))) return "river";
    return /\b(Ponds?|Bog|Pd|Pool)\b/i.test(p.n) ? "pond" : "lake";
  }

  // On a water's own page that water is included by default, for this page only: it isn't saved
  // to the list that follows the reader around, so browsing lake pages doesn't fill their list.
  var ownBtn = form && form.querySelector("button.pick"), ownOn = !!ownBtn;
  function list() {  // the waters the form will sign up for
    var l = picks.slice();
    if (ownOn && ownBtn && !has(ownBtn.dataset.s)) l.unshift({ s: ownBtn.dataset.s, n: ownBtn.dataset.n, k: ownBtn.dataset.k || "" });
    return l;
  }

  // Counties on this page: [{s: "county:oxford", n: "Oxford County", k: "", on: bool, toggle: bool}]
  var cp = form && form.querySelector(".county-pick"), cpd = cp ? cp.dataset : {};
  var cToggle = cp && cp.querySelector("button.cpick");
  var counties = cToggle ? [{ s: cToggle.dataset.c, n: cToggle.dataset.n, k: "", on: false, toggle: true }] : [];
  var activeC = function () { return counties.filter(function (c) { return c.on; }); };
  var findC = function (s) { return counties.filter(function (c) { return c.s === s; })[0]; };

  function kindSelect(c) {
    var opt = function (v, t) { return '<option value="' + v + '"' + (c.k === v ? " selected" : "") + ">" + esc(t) + "</option>"; };
    return '<label class="sr-only" for="k-' + esc(c.s) + '">' + esc(cpd.which || "Which waters") + " in " + esc(c.n) + "</label>" +
      '<select id="k-' + esc(c.s) + '" data-kind="' + esc(c.s) + '">' +
      opt("", cpd.all || "All waters") + opt("lakes", cpd.lakes || "Lakes and ponds") + opt("rivers", cpd.rivers || "Rivers and streams") + "</select>";
  }

  function renderForm() {
    if (!form) return;
    var l = list();
    var ownS = ownBtn && ownBtn.dataset.s;
    form.querySelector(".chips").innerHTML = l.filter(function (p) { return p.s !== ownS; }).map(function (p) {
      return '<span class="chip">' + icon(wtype(p)) + esc(p.n) + '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button></span>';
    }).join("");
    if (cp) {
      if (cToggle) {
        var on = counties[0].on;
        cToggle.setAttribute("aria-pressed", on);
      }
      // A ticked county shows "Which waters"; an added one is a chip with the same choice and a ×.
      cp.querySelector(".cp-chips").innerHTML = activeC().map(function (c) {
        if (c.toggle) return '<div class="cp-kind"><span aria-hidden="true">' + esc(cpd.which || "Which waters") + ":</span>" + kindSelect(c) + "</div>";
        return '<span class="chip chip-county">' + icon("county") + '<span>' + esc((cpd.chip || "{county}, every Friday").replace("{county}", c.n)) + "</span>" + kindSelect(c) +
          '<button type="button" data-rm-c="' + esc(c.s) + '" aria-label="Remove ' + esc(c.n) + '">×</button></span>';
      }).join("");
    }
    renderTags();
  }

  function renderTags() {  // hidden tag inputs + the submit button's wording
    var l = list(), cs = activeC(), btn = form.querySelector("button[type=submit]");
    form.querySelector(".tags").innerHTML = l.map(function (p) { return "water:" + p.s; })
      .concat(cs.map(function (c) { return c.s + (c.k ? ":" + c.k : ""); }))
      .map(function (t) { return '<input type="hidden" name="tag" value="' + esc(t) + '">'; }).join("");
    var empty = form.querySelector(".empty");
    if (empty) empty.hidden = l.length > 0;
    var w = l.length, c = cs.length;
    btn.disabled = !(w || c);
    btn.textContent = !(w || c) ? (cp ? "Pick a water or county first" : "Pick a water above first")
      : !c ? (w > 1 ? "Alert me for " + w + " waters" : "Alert me")
      : !w ? (c > 1 ? "Sign me up for " + c + " counties" : "Sign me up")
      : "Sign me up for " + plural(w, "water", "waters") + " and " + plural(c, "county", "counties");
  }

  function renderButtons() {
    document.querySelectorAll("button.pick").forEach(function (b) {
      var on = has(b.dataset.s) || (b === ownBtn && ownOn);
      b.setAttribute("aria-pressed", on);
      // The accessible name starts with the visible words ("Alert me: Bog Lake"), so voice control
      // ("click Alert me") and screen readers agree; aria-pressed says whether it's on.
      b.innerHTML = '<span class="box" aria-hidden="true"></span>' + (b === ownBtn ? icon(wtype({ n: b.dataset.n, k: b.dataset.k || "" })) : "") + '<span class="lbl">' + esc(on ? (b.dataset.on || "Added") : (b.dataset.off || "Alert me")) + '</span><span class="sr-only">: ' + esc(b.dataset.n) + "</span>";
      b.removeAttribute("aria-label");
    });
  }

  var bar = document.createElement("a");
  bar.className = "pick-bar"; bar.hidden = true; bar.setAttribute("aria-label", "Go to the alert sign-up");
  document.body.appendChild(bar);
  function boxOnScreen() {
    if (!box) return false;
    var r = box.getBoundingClientRect();
    return r.bottom > 0 && r.top < window.innerHeight;
  }
  function renderBar() {
    var n = picks.length, boxVisible = boxOnScreen();
    bar.href = box ? "#alert" : "/" + (document.body.dataset.state || "maine") + "/#alert";
    bar.innerHTML = '<span><strong>' + n + (n === 1 ? " water" : " waters") + "</strong> picked for alerts</span><span>Enter your email →</span>";
    bar.hidden = !n || boxVisible || mode !== "open";
  }
  var ticking = false;
  window.addEventListener("scroll", function () {
    if (ticking) return; ticking = true;
    requestAnimationFrame(function () { ticking = false; renderBar(); });
  }, { passive: true });

  function all() { renderForm(); renderButtons(); renderBar(); }

  document.addEventListener("click", function (e) {
    var ct = e.target.closest("button.cpick");
    if (ct && cp) {
      counties[0].on = !counties[0].on;
      renderForm(); return;
    }
    var add = e.target.closest("button.cp-add");
    if (add && cp) {
      var sel = cp.querySelector("#cp-county"), v = sel && sel.value;
      if (!v) { if (sel) sel.focus(); return; }
      var c = findC(v);
      if (c) c.on = true;
      else counties.push({ s: v, n: sel.options[sel.selectedIndex].text, k: "", on: true, toggle: false });
      sel.value = "";
      renderForm(); return;
    }
    var rmc = e.target.closest("button[data-rm-c]");
    if (rmc) {
      var x = findC(rmc.dataset.rmC);
      if (x) x.on = false;
      renderForm(); return;
    }
    var b = e.target.closest("button.pick");
    if (b && b === ownBtn) {
      ownOn = !(ownOn || has(b.dataset.s));
      picks = picks.filter(function (p) { return p.s !== b.dataset.s; });
      save(picks); all(); return;
    }
    if (b) {
      if (has(b.dataset.s)) picks = picks.filter(function (p) { return p.s !== b.dataset.s; });
      else picks.push({ s: b.dataset.s, n: b.dataset.n, k: b.dataset.k || "" });
      save(picks); all(); return;
    }
    var rm = e.target.closest("button[data-rm]");
    if (rm) {
      var s = rm.dataset.rm;
      picks = picks.filter(function (p) { return p.s !== s; });
      save(picks); all();
    }
  });
  document.addEventListener("change", function (e) {  // a county's "which waters" choice
    var c = e.target.dataset && e.target.dataset.kind && findC(e.target.dataset.kind);
    if (!c) return;
    c.k = e.target.value;
    renderTags();
  });
  if (form) form.addEventListener("submit", function () {
    picks = []; save(picks);
    setTimeout(function () {  // after the browser has sent the form (it opens in a new tab)
      counties.forEach(function (c) { c.on = false; c.k = ""; });
      all();
      var email = form.querySelector("input[type=email]");
      var done = form.querySelector(".sent") || document.createElement("p");
      done.className = "note sent"; done.setAttribute("role", "status");
      done.textContent = "Almost done: check " + (email.value || "your inbox") + " and click the confirm link from Buttondown.";
      form.appendChild(done); email.value = "";
    }, 0);
  });

  if (cToggle) cToggle.querySelector(".box").insertAdjacentHTML("afterend", icon("county"));
  window.SRPicks = { sync: renderButtons };
  all();
})();
