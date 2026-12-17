const $ = (id) => document.getElementById(id);

// Build DOM nodes without innerHTML, so user text is never parsed as HTML.
function el(tag, props = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(props)) {
    if (key.startsWith("on")) node.addEventListener(key.slice(2), value);
    else if (key in node) node[key] = value;
    else node.setAttribute(key, value);
  }
  node.append(...children.filter((c) => c !== null && c !== undefined && c !== false));
  return node;
}

async function api(path, method = "GET", body) {
  let res;
  try {
    res = await fetch(`/api/${path}`, {
      method,
      headers: body ? { "Content-Type": "application/json" } : {},
      body: body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Can't reach the app. Is the container running?");
  }
  const data = await res.json().catch(() => null);
  if (!res.ok) throw new Error(data?.detail || `Request failed (${res.status})`);
  return data;
}

const pad = (n) => String(n).padStart(2, "0");
const todayStr = () => {
  const d = new Date();
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
};
const niceDate = (s) => {
  if (!s) return "";
  const [y, m, d] = s.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString("en-GB", { day: "numeric", month: "short" });
};
const gbp = new Intl.NumberFormat("en-GB", { style: "currency", currency: "GBP", maximumFractionDigits: 0 });

let meta, opportunities = [], requests = [], today = {};
let tab = "My day";
let requestView = "Board";
try {
  tab = localStorage.getItem("wb.tab") || tab;
  requestView = localStorage.getItem("wb.requestView") || requestView;
} catch {}
const remember = (key, value) => { try { localStorage.setItem(key, value); } catch {} };

let flashTimer;
function flash(message, bad = false) {
  const f = $("flash");
  f.textContent = message;
  f.classList.toggle("bad", bad);
  clearTimeout(flashTimer);
  if (!bad) flashTimer = setTimeout(() => (f.textContent = ""), 4000);
}

async function refresh() {
  [opportunities, requests, today] = await Promise.all([
    api("opportunities"), api("requests"), api(`today?date=${todayStr()}`),
  ]);
  render();
}

async function act(fn, message) {
  try {
    await fn();
    await refresh();
    flash(message || "");
  } catch (e) {
    flash(e.message, true);
  }
}

// ---------- forms ----------

let formState = null;

function openForm({ title, fields, record, save, remove }) {
  formState = { fields, save, remove };
  $("form-title").textContent = title;
  $("form-error").textContent = "";
  const box = $("fields");
  box.textContent = "";
  for (const f of fields) {
    let input;
    if (f.options) {
      input = el("select", { name: f.key },
        ...f.options.map((o) => el("option", { value: o.value ?? o, textContent: o.label ?? o })));
    } else if (f.type === "textarea") {
      input = el("textarea", { name: f.key });
    } else {
      input = el("input", { name: f.key, type: f.type || "text" });
      if (f.type === "number") { input.min = 0; input.step = 1; }
    }
    const value = record[f.key];
    if (value !== undefined && value !== null) input.value = value;
    box.append(el("label", { className: "field" }, f.label, input));
  }
  const del = $("form-delete");
  del.hidden = !remove;
  del.textContent = "Delete";
  delete del.dataset.armed;
  $("dialog").showModal();
}

$("form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const data = {};
  for (const f of formState.fields) {
    let value = event.target.elements.namedItem(f.key).value;
    if (f.parse) value = f.parse(value);
    data[f.key] = value;
  }
  try {
    await formState.save(data);
  } catch (e) {
    $("form-error").textContent = e.message;
    return;
  }
  $("dialog").close();
  act(async () => {}, "Saved.");
});

$("form-cancel").addEventListener("click", () => $("dialog").close());
$("form-delete").addEventListener("click", async (event) => {
  const btn = event.currentTarget;
  if (!btn.dataset.armed) {
    btn.dataset.armed = "1";
    btn.textContent = "Confirm delete?";
    return;
  }
  try {
    await formState.remove();
  } catch (e) {
    $("form-error").textContent = e.message;
    return;
  }
  $("dialog").close();
  act(async () => {}, "Deleted.");
});

function editRequest(req) {
  const isNew = !req;
  openForm({
    title: isNew ? "New request" : "Edit request",
    record: req || { type: "Demo", status: "New", priority: "Medium" },
    fields: [
      { key: "title", label: "Title" },
      { key: "opportunity_id", label: "Opportunity",
        parse: (v) => (v ? Number(v) : null),
        options: [{ value: "", label: "None" },
          ...opportunities.map((o) => ({ value: o.id, label: `${o.account}: ${o.name}` }))] },
      { key: "type", label: "Type", options: meta.types },
      { key: "status", label: "Status", options: meta.statuses },
      { key: "priority", label: "Priority", options: meta.priorities },
      { key: "due_date", label: "Due date", type: "date" },
      { key: "notes", label: "Notes", type: "textarea" },
    ],
    save: (data) => isNew ? api("requests", "POST", data) : api(`requests/${req.id}`, "PATCH", data),
    remove: isNew ? null : () => api(`requests/${req.id}`, "DELETE"),
  });
}

function editOpportunity(opp) {
  const isNew = !opp;
  openForm({
    title: isNew ? "New opportunity" : "Edit opportunity",
    record: opp || { stage: "Qualify", tech_win: "Not started" },
    fields: [
      { key: "account", label: "Account" },
      { key: "name", label: "Opportunity name" },
      { key: "ae", label: "Account executive" },
      { key: "stage", label: "Stage", options: meta.stages },
      { key: "value", label: "Value (£)", type: "number", parse: (v) => (v ? Number(v) : 0) },
      { key: "close_date", label: "Close date", type: "date" },
      { key: "tech_win", label: "Technical win", options: meta.tech_win },
      { key: "next_step", label: "Next step" },
    ],
    save: (data) => isNew ? api("opportunities", "POST", data) : api(`opportunities/${opp.id}`, "PATCH", data),
    remove: isNew ? null : () => api(`opportunities/${opp.id}`, "DELETE"),
  });
}

// ---------- views ----------

const DRAG_TYPE = "application/x-jones-task";

function taskCard(req) {
  const detail = [req.account, req.type, req.due_date && `due ${niceDate(req.due_date)}`].filter(Boolean).join(" · ");
  const c = el("li", { className: "task-card", draggable: true, "data-priority": req.priority },
    el("button", { className: "box", title: "Mark done", "aria-label": `Mark done: ${req.title}`,
      onclick: () => act(() => api(`requests/${req.id}`, "PATCH", { status: "Done" }), "Marked done.") }),
    el("button", { className: "open", onclick: () => editRequest(req) },
      req.title, el("small", { textContent: detail })));
  c.addEventListener("dragstart", (e) => {
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData(DRAG_TYPE, String(req.id));
    c.classList.add("dragging");
  });
  c.addEventListener("dragend", () => c.classList.remove("dragging"));
  return c;
}

function nextWorkingDay() {
  const d = new Date();
  do { d.setDate(d.getDate() + 1); } while (d.getDay() === 0 || d.getDay() === 6);
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

// Dropping a task card on a column reschedules it. A waiting task becomes active again.
function dropZone(node, accepts, dueDate, where) {
  node.addEventListener("dragover", (e) => {
    if (!e.dataTransfer.types.includes(DRAG_TYPE)) return;
    e.preventDefault();
    node.classList.add("over");
  });
  node.addEventListener("dragleave", (e) => {
    if (!node.contains(e.relatedTarget)) node.classList.remove("over");
  });
  node.addEventListener("drop", (e) => {
    node.classList.remove("over");
    const id = Number(e.dataTransfer.getData(DRAG_TYPE));
    const req = requests.find((r) => r.id === id);
    if (!req) return;
    e.preventDefault();
    if (accepts().some((r) => r.id === id)) return;
    const patch = { due_date: dueDate() };
    if (req.status === "Waiting on others") patch.status = "In progress";
    act(() => api(`requests/${id}`, "PATCH", patch), `Moved to ${where}, due ${niceDate(patch.due_date)}.`);
  });
  return node;
}

function group(title, items, empty, row, extra = "") {
  return el("section", { className: `group ${extra}` },
    el("h2", { textContent: `${title} (${items.length})` }),
    items.length
      ? el("ul", { className: row === taskCard ? "cards" : "items" }, ...items.map(row))
      : el("p", { className: "empty", textContent: empty }));
}

function myDay() {
  const now = new Date();
  const input = el("input", { type: "text", maxLength: 300,
    placeholder: "Add something for today and press Enter", "aria-label": "Add a request due today" });
  input.addEventListener("keydown", (e) => {
    if (e.key !== "Enter" || !input.value.trim()) return;
    act(() => api("requests", "POST", { title: input.value, due_date: todayStr() }), "Added.");
  });
  const dealRow = (detail) => (o) =>
    el("li", {}, el("button", { className: "open", onclick: () => editOpportunity(o) },
      o.name, el("small", { textContent: detail(o) })));
  return [
    el("div", { className: "head" }, el("div", {},
      el("p", { className: "kicker", textContent: now.toLocaleDateString("en-GB", { day: "numeric", month: "long", year: "numeric" }) }),
      el("h1", { textContent: now.toLocaleDateString("en-GB", { weekday: "long" }) }))),
    el("div", { className: "day-grid" },
      dropZone(el("div", { className: "day-col focus" },
        el("h2", { className: "col-title", textContent: "Today" }),
        el("div", { className: "add" }, input),
        group("Overdue", today.overdue, "Nothing overdue.", taskCard, today.overdue.length ? "overdue" : ""),
        group("Due today", today.due_today, "Nothing due today.", taskCard),
        group("Waiting on others", today.waiting, "You're not waiting on anyone.", taskCard)),
        () => today.due_today, todayStr, "today"),
      dropZone(el("div", { className: "day-col" },
        group("This week", today.this_week, "Nothing else due in the next 7 days.", taskCard)),
        () => today.this_week, nextWorkingDay, "this week"),
      el("div", { className: "day-col" },
        group("Deals closing in 30 days", today.closing_soon, "No deals closing in the next 30 days.",
          dealRow((o) => [o.account, o.stage, gbp.format(o.value), `closes ${niceDate(o.close_date)}`].join(" · "))),
        group("Deals with no next step", today.no_next_step, "Every open deal has a next step.",
          dealRow((o) => `${o.account} · ${o.stage}`)))),
  ];
}

function opportunitiesView() {
  const head = el("div", { className: "head" },
    el("div", {}, el("p", { className: "kicker", textContent: `${opportunities.length} total` }),
      el("h1", { textContent: "Opportunities" })),
    el("button", { className: "primary", textContent: "New opportunity", onclick: () => editOpportunity() }));
  if (!opportunities.length) return [head, el("p", { className: "empty", textContent: "No opportunities yet." })];
  const cols = ["Opportunity", "Account", "AE", "Stage", "Value", "Close", "Tech win", "Next step", "Open requests"];
  return [head, el("div", { className: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...cols.map((c) =>
      el("th", { textContent: c, className: ["Value", "Open requests"].includes(c) ? "num" : "" })))),
    el("tbody", {}, ...opportunities.map((o) => el("tr", {},
      el("td", {}, el("button", { className: "open", textContent: o.name, onclick: () => editOpportunity(o) })),
      el("td", { textContent: o.account }),
      el("td", { className: "nowrap", textContent: o.ae }),
      el("td", { className: "nowrap", textContent: o.stage }),
      el("td", { className: "num", textContent: gbp.format(o.value) }),
      el("td", { className: "nowrap", textContent: niceDate(o.close_date) }),
      el("td", { className: "nowrap", textContent: o.tech_win }),
      el("td", { textContent: o.next_step || "None set", className: o.next_step ? "" : "muted" }),
      el("td", { className: "num", textContent: o.open_requests }))))))];
}

