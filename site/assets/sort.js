// Click-to-sort for server-rendered tables (county, town and species pages).
(function () {
  document.querySelectorAll("table.sortable").forEach(function (table) {
    var tbody = table.tBodies[0];
    table.querySelectorAll("th button.sort").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var th = btn.parentNode, key = +btn.dataset.key, isNum = btn.hasAttribute("data-num");
        var cur = th.getAttribute("aria-sort");
        var dir = cur === "descending" ? "ascending" : cur === "ascending" ? "descending" : (isNum || key === 5 ? "descending" : "ascending");
        table.querySelectorAll("th[aria-sort]").forEach(function (h) { h.setAttribute("aria-sort", "none"); });
        th.setAttribute("aria-sort", dir);
        var rows = Array.prototype.slice.call(tbody.rows);
        rows.sort(function (a, b) {
          var x = JSON.parse(a.dataset.sort)[key], y = JSON.parse(b.dataset.sort)[key];
          var c = x < y ? -1 : x > y ? 1 : 0;
          return dir === "ascending" ? c : -c;
        });
        rows.forEach(function (r) { tbody.appendChild(r); });
      });
    });
  });
})();
