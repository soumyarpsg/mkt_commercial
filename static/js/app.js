/* Spencer's Marketing Dashboard — global scripts */
(function () {
  "use strict";

  // Active nav item
  const path = window.location.pathname;
  document.querySelectorAll(".nav-item").forEach(a => {
    const p = a.dataset.path;
    if (p === "/" ? path === "/" : path === p || (p !== "/activities/new" && path.startsWith(p) && p !== "/")) {
      a.classList.add("active");
    }
  });
  if (path.startsWith("/activities/") && path !== "/activities/new" && path !== "/activities/calendar") {
    document.querySelector('[data-path="/activities/"]')?.classList.add("active");
  }

  // Sidebar toggle (mobile)
  document.getElementById("sidebarToggle")?.addEventListener("click", () =>
    document.getElementById("sidebar").classList.toggle("open"));
  document.addEventListener("click", e => {
    const sb = document.getElementById("sidebar");
    if (sb.classList.contains("open") && !sb.contains(e.target) &&
        !e.target.closest("#sidebarToggle")) sb.classList.remove("open");
  });

  // Topbar date in DD-MM-YYYY
  const el = document.getElementById("topbarDate");
  if (el) {
    const d = new Date();
    const dd = String(d.getDate()).padStart(2, "0");
    const mm = String(d.getMonth() + 1).padStart(2, "0");
    el.innerHTML = `<i class="fa-regular fa-calendar me-1"></i> ${dd}-${mm}-${d.getFullYear()}`;
  }

  // Global quick search
  const input = document.getElementById("globalSearch");
  const box = document.getElementById("globalSearchResults");
  let timer;
  if (input) {
    input.addEventListener("input", () => {
      clearTimeout(timer);
      const q = input.value.trim();
      if (q.length < 2) { box.classList.remove("show"); return; }
      timer = setTimeout(async () => {
        const r = await fetch("/api/search?q=" + encodeURIComponent(q));
        const data = await r.json();
        let html = "";
        if (data.activities.length) {
          html += '<div class="search-group">Activities</div>' + data.activities.map(a =>
            `<a class="search-hit" href="/activities/${a.id}">${esc(a.label)}</a>`).join("");
        }
        if (data.vendors.length) {
          html += '<div class="search-group">Vendors</div>' + data.vendors.map(v =>
            `<a class="search-hit" href="/vendors/">${esc(v.label)}</a>`).join("");
        }
        if (data.materials.length) {
          html += '<div class="search-group">Materials</div>' + data.materials.map(m =>
            `<a class="search-hit" href="/masters/materials">${esc(m.label)}</a>`).join("");
        }
        box.innerHTML = html || '<div class="search-hit">No matches found</div>';
        box.classList.add("show");
      }, 220);
    });
    document.addEventListener("click", e => {
      if (!e.target.closest(".global-search")) box.classList.remove("show");
    });
  }
})();

/* ------------------------------------------------------------- helpers */
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, c =>
    ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
}

function inr(n) {
  n = Number(n || 0);
  const neg = n < 0; n = Math.abs(n);
  const [w, f] = n.toFixed(2).split(".");
  let s = w;
  if (w.length > 3) {
    const tail = w.slice(-3); let head = w.slice(0, -3), parts = [];
    while (head.length > 2) { parts.unshift(head.slice(-2)); head = head.slice(0, -2); }
    if (head) parts.unshift(head);
    s = parts.join(",") + "," + tail;
  }
  return (neg ? "-" : "") + s + "." + f;
}

function chipStatus(s) { return `<span class="chip chip-${String(s||"").replace(/\s/g,"")}">${esc(s)}</span>`; }
function chipPriority(p) { return `<span class="chip chip-${esc(p)}">${esc(p)}</span>`; }

function toast(title, icon = "success") {
  Swal.fire({ toast: true, position: "top-end", timer: 2200, showConfirmButton: false, icon, title });
}
function alertErr(msg) { Swal.fire({ icon: "error", title: "Something went wrong", text: msg, confirmButtonColor: "#E30613" }); }

async function jsonFetch(url, opts = {}) {
  const r = await fetch(url, opts);
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "Request failed (" + r.status + ")");
  return data;
}

function confirmDelete(text) {
  return Swal.fire({
    title: "Delete this record?", text: text || "This cannot be undone.",
    icon: "warning", showCancelButton: true, confirmButtonColor: "#E30613",
    cancelButtonColor: "#8B9096", confirmButtonText: "Yes, delete"
  }).then(r => r.isConfirmed);
}

/* DataTables shared defaults */
const DT_DEFAULTS = {
  pageLength: 15,
  lengthMenu: [15, 25, 50, 100],
  language: { search: "", searchPlaceholder: "Search…", emptyTable: "Nothing here yet — add your first record." },
  autoWidth: false
};

/* Chart.js theme */
if (window.Chart) {
  Chart.defaults.font.family = "'Poppins', sans-serif";
  Chart.defaults.font.size = 11;
  Chart.defaults.color = "#5B6168";
  Chart.defaults.plugins.legend.labels.boxWidth = 12;
}
const SP_COLORS = ["#E30613", "#F47B20", "#2563EB", "#1E8E4E", "#B7791F", "#7C3AED", "#0891B2", "#DB2777"];