function card(req) {
  const late = req.due_date && req.due_date < todayStr() && req.status !== "Done";
  const c = el("button", { className: "card", draggable: true, "data-priority": req.priority,
    onclick: () => editRequest(req) },
    req.title,
    el("small", { textContent: [req.account, req.type].filter(Boolean).join(" · ") }),
    req.due_date && el("small", { className: late ? "late" : "", textContent: `Due ${niceDate(req.due_date)} · ${req.priority}` }));
  c.addEventListener("dragstart", (e) => e.dataTransfer.setData("text/plain", String(req.id)));
  return c;
}

function requestsView() {
  const seg = (name) => el("button", {
    className: `seg${requestView === name ? " on" : ""}`, textContent: name,
    "aria-pressed": String(requestView === name),
    onclick: () => { requestView = name; remember("wb.requestView", name); render(); } });
  const head = el("div", { className: "head" },
    el("div", {}, el("p", { className: "kicker", textContent: `${requests.filter((r) => r.status !== "Done").length} open` }),
      el("h1", { textContent: "Requests" })),
    el("div", { className: "toolbar" }, seg("Board"), seg("List"),
      el("button", { className: "primary", textContent: "New request", onclick: () => editRequest() })));
  if (requestView === "Board") {
    return [head, el("div", { className: "board" }, ...meta.statuses.map((status) => {
      const col = el("div", { className: "col" },
        el("h2", { textContent: `${status} (${requests.filter((r) => r.status === status).length})` }),
        ...requests.filter((r) => r.status === status).map(card));
      col.addEventListener("dragover", (e) => { e.preventDefault(); col.classList.add("over"); });
      col.addEventListener("dragleave", () => col.classList.remove("over"));
      col.addEventListener("drop", (e) => {
        e.preventDefault();
        col.classList.remove("over");
        const id = Number(e.dataTransfer.getData("text/plain"));
        const req = requests.find((r) => r.id === id);
        if (req && req.status !== status) act(() => api(`requests/${id}`, "PATCH", { status }), `Moved to ${status}.`);
      });
      return col;
    }))];
  }
  if (!requests.length) return [head, el("p", { className: "empty", textContent: "No requests yet." })];
  return [head, el("div", { className: "scroll" }, el("table", {},
    el("thead", {}, el("tr", {}, ...["Request", "Opportunity", "Type", "Status", "Priority", "Due"].map((c) => el("th", { textContent: c })))),
    el("tbody", {}, ...requests.map((r) => el("tr", {},
      el("td", {}, el("button", { className: "open", textContent: r.title, onclick: () => editRequest(r) })),
      el("td", { textContent: r.opportunity ? `${r.account}: ${r.opportunity}` : "" }),
      el("td", { className: "nowrap", textContent: r.type }),
      el("td", { className: "nowrap", textContent: r.status }),
      el("td", { textContent: r.priority }),
      el("td", { className: `nowrap${r.due_date && r.due_date < todayStr() && r.status !== "Done" ? " late" : ""}`, textContent: niceDate(r.due_date) }))))))];
}

