const $ = (selector) => document.querySelector(selector),
  app = $("#app"),
  dlg = $("#dialog");
const esc = (value) =>
  String(value ?? "").replace(
    /[&<>"']/g,
    (x) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        x
      ],
  );
const icon = (name, size = 18) =>
  `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.85" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
const normalize = (s) => String(s).toUpperCase().replaceAll(" ", "_");
const pretty = (s) =>
  String(s)
    .toLowerCase()
    .replaceAll("_", " ")
    .replace(/^./, (x) => x.toUpperCase());
const statuses = ["OPEN", "IN_PROGRESS", "PENDING", "RESOLVED", "CLOSED"];
const parseTime = (s) => new Date(/(Z|[+-]\d\d:\d\d)$/i.test(s) ? s : s + "Z");
const timeLabel = (s) =>
  parseTime(s).toLocaleString(undefined, {
    dateStyle: "medium",
    timeStyle: "short",
  });
function relative(s) {
  const m = Math.floor((Date.now() - parseTime(s)) / 60000);
  return m < 1
    ? "Just now"
    : m < 60
      ? m + " min ago"
      : m < 1440
        ? Math.floor(m / 60) + " hr ago"
        : m < 2880
          ? "Yesterday"
          : parseTime(s).toLocaleDateString("en-US", {
              month: "short",
              day: "numeric",
            });
}
const options = (list, sel) =>
  list
    .map(
      (v) =>
        `<option value="${esc(v)}" ${sel === v ? "selected" : ""}>${esc(pretty(v))}</option>`,
    )
    .join("");
const statusPill = (s) =>
  `<span class="pill ${esc(normalize(s))}">${esc(pretty(s))}</span>`;
const priorityMark = (p) =>
  `<span class="priority ${esc(p)}">${p === "URGENT" ? icon("CircleAlert", 16) : "<i></i>"}${esc(pretty(p))}</span>`;
const action = (key, label, name, cls = "btn") =>
  `<button type="button" class="${cls}" data-action="${key}">${name ? icon(name) : ""}${label}</button>`;
const tool = (key, name, label) =>
  `<button type="button" class="tool" title="${label}" aria-label="${label}" data-action="${key}">${icon(name, 19)}</button>`;
const brand = `<div class="brand"><svg width="34" height="34" viewBox="0 0 36 36" aria-hidden="true"><path fill="#6958ef" d="M16 1.7a5 5 0 0 1 4 0l11.1 6.4a5 5 0 0 1 2.5 4.3v11.2a5 5 0 0 1-2.5 4.3L20 34.3a5 5 0 0 1-4 0L4.9 27.9a5 5 0 0 1-2.5-4.3V12.4a5 5 0 0 1 2.5-4.3Z"/><path fill="#a698ff" d="M3.1 9.8 16.8 18l14.7-9.6L20 1.7a5 5 0 0 0-4 0L4.9 8.1Q4 8.6 3.1 9.8"/><path fill="#5140cf" d="m18 18 14.9-8.2q.7 1 .7 2.6v11.2a5 5 0 0 1-2.5 4.3L20 34.3l-2 .4Z"/><path fill="none" stroke="white" stroke-width="3.5" stroke-linejoin="round" d="m18 9 7.8 4.5v9L18 27l-7.8-4.5v-9Z"/></svg>OmniCopy</div>`;
let toastTimer;
function toast(message) {
  const el = $("#toast");
  el.textContent = message;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => el.classList.remove("show"), 3800);
}
function showError(e) {
  if (e.name === "AbortError") return;
  const target = dlg.open
    ? $("#dialog .error")
    : $("#auth .error") || $("#page-error");
  if (target) target.textContent = e.message;
  else toast(e.message);
}
function modal(title, body) {
  dlg.innerHTML = `<div class="row between"><h2>${title}</h2>${tool("close", "X", "Close")}</div><div class="error" role="alert"></div>${body}`;
  if (!dlg.open) dlg.showModal();
  dlg.querySelector("input,textarea,select")?.focus();
}
function auth(register = false) {
  document.title = "OmniCopy · " + (register ? "Create account" : "Sign in");
  app.innerHTML = `<main id="auth"><section>${brand}<form id="${register ? "register" : "login"}">
 <h1>${register ? "Create your account" : "Welcome back"}</h1><p>${register ? "Set up your personal support workspace." : "Sign in to your support workspace."}</p>
 <div class="error" role="alert"></div>
 ${register ? '<label>Full name<input name="name" autocomplete="name" minlength="2" maxlength="100" placeholder="Your name" required></label>' : ""}
 <label>Email address<input name="email" type="email" required autocomplete="email" placeholder="you@company.com"></label>
 <label>Password<div class="pass"><input name="password" type="password" required ${register ? 'minlength="8" maxlength="72" autocomplete="new-password" placeholder="At least 8 characters"' : 'autocomplete="current-password" placeholder="Enter your password"'}>${tool("reveal", "Eye", "Show password")}</div></label>
 <button class="btn primary">${register ? "Create account" : "Sign in"} ${icon("ArrowRight")}</button>
 ${state.config.signup === false ? '<p class="center">Contact your administrator to request an account.</p>' : `<p class="center">${register ? "Already have an account?" : "New to OmniCopy?"} ${action(register ? "login" : "register", register ? "Sign in" : "Create account", "", "link")}</p>`}
 <div class="or">or</div>${action("demo", "Explore demo workspace", "CirclePlay")}
 </form><small>OmniCopy &nbsp; · &nbsp; Support workspace</small></section>
 <section class="art"><div class="orbit"><span>${icon("Sparkles", 42)}</span><i>${icon("Ticket", 26)}</i><i>${icon("CircleCheck", 26)}</i><i>${icon("MessageSquare", 24)}</i><i>${icon("Activity", 26)}</i></div>
 <h2>From ticket to resolution.</h2><p>Track issues, find similar cases and review AI troubleshooting steps in one workspace.</p></section></main>`;
}
function logout() {
  if (window.OMNI_PREVIEW) {
    resetRequests();
    dlg.close();
    state.thread = null;
    state.period = 14;
    history.replaceState(null, "", location.pathname);
    return start(true);
  }
  resetRequests();
  dlg.close();
  state.user = null;
  state.tickets = [];
  dlg.innerHTML = "";
  state.token = "";
  state.demo = null;
  state.team = null;
  delete controls.outcomes;
  state.thread = null;
  state.report = null;
  state.period = 14;
  try {
    sessionStorage.removeItem("omni-session");
  } catch {}
  history.replaceState(null, "", location.pathname + location.search);
  auth();
}
async function start(demo = window.OMNI_PREVIEW) {
  if (demo) {
    state.demo = exampleWorkspace();
    state.token = "";
  } else if (!state.token) {
    try {
      state.token = sessionStorage.getItem("omni-session") || "";
    } catch {}
  }
  if (!demo && !state.token) {
    try {
      state.config = await api("/config");
    } catch {}
    return auth();
  }
  try {
    const [user, tickets, config] = await Promise.all([
      api("/auth/me"),
      api("/tickets"),
      api("/config"),
    ]);
    Object.assign(state, { user, tickets, config });
    if (!demo)
      try {
        sessionStorage.setItem("omni-session", state.token);
      } catch {}
    shell();
    render();
  } catch (e) {
    if (e.name !== "AbortError") {
      auth();
      showError(e);
    }
  }
}
function shell() {
  const { user, demo } = state;
  const nav = (address, name, label, extra = "") =>
    `<a href="#${address}" data-nav="${address}">${icon(name, 19)}${label}${extra}</a>`;
  app.innerHTML = `<div class="scrim" data-action="menu"></div><aside>
 <div class="row between"><a href="#dashboard">${brand}</a>${tool("menu", "X", "Close menu")}</div>
 <nav><h3>Workspace</h3>${nav("dashboard", "LayoutDashboard", "Dashboard")}${nav("tickets", "Ticket", "Tickets", '<small id="count"></small>')}${nav("assistant", "Sparkles", "AI Assistant")}${nav("analytics", "ChartNoAxesCombined", "Analytics")}
 ${nav("knowledge", "BookOpen", "Knowledge base")}${nav("team", "Headphones", "Team queue") + nav("operations", "Activity", "AI operations")}${nav("benchmarks", "CircleGauge", "Benchmarks")}
 <hr><h3>Quick views</h3>
 ${nav("tickets/important", "Flame", "High priority")}${nav("tickets/IN_PROGRESS", "Timer", "In progress")}${nav("tickets/RESOLVED", "CircleCheck", "Resolved")}</nav>
 <div class="spacer"></div>
 <nav>${action("settings", "Settings", "Settings", "")}${action("help", "Help & shortcuts", "CircleHelp", "")}</nav>
 <div class="sidefoot">${demo ? '<i class="dot violet"></i> Demo workspace' : `<i class="dot mint"></i> ${state.config.local ? "Local workspace" : "Connected"}`}</div>
 </aside><div class="workspace">
 <header>${tool("menu", "Menu", "Open menu")}
 <button class="search" data-action="search">${icon("Search")}Search tickets…<kbd>Ctrl K</kbd></button>
 <div class="spacer"></div>${demo ? action("exit", window.OMNI_PREVIEW ? "Reset demo" : "Exit demo", "", "link") : ""}
 ${tool("refresh", "RefreshCw", "Refresh workspace")}${tool("alerts", "Bell", "Notifications")}
 <button class="profile" data-action="profile"><span class="avatar">${esc(
   user.name
     .split(/\s+/)
     .slice(0, 2)
     .map((n) => n[0])
     .join("")
     .toUpperCase(),
 )}</span><b>${esc(user.name)}</b>${icon("ChevronDown", 15)}</button></header>
 <main id="main"></main></div>`;
  counts();
}
function counts() {
  $("#count").textContent = state.tickets.length;
  const unseen = state.tickets.some(
    (t) =>
      t.priority === "URGENT" && !["RESOLVED", "CLOSED"].includes(t.status),
  );
  $('header [data-action="alerts"]').classList.toggle("unread", unseen);
}
async function refresh() {
  state.tickets = await api("/tickets");
  counts();
}
function go(route) {
  dlg.close();
  if (location.hash === "#" + route) render();
  else location.hash = route;
}
function render() {
  if (!state.user) return;
  resetRequests();
  dlg.close();
  app.classList.remove("menu");
  const path = location.hash.slice(1) || "dashboard";
  const [route, arg, tab] = path.split("/");
  const active = route === "ticket" ? "tickets" : path;
  document
    .querySelectorAll("[data-nav]")
    .forEach((a) =>
      a.classList.toggle(
        "active",
        a.dataset.nav === active ||
          (active.startsWith("tickets/") &&
            !["important", "IN_PROGRESS", "RESOLVED"].includes(arg) &&
            a.dataset.nav === "tickets"),
      ),
    );
  state.route = route;
  state.tab = tab || "overview";
  state.report = null;
  if (state.id !== +arg) state.thread = null;
  state.id = +arg;
  const root = $("#main");
  root.innerHTML =
    '<div id="page-error" role="alert" class="error"></div><div id="content"></div>';
  document.title =
    "OmniCopy · " +
    (route === "ticket"
      ? "Ticket #" + state.id
      : route === "assistant"
        ? "AI Assistant"
        : pretty(route));
  const body = $("#content");
  if (route === "tickets") {
    Object.assign(state, {
      page: 1,
      query: "",
      priority:
        arg === "important"
          ? "important"
          : Object.keys(colors).includes(arg)
            ? arg
            : "",
      status: statuses.includes(arg) ? arg : "",
      sort: "updated",
    });
    ticketsPage();
  } else if (route === "ticket") ticketPage().catch(showError);
  else if (route === "assistant") assistantPage();
  else if (route === "knowledge") knowledgePage().catch(showError);
  else if (route === "benchmarks") benchmarks();
  else if (route === "team") team().catch(showError);
  else if (route === "operations") operations().catch(showError);
  else if (route === "analytics") analyticsPage().catch(showError);
  else
    body.innerHTML =
      heading("Dashboard") +
      metrics() +
      charts() +
      `<section class="panel tablepanel"><div class="sectionhead"><h2>Recent tickets</h2><a class="link" href="#tickets">View all ${icon("ArrowRight", 16)}</a></div>${table(sorted().slice(0, 6))}</section>`;
  window.scrollTo(0, 0);
}
function heading(title, extra = "") {
  const date = new Date().toLocaleDateString("en-US", {
    weekday: "short",
    month: "short",
    day: "numeric",
    year: "numeric",
  });
  return `<div class="heading row between"><h1>${title}</h1><div class="row">${extra || (title === "Dashboard" ? '<span class="date row">' + icon("CalendarDays", 16) + date + "</span>" : "")}${action("new", "New ticket", "Plus", "btn primary")}</div></div>`;
}
function sorted() {
  return [...state.tickets].sort(
    (a, b) => parseTime(b.updated_at) - parseTime(a.updated_at) || b.id - a.id,
  );
}
function empty(title, description, cta = "", name = "Inbox") {
  return `<div class="empty"><span class="tile">${icon(name, 26)}</span><h2>${title}</h2><p>${description}</p>${cta}</div>`;
}
function table(items, assistant = false) {
  if (!items.length)
    return state.tickets.length
      ? empty(
          "No matches",
          "Try a different search or filter.",
          action("clear", "Clear filters"),
        )
      : empty(
          "No tickets yet",
          "Create your first ticket to start tracking an issue.",
          action("new", "New ticket", "Plus", "btn primary"),
        );
  return `<div class="tablewrap"><table><thead><tr><th>Ticket ID</th><th>Subject</th><th>Status</th><th>Priority</th><th>Updated</th><th></th></tr></thead><tbody>${items
    .map((t) => {
      const route = "ticket/" + t.id + (assistant ? "/chat" : "");
      return `<tr data-route="${route}"><td>#${t.id}</td><td><a title="${esc(t.title)}" href="#${route}">${esc(t.title)}</a></td><td>${statusPill(t.status)}</td><td>${priorityMark(t.priority)}</td><td title="${timeLabel(t.updated_at)}">${relative(t.updated_at)}</td><td>${icon("ChevronRight", 16)}</td></tr>`;
    })
    .join("")}</tbody></table></div>`;
}
function filterSearch(
  id,
  placeholder = "Search by subject, description or ID",
) {
  return `<div class="inputicon">${icon("Search", 17)}<input type="search" autocomplete="off" aria-label="${placeholder}" id="${id}" placeholder="${placeholder}"></div>`;
}
function ticketsPage() {
  $("#content").innerHTML =
    heading("Tickets", action("csv", "Export", "Download", "btn export")) +
    `<section class="panel tablepanel"><div class="toolbar row">${filterSearch("query")}
 <select aria-label="Status" id="filter-status"><option value="">All statuses</option>${options(statuses, state.status)}</select>
 <select aria-label="Priority" id="filter-priority"><option value="">All priorities</option><option value="important" ${state.priority === "important" ? "selected" : ""}>High & urgent</option>${options(Object.keys(colors), state.priority)}</select>
 <select aria-label="Sort by" id="sort"><option value="updated">Last updated</option><option value="new">Newest</option><option value="old">Oldest</option><option value="priority">Highest priority</option></select></div><div id="results"></div></section>`;
  list();
}
function filtered(q = state.query, apply = true) {
  const query = q.toLowerCase().trim();
  const result = sorted().filter(
    (t) =>
      (!apply ||
        ((!state.status || normalize(t.status) === state.status) &&
          (!state.priority ||
            (state.priority === "important"
              ? ["HIGH", "URGENT"].includes(t.priority)
              : state.priority === t.priority)))) &&
      (
        "#" +
        t.id +
        " " +
        t.title +
        " " +
        t.description +
        " " +
        (t.resolution || "")
      )
        .toLowerCase()
        .includes(query),
  );
  if (!apply) return result;
  if (state.sort === "priority")
    result.sort(
      (a, b) =>
        Object.keys(colors).indexOf(a.priority) -
        Object.keys(colors).indexOf(b.priority),
    );
  if (["old", "new"].includes(state.sort))
    result.sort(
      (a, b) =>
        (parseTime(a.created_at) - parseTime(b.created_at)) *
        (state.sort === "old" ? 1 : -1),
    );
  return result;
}
function list(assistant = false) {
  const results = assistant ? filtered($("#aiquery").value, false) : filtered();
  const offset = (state.page - 1) * 10;
  $("#results").innerHTML =
    table(results.slice(offset, offset + 10), assistant) +
    (results.length
      ? `<div class="pagination row"><span>${offset + 1}–${Math.min(offset + 10, results.length)} of ${results.length} tickets</span><div class="spacer"></div><button class="btn" data-page="-1" ${offset ? "" : "disabled"} aria-label="Previous page">${icon("ChevronLeft", 16)}</button><button class="btn" data-page="1" ${offset + 10 >= results.length ? "disabled" : ""} aria-label="Next page">${icon("ChevronRight", 16)}</button></div>`
      : "");
}
function download(text, name, type) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([text], { type }));
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
function csv() {
  const keys = [
    "id",
    "title",
    "description",
    "priority",
    "status",
    "created_at",
    "updated_at",
    "resolution",
  ];
  const quote = (s) =>
    '"' +
    String(s ?? "")
      .replace(/^([\s]*[=+@-])/, "'$1")
      .replaceAll('"', '""') +
    '"';
  download(
    [
      keys.join(","),
      ...filtered().map((t) => keys.map((k) => quote(t[k])).join(",")),
    ].join("\r\n"),
    "tickets.csv",
    "text/csv",
  );
}
function assistantPage() {
  state.page = 1;
  $("#content").innerHTML =
    heading("AI Assistant") +
    `<section class="panel tablepanel"><div class="intro row"><span class="tile">${icon("Sparkles", 24)}</span><div><h2>Choose a ticket</h2><p>Open a conversation or generate an incident report using ticket history.</p></div></div>${aiNotice()}<div class="toolbar">${filterSearch("aiquery", "Find a ticket")}</div><div id="results"></div></section>`;
  list(true);
}
function aiNotice() {
  if (state.demo)
    return '<div class="notice">Demo mode uses sample reports and scripted replies. No AI provider is connected.</div>';
  if (!state.config.ai)
    return '<div class="notice">To enable reports and chat, add GROQ_API_KEY to .env and restart the server. Saved reports and conversations remain available.</div>';
  return '<div class="notice">AI uses Groq. Keep sensitive data out of tickets and messages. Review suggestions before applying them.</div>';
}
async function analyticsPage() {
  $("#content").innerHTML =
    heading("Analytics") +
    metrics() +
    charts() +
    '<section class="panel pad" id="feedback-stats">Loading feedback…</section>';
  const [s, rows] = await Promise.all([
    api("/analytics/feedback"),
    api("/analytics/suggestion-performance"),
  ]);
  $("#feedback-stats").innerHTML =
    `<h2>Suggestion performance</h2><div class="summary">${[
      ["Feedback received", s.total_feedback],
      ["Worked", s.successful_feedback],
      ["Didn’t work", s.failed_feedback],
      ["Success rate", s.total_feedback ? s.success_rate + "%" : "—"],
    ]
      .map(
        ([label, n]) =>
          `<div><small>${label}</small><strong>${n}</strong></div>`,
      )
      .join("")}</div>` +
    (rows.length
      ? rows
          .map(
            (r) =>
              `<div class="performance"><div>${esc(r.suggestion)}<small>${r.successful} worked · ${r.failed} didn’t work</small></div><progress max="100" value="${r.success_rate}"></progress><b>${r.success_rate}%</b></div>`,
          )
          .join("")
      : empty(
          "No feedback yet",
          "Rate a suggestion on a ticket to see how well it worked.",
        ));
}
function searchResults() {
  const results = filtered($("#lookup").value, false).slice(0, 10);
  $("#matches").innerHTML = links(results) || "<p>No tickets found.</p>";
}
function links(items, tab = "overview") {
  return items
    .map(
      (x) =>
        `<a class="match" href="#ticket/${x.id}/${tab}"><small>#${x.id}</small><b>${esc(x.title)}</b>${icon("ChevronRight", 16)}</a>`,
    )
    .join("");
}
function account() {
  const u = state.user;
  modal(
    "Workspace settings",
    `<h3>Account</h3><strong>${esc(u.name)}</strong><p>${esc(u.email)} · ${esc(pretty(u.role))}</p>
 <h3>Workspace</h3><p>${state.demo ? "Demo workspace · Changes reset on exit" : state.config.local ? "Local SQLite · BM25 search" : "PostgreSQL · Semantic search"}</p><p>${state.demo ? "Sample AI responses" : state.config.ai ? "Groq key configured" : "AI key not configured"}</p>
 <label>Activity chart range<select id="days-setting">${[7, 14, 30].map((d) => `<option value="${d}" ${d === state.period ? "selected" : ""}>Last ${d} days</option>`).join("")}</select></label>
 <div class="actions">${action("exit", state.demo ? (window.OMNI_PREVIEW ? "Reset demo" : "Exit demo") : "Sign out", "LogOut")}${action("save-settings", "Save changes", "", "btn primary")}</div>`,
  );
}
const controls = {
  menu: () => app.classList.toggle("menu"),
  login: () => auth(),
  register: () => auth(true),
  demo: () => {
    history.replaceState(null, "", location.pathname);
    start(true);
  },
  exit: logout,
  reveal: () => {
    const input = $("input[name=password]"),
      show = input.type === "password";
    input.type = show ? "text" : "password";
    $(".pass button").outerHTML = tool(
      "reveal",
      show ? "EyeOff" : "Eye",
      show ? "Hide password" : "Show password",
    );
  },
  refresh: async () => {
    await refresh();
    render();
    toast("Workspace refreshed");
  },
  close: () => dlg.close(),
  new: () => ticketForm(),
  clear: () => go("tickets"),
  csv,
  settings: account,
  profile: account,
  "save-settings": () => {
    state.period = +$("#days-setting").value;
    dlg.close();
    if ($("#days")) $(".activity").outerHTML = activity();
    toast("Preferences saved for this session");
  },
  alerts: () =>
    modal(
      "Notifications",
      "<p>Urgent tickets still awaiting resolution</p>" +
        (links(
          sorted().filter(
            (t) =>
              t.priority === "URGENT" &&
              !["RESOLVED", "CLOSED"].includes(t.status),
          ),
        ) || "<p>All caught up.</p>"),
    ),
  help: () =>
    modal(
      "Help & shortcuts",
      "<p>Create a ticket with a short subject and a description. Open it to change its status, check related issues or ask the AI assistant.</p><p>Record a resolution to make a fix available to future searches. Reopening a ticket keeps its previous note.</p><p>The activity chart counts creation dates and the latest known resolution date for tickets that remain resolved or closed. Older tickets with no resolution date appear only in totals.</p><hr><p><kbd>Ctrl K</kbd> &nbsp; Search all tickets</p><p><kbd>N</kbd> &nbsp; Create ticket</p><p><kbd>Esc</kbd> &nbsp; Close dialog</p>",
    ),
  search: () => {
    modal(
      "Search tickets",
      filterSearch("lookup") + '<div id="matches"></div>',
    );
    searchResults();
  },
};
document.addEventListener("click", async (e) => {
  const el = e.target.closest("button,a,[data-route],[data-action]");
  if (!el) return;
  const d = el.dataset;
  try {
    if (d.action) {
      if (el.disabled) return;
      el.disabled = true;
      try {
        await controls[d.action](el);
      } finally {
        el.disabled = false;
      }
    } else if (d.route) go(d.route);
    else if ("view" in d) go("tickets" + (d.view ? "/" + d.view : ""));
    else if (d.priority) go("tickets/" + d.priority);
    else if (d.page) {
      state.page += +d.page;
      list(state.route === "assistant");
    } else if (el.hash) {
      dlg.close();
      app.classList.remove("menu");
      if (location.hash === el.hash) render();
    }
  } catch (err) {
    showError(err);
  }
});
document.addEventListener("input", (e) => {
  const x = e.target;
  if (x.id === "lookup") searchResults();
  if (["query", "aiquery"].includes(x.id)) {
    state.query = x.value;
    state.page = 1;
    list(x.id === "aiquery");
  }
});
document.addEventListener("change", (e) => {
  const x = e.target;
  if (x.id === "days") {
    state.period = +x.value;
    $(".activity").outerHTML = activity();
  }
  if (["filter-priority", "filter-status", "sort"].includes(x.id)) {
    state[x.id.replace("filter-", "")] = x.value;
    state.page = 1;
    list();
    if (x.id !== "sort") {
      const selected =
        !state.priority && ["IN_PROGRESS", "RESOLVED"].includes(state.status)
          ? state.status
          : !state.status && state.priority === "important"
            ? "important"
            : "";
      const nav = "tickets" + (selected ? "/" + selected : "");
      document
        .querySelectorAll("[data-nav]")
        .forEach((a) => a.classList.toggle("active", a.dataset.nav === nav));
      history.replaceState(null, "", "#" + nav);
    }
  }
  if (x.id === "thread") loadThread(+x.value || null).catch(showError);
  if (x.id === "suggestion") $("#selected-suggestion").value = x.value;
});
document.addEventListener("submit", async (e) => {
  e.preventDefault();
  const form = e.target,
    btn = form.querySelector("button:not([type=button])");
  if (btn.disabled) return;
  const data = Object.fromEntries(new FormData(form));
  for (const key in data) if (key !== "password") data[key] = data[key].trim();
  const error = dlg.open
    ? $("#dialog .error")
    : $("#auth .error") || $("#page-error");
  if (error) error.textContent = "";
  btn.disabled = true;
  try {
    if (["register", "login"].includes(form.id)) {
      state.token = "";
      if (form.id === "register") await api("/auth/register", "POST", data);
      const token = await api(
        "/auth/login",
        "POST",
        new URLSearchParams({ username: data.email, password: data.password }),
      );
      state.token = token.access_token;
      try {
        sessionStorage.setItem("omni-session", state.token);
      } catch {}
      await start(false);
    } else if (form.id.startsWith("kb-")) await knowledgeSubmit(form.id, data);
    else if (form.id.startsWith("op-"))
      await platformSubmit(form.id.slice(3), data);
    else await ticketSubmit(form.id, data);
  } catch (err) {
    showError(err);
  } finally {
    btn.disabled = false;
  }
});
document.addEventListener("keydown", (e) => {
  if (!state.user) return;
  if (e.key === "Escape") app.classList.remove("menu");
  if (e.key === "Enter" && e.target.id === "lookup")
    return $("#matches a")?.click();
  if (dlg.open) return;
  if ((e.metaKey || e.ctrlKey) && e.key === "k") {
    e.preventDefault();
    controls.search();
  } else if (
    e.key === "n" &&
    !e.ctrlKey &&
    !e.metaKey &&
    !e.altKey &&
    !e.target.matches("input,textarea,select")
  )
    ticketForm();
});
window.addEventListener("hashchange", render);
