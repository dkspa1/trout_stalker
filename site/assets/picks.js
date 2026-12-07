// "My alerts" picker: choose several waters, sign up once.
// Water picks live in this browser (localStorage) until the form is submitted, so a reader can
// collect waters across pages. Each water -> tag water:<slug>.
// Friday county email (scraper/county_digest.py): counties are never ticked by default and are NOT
// carried to other pages, so a county only gets signed up for on the page where the reader chose it.
// Each county -> tag county:<county>[:lakes|:rivers].
// Social attribution: a link like ?src=fb-1207 is remembered here for 30 days (newest link wins)
// and sent as tag src:<value> with any sign-up, so ops/tools/social_results.py can count
// sign-ups per post. Only touches src: tags; alerts and the manage page ignore them.
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  // Drop any county saved by an earlier version of this script: counties are page-only now.
  var picks = load().filter(function (p) { return p && p.s && p.s.indexOf("county:") !== 0; });
  save(picks);
  var SRC_KEY = "sr_src", SRC_DAYS = 30;
  var src = (function () {
    var now = Date.now(), v = null;
    try {
      var u = new URL(location.href), q = (u.searchParams.get("src") || "").toLowerCase().trim();
      if (/^[a-z0-9][a-z0-9-]{0,39}$/.test(q)) localStorage.setItem(SRC_KEY, JSON.stringify({ s: q, t: now }));
      if (u.searchParams.has("src")) {  // keep shared and bookmarked addresses clean
        u.searchParams.delete("src");
        history.replaceState(history.state, "", u.pathname + u.search + u.hash);
      }
      var o = JSON.parse(localStorage.getItem(SRC_KEY) || "null");
      if (o && o.s && now - o.t < SRC_DAYS * 864e5) v = o.s; else localStorage.removeItem(SRC_KEY);
    } catch (e) {}
    return v;
  })();
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };
  var plural = function (n, one, many) { return n + " " + (n === 1 ? one : many); };

  // On a water's own page that water is included by default, for this page only: it isn't saved
  // to the list that follows the reader around, so browsing lake pages doesn't fill their list.
  var ownBtn = form && form.querySelector("button.pick"), ownOn = !!ownBtn;
  function list() {  // the waters the form will sign up for
    var l = picks.slice();
    if (ownOn && ownBtn && !has(ownBtn.dataset.s)) l.unshift({ s: ownBtn.dataset.s, n: ownBtn.dataset.n });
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
      '<select id="k-' + esc(c.s) + '" data-ckind="' + esc(c.s) + '">' +
      opt("", cpd.all || "All waters") + opt("lakes", cpd.lakes || "Lakes and ponds") + opt("rivers", cpd.rivers || "Rivers and streams") + "</select>";
  }

  function renderForm() {
    if (!form) return;
    var l = list();
    var ownS = ownBtn && ownBtn.dataset.s;
    form.querySelector(".chips").innerHTML = l.filter(function (p) { return p.s !== ownS; }).map(function (p) {
      return '<span class="chip">' + esc(p.n) + '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button></span>';
    }).join("");
    if (cp) {
      if (cToggle) {
        var on = counties[0].on;
        cToggle.setAttribute("aria-pressed", on);
      }
      // A ticked county shows "Which waters"; an added one is a chip with the same choice and a ×.
      cp.querySelector(".cp-chips").innerHTML = activeC().map(function (c) {
        if (c.toggle) return '<div class="cp-kind"><span aria-hidden="true">' + esc(cpd.which || "Which waters") + ":</span>" + kindSelect(c) + "</div>";
        return '<span class="chip chip-county"><span>' + esc((cpd.chip || "{county}, every Friday").replace("{county}", c.n)) + "</span>" + kindSelect(c) +
          '<button type="button" data-rm-c="' + esc(c.s) + '" aria-label="Remove ' + esc(c.n) + '">×</button></span>';
      }).join("");
    }
    renderTags();
  }

  function renderTags() {  // hidden tag inputs + the submit button's wording
    var l = list(), cs = activeC(), btn = form.querySelector("button[type=submit]");
    form.querySelector(".tags").innerHTML = l.map(function (p) { return "water:" + p.s; })
      .concat(cs.map(function (c) { return c.s + (c.k ? ":" + c.k : ""); }))
      .concat(src && (l.length || cs.length) ? ["src:" + src] : [])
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
      b.innerHTML = '<span class="box" aria-hidden="true"></span><span class="lbl">' + esc(on ? (b.dataset.on || "Added") : (b.dataset.off || "Alert me")) + '</span><span class="sr-only">: ' + esc(b.dataset.n) + "</span>";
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
      else picks.push({ s: b.dataset.s, n: b.dataset.n });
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
    var c = e.target.dataset && e.target.dataset.ckind && findC(e.target.dataset.ckind);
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

  window.SRPicks = { sync: renderButtons };
  all();
})();