const views = { "My day": myDay, "Opportunities": opportunitiesView, "Requests": requestsView };

function render() {
  if (!views[tab]) tab = "My day";
  const nav = $("tabs");
  nav.textContent = "";
  nav.append(...Object.keys(views).map((name) => el("button", {
    className: `tab${name === tab ? " on" : ""}`, textContent: name, role: "tab",
    "aria-selected": String(name === tab),
    onclick: () => { tab = name; remember("wb.tab", name); render(); } })));
  $("view").replaceChildren(...views[tab]());
}

// ---------- settings ----------

$("cog").addEventListener("click", () => {
  const s = $("settings");
  s.hidden = !s.hidden;
  $("cog").setAttribute("aria-expanded", String(!s.hidden));
});

let resetTimer;
$("reset").addEventListener("click", (event) => {
  const btn = event.currentTarget;
  if (!btn.dataset.armed) {
    btn.dataset.armed = "1";
    btn.textContent = "This deletes everything. Click again to confirm";
    resetTimer = setTimeout(() => { delete btn.dataset.armed; btn.textContent = "Reset to demo data"; }, 5000);
    return;
  }
  clearTimeout(resetTimer);
  delete btn.dataset.armed;
  btn.textContent = "Reset to demo data";
  act(() => api("demo/reset", "POST", { confirm: true }), "Demo data restored.");
});

(async () => {
  try {
    meta = await api("meta");
    await refresh();
  } catch (e) {
    flash(e.message, true);
  }
})();
