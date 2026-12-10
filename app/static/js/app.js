function csrf() {
  const meta = document.querySelector('meta[name="csrf"]');
  return meta ? meta.content : "";
}

async function api(path, options = {}) {
  const response = await fetch(path, {
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRF-Token": csrf(),
      ...(options.headers || {}),
    },
    ...options,
  });
  if (response.status === 401) {
    window.location.href = "/login";
    throw new Error("Sesi berakhir.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || `Gagal (${response.status}).`);
  }
  return data;
}

function setNote(node, message, bad = false) {
  if (!node) return;
  node.textContent = message || "";
  node.classList.toggle("alert-bad", bad);
}

document.querySelectorAll("[data-close]").forEach((button) => {
  button.addEventListener("click", () => button.closest("dialog").close());
});

document.querySelectorAll("dialog").forEach((dialog) => {
  dialog.addEventListener("click", (event) => {
    if (event.target === dialog) dialog.close();
  });
});

const tableSearch = document.getElementById("table-search");
if (tableSearch) {
  const rows = [...document.querySelectorAll(".table tbody tr")];
  tableSearch.addEventListener("input", () => {
    const q = tableSearch.value.toLowerCase();
    rows.forEach((row) => {
      row.hidden = q !== "" && !row.textContent.toLowerCase().includes(q);
    });
  });
}

const globalSearch = document.getElementById("global-search");
if (globalSearch) {
  globalSearch.addEventListener("keydown", (event) => {
    if (event.key !== "Enter") return;
    const q = globalSearch.value.trim();
    if (!q) return;
    const target = document.querySelector("#table-search");
    if (target) {
      target.value = q;
      target.dispatchEvent(new Event("input"));
      target.scrollIntoView({ block: "center" });
    }
  });
}

const toggle = document.getElementById("menu-toggle");
if (toggle) {
  const sidebar = document.getElementById("sidebar");
  toggle.addEventListener("click", () => {
    const open = sidebar.classList.toggle("is-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
}
