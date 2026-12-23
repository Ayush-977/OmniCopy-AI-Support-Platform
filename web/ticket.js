const current = () => state.tickets.find((t) => t.id === state.id);
const submit = (label, cls = "primary") =>
  `<div class="actions">${action("close", "Cancel")}<button class="btn ${cls}">${label}</button></div>`;
function ticketForm(t = null) {
  modal(
    t ? "Edit ticket" : "New ticket",
    `<form id="${t ? "edit" : "create"}">
 <label>Subject<input name="title" placeholder="Summarize the issue" required minlength="3" maxlength="255" value="${esc(t?.title)}"></label>
 <label>Description<textarea name="description" rows="6" minlength="10" maxlength="10000" required placeholder="What happened? Include steps to reproduce and any error messages.">${esc(t?.description)}</textarea></label>
 <label>Priority<select name="priority"><option value="">Assign automatically</option>${options(Object.keys(colors), t?.priority)}</select></label>
 <small>${t ? "Changing the subject or description clears the saved AI report." : "Leave out passwords, access tokens and personal data."}</small>
 ${submit(t ? "Save changes" : "Create ticket")}</form>`,
  );
}
Object.assign(controls, {
  edit: () => ticketForm(current()),
  delete: () =>
    modal(
      "Delete ticket #" + state.id + "?",
      `<form id="delete"><p>This permanently removes the ticket, its conversations, feedback and saved report.</p>${submit("Delete ticket", "danger")}</form>`,
    ),
  status: () =>
    modal(
      "Update status",
      `<form id="status"><label>Ticket status<select name="status">${options(
        statuses.filter((x) => x !== "RESOLVED"),
        current().status,
      )}</select></label><p>Use Resolve ticket to record a fix.</p>${submit("Update status")}</form>`,
    ),
  resolve: () =>
    modal(
      "Record resolution",
      `<form id="resolve"><label>What fixed the issue?<textarea rows="6" name="resolution" maxlength="10000" required placeholder="Describe the fix and how you verified it.">${esc(current().resolution)}</textarea></label>${submit("Save resolution")}</form>`,
    ),
  similar: async () => {
    const t = current(),
      q = (t.title + " " + t.description).slice(0, 2000);
    const matches = await api(
      "/tickets/search/similar?limit=6&query=" + encodeURIComponent(q),
    );
    const tickets = matches
      .filter((x) => +x.ticket_id !== t.id)
      .map((x) => state.tickets.find((i) => i.id === +x.ticket_id))
      .filter(Boolean)
      .slice(0, 5);
    $("#similar").innerHTML =
      links(tickets) || "<p>No related tickets found.</p>";
  },
  generate: generateReport,
  json: () =>
    download(
      JSON.stringify(state.report, null, 2),
      "incident-" + state.id + ".json",
      "application/json",
    ),
  feedback: feedbackForm,
  newchat: () => loadThread(null),
});
async function ticketSubmit(form, data) {
  if (form === "chat") return sendMessage(data.message);
  if (form === "create" || form === "edit") {
    if (data.title.length < 3 || data.description.length < 10)
      throw Error(
        "Enter at least 3 characters for the subject and 10 for the description.",
      );
  }
  if (form === "resolve" && !data.resolution)
    throw Error("Enter a resolution note.");
  if (form === "feedback") {
    if (!data.selected_suggestion)
      throw Error("Enter the suggestion you tried.");
    data.worked = data.worked === "yes";
    await api("/tickets/" + state.id + "/feedback", "POST", data);
    dlg.close();
    toast("Feedback recorded");
    return;
  }
  const id = state.id;
  const path =
    "/tickets" +
    (form === "create" ? "" : "/" + id) +
    (["status", "resolve"].includes(form) ? "/" + form : "");
  if (data.priority === "") data.priority = null;
  const t = await api(
    path,
    { delete: "DELETE", edit: "PATCH", status: "PATCH" }[form] || "POST",
    data,
  );
  state.tickets = state.tickets.filter(
    (x) => x.id !== (form === "create" ? t.id : id),
  );
  if (form !== "delete") state.tickets.unshift(t);
  counts();
  dlg.close();
  toast(
    {
      delete: "Ticket deleted",
      create: "Ticket created",
      edit: "Changes saved",
      status: "Status updated",
      resolve: "Resolution saved",
    }[form],
  );
  go(form === "delete" ? "tickets" : "ticket/" + t.id);
}
async function ticketPage() {
  const t = current();
  if (!t) {
    $("#content").innerHTML = empty(
      "Ticket unavailable",
      "It may have been removed or belong to another workspace.",
      '<a class="btn" href="#tickets">Back to tickets</a>',
    );
    return;
  }
  state.report = null;
  const tabs = [
    ["overview", "Overview", "FileText"],
    ["report", "AI report", "Sparkles"],
    ["chat", "Conversation", "MessageSquare"],
    ["feedback", "Feedback", "ThumbsUp"],
  ];
  $("#content").innerHTML =
    `<div class="crumb row"><a class="row" href="#tickets">${icon("ArrowLeft", 16)} Tickets</a> / #${t.id}</div>
 <div class="heading row between"><h1>${esc(t.title)}</h1><div class="row">${action("edit", "Edit", "Pencil")}${action("resolve", t.status === "RESOLVED" ? "Edit resolution" : "Resolve ticket", "CircleCheck", "btn primary")}</div></div>
 <div class="detail"><section class="panel"><div class="tabs">${tabs.map(([path, name, ico]) => `<a class="${state.tab === path ? "chosen" : ""}" href="#ticket/${t.id}/${path}">${icon(ico, 16)}${name}</a>`).join("")}</div><div class="pad" id="tab"></div></section>
 <div class="ticket-rail"><section class="panel pad metadata"><h2>Ticket details</h2><div class="between row">Status ${statusPill(t.status)}</div><div class="between row">Priority ${priorityMark(t.priority)}</div>${action("status", "Change status", "RefreshCw")}<hr><small>Created</small>${timeLabel(t.created_at)}<small>Updated</small>${timeLabel(t.updated_at)}<small>Created by</small>${esc(state.user.name)}${t.assigned_to ? "<small>Assigned to</small>User #" + t.assigned_to : ""}<hr>${action("delete", "Delete ticket", "Trash2", "link red")}</section></div></div>`;
  const tab = $("#tab");
  tab.innerHTML = "<p>Loading…</p>";
  if (state.tab === "chat") return chatTab();
  if (["report", "feedback"].includes(state.tab)) {
    try {
      const saved = await api("/tickets/" + t.id + "/report");
      if (!tab.isConnected) return;
      state.report = saved;
    } catch (error) {
      if (tab.isConnected)
        tab.innerHTML = empty(
          "Report unavailable",
          "Refresh the workspace to try again.",
          action("refresh", "Refresh", "RefreshCw"),
        );
      throw error;
    }
    if (state.tab === "report") reportTab();
    else
      tab.innerHTML = empty(
        "Did a suggestion help?",
        "Record the result to improve future recommendations.",
        action("feedback", "Give feedback", "ThumbsUp", "btn primary"),
        "ThumbsUp",
      );
    return;
  }
  tab.innerHTML = `<h2>Issue description</h2><p class="prose">${esc(t.description)}</p>${t.resolution ? `<div class="resolution"><h2>${t.status === "RESOLVED" ? "Resolution" : "Previous resolution"}</h2><p class="prose">${esc(t.resolution)}</p></div>` : ""}<hr>
 ${state.demo ? "" : action("clarify", "Check for missing details", "ListChecks") + "<hr>"}
 <div class="row between wrap"><h2>Similar tickets</h2>${action("similar", "Find matches", "TextSearch")}</div><div id="similar"><p>Search your ticket history for related issues.</p></div>`;
}
function feedbackForm() {
  const s = state.report?.suggestions;
  const actions = s
    ? [...(s.initial_steps || []), ...(s.further_investigation || [])]
        .map((x) => x.suggestion?.action)
        .filter(Boolean)
    : [];
  modal(
    "Suggestion feedback",
    `<form id="feedback">
 ${actions.length ? `<label>From the latest report<select id="suggestion"><option value="">Choose a suggestion</option>${actions.map((a) => `<option value="${esc(a)}">${esc(a)}</option>`).join("")}</select></label>` : ""}
 <label>Suggestion you tried<textarea id="selected-suggestion" required name="selected_suggestion" maxlength="5000" rows="3"></textarea></label>
 <label>Did it work?<select name="worked" required><option value="">Choose result</option><option value="yes">Yes, it worked</option><option value="no">No, it didn’t</option></select></label>
 <label>Comments (optional)<textarea name="comments" rows="3" maxlength="2000"></textarea></label>${submit("Submit feedback")}</form>`,
  );
}
function bubble(m) {
  return `<div class="message ${m.role === "user" ? "mine" : ""}"><small>${m.role === "user" ? "You" : "OmniCopy AI"}</small><div class="prose">${esc(m.content)}</div></div>`;
}
async function chatTab() {
  const threads = await api("/tickets/" + state.id + "/conversations");
  $("#tab").innerHTML =
    `<div class="row thread"><select aria-label="Conversation history" id="thread"><option value="">New conversation</option>${threads.map((c) => `<option value="${c.id}">${esc(c.title || "Conversation #" + c.id)}</option>`).join("")}</select>${tool("newchat", "Plus", "New conversation")}</div>${aiNotice()}
 <div id="messages" aria-live="polite"></div>
 <form id="chat" class="row"><textarea required rows="2" maxlength="5000" placeholder="Ask about this ticket…" aria-label="Chat message" name="message"></textarea><button class="btn primary" aria-label="Send message" ${state.config.ai ? "" : "disabled"}>${icon("Send")}</button></form>`;
  await loadThread(state.thread || threads[0]?.id || null);
}
async function loadThread(id) {
  state.thread = id;
  $("#thread").value = id || "";
  const root = $("#messages");
  root.innerHTML = "<p>Loading conversation…</p>";
  const messages = id ? (await api("/conversations/" + id)).messages : [];
  if (state.thread !== id || !root.isConnected) return;
  root.innerHTML = messages.length
    ? messages.map(bubble).join("")
    : empty(
        "Ask about this ticket",
        "Try “What should I check first?”",
        "",
        "Sparkles",
      );
  root.scrollTop = root.scrollHeight;
}
async function sendMessage(message) {
  if (!message) throw Error("Enter a message first.");
  const root = $("#messages"),
    input = $("#chat textarea"),
    thread = $("#thread"),
    newChat = $('[data-action="newchat"]');
  input.disabled = thread.disabled = newChat.disabled = true;
  root.querySelector(".empty")?.remove();
  root.insertAdjacentHTML(
    "beforeend",
    bubble({ role: "user", content: message }) +
      bubble({ role: "assistant", content: "Thinking…" }),
  );
  const output = root.lastElementChild.lastElementChild;
  let text = "";
  root.scrollTop = root.scrollHeight;
  try {
    const res = await api(
      "/tickets/" + state.id + "/chat",
      "POST",
      { message, conversation_id: state.thread },
      (event, payload) => {
        if (event === "chat_delta") {
          text += payload.delta;
          output.textContent = text;
          root.scrollTop = root.scrollHeight;
        }
      },
    );
    if (!state.thread)
      thread.add(new Option(message.slice(0, 100), res.conversation_id), 1);
    state.thread = res.conversation_id;
    thread.value = state.thread;
    output.textContent = res.reply;
    input.value = "";
    root.scrollTop = root.scrollHeight;
  } catch (e) {
    output.textContent =
      "Response interrupted. Check conversation history before retrying.";
    throw e;
  } finally {
    input.disabled = thread.disabled = newChat.disabled = false;
    input.focus();
  }
}
