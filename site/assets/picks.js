// "My alerts" picker: choose several waters, sign up once.
// Picks live in this browser (localStorage) until the form is submitted.
(function () {
  var KEY = "sr_picks", mode = document.body.dataset.alerts;  // open | full | pending
  var load = function () { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  var save = function (l) { try { localStorage.setItem(KEY, JSON.stringify(l)); } catch (e) {} };
  var picks = load();
  var box = document.getElementById("alert");
  var form = box && box.querySelector("form[data-picks]");
  var esc = function (s) { return String(s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  var has = function (s) { return picks.some(function (p) { return p.s === s; }); };

  // On a water's own page that water is included by default, for this page only: it isn't saved
  // to the list that follows the reader around, so browsing lake pages doesn't fill their list.
  var ownBtn = form && form.querySelector("button.pick"), ownOn = !!ownBtn;
  function list() {  // what the form will sign up for
    var l = picks.slice();
    if (ownOn && ownBtn && !has(ownBtn.dataset.s)) l.unshift({ s: ownBtn.dataset.s, n: ownBtn.dataset.n });
    return l;
  }

  function renderForm() {
    if (!form) return;
    var l = list();
    var own = form.querySelector("button.pick"), ownS = own && own.dataset.s;
    form.querySelector(".chips").innerHTML = l.filter(function (p) { return p.s !== ownS; }).map(function (p) {
      return '<span class="chip">' + esc(p.n) + '<button type="button" data-rm="' + esc(p.s) + '" aria-label="Remove ' + esc(p.n) + '">×</button></span>';
    }).join("");
    form.querySelector(".tags").innerHTML = l.map(function (p) { return '<input type="hidden" name="tag" value="water:' + esc(p.s) + '">'; }).join("");
    var empty = form.querySelector(".empty");
    if (empty) empty.hidden = l.length > 0;
    form.querySelector("button[type=submit]").disabled = !l.length;
    form.querySelector("button[type=submit]").textContent = l.length > 1 ? "Alert me for " + l.length + " waters" : (l.length ? "Alert me" : "Pick a water above first");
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
  if (form) form.addEventListener("submit", function () {
    picks = []; save(picks);
    setTimeout(function () {  // after the browser has sent the form (it opens in a new tab)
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
