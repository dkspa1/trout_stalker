// Click-to-sort for server-rendered tables (county, town and species pages).
(function () {
  document.addEventListener("click", function (e) {
    var b = e.target.closest("table.sortable button.expand"); if (!b) return;
    var row = b.closest("tr"), d = row.nextElementSibling, open = b.getAttribute("aria-expanded") !== "true";
    b.setAttribute("aria-expanded", open);
    b.setAttribute("aria-label", b.getAttribute("aria-label").replace(open ? "Show" : "Hide", open ? "Hide" : "Show"));
    row.classList.toggle("open", open);
    if (d && d.classList.contains("detail")) d.hidden = !open;
  });
  document.querySelectorAll("table.sortable").forEach(function (table) {
    var tbody = table.tBodies[0];
    function sortBy(key, dir) {
      var btn = table.querySelector('th button.sort[data-key="' + key + '"]');
      table.querySelectorAll("th[aria-sort]").forEach(function (h) { h.setAttribute("aria-sort", "none"); });
      if (btn) btn.parentNode.setAttribute("aria-sort", dir);
      var rows = Array.prototype.slice.call(tbody.rows).filter(function (r) { return r.dataset.sort; });
      rows.sort(function (a, b) {
        var x = JSON.parse(a.dataset.sort)[key], y = JSON.parse(b.dataset.sort)[key];
        var c = x < y ? -1 : x > y ? 1 : 0;
        return dir === "ascending" ? c : -c;
      });
      rows.forEach(function (r) {
        var d = r.nextElementSibling && r.nextElementSibling.classList.contains("detail") ? r.nextElementSibling : null;
        tbody.appendChild(r); if (d) tbody.appendChild(d);
      });
    }
    table.querySelectorAll("th button.sort").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var key = +btn.dataset.key, isNum = btn.hasAttribute("data-num");
        var cur = btn.parentNode.getAttribute("aria-sort");
        sortBy(key, cur === "descending" ? "ascending" : cur === "ascending" ? "descending" : (isNum || key === 5 ? "descending" : "ascending"));
      });
    });
    // Phones: the column headers are hidden, so sorting is a dropdown.
    var sel = document.getElementById("sort-m");
    if (sel) sel.addEventListener("change", function () { var v = sel.value.split(":"); sortBy(+v[0], v[1]); });
  });
})();
