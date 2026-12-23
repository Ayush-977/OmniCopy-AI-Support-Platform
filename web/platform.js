const pct = (x) => (x * 100).toFixed(1) + "%";
const box = (title, body) =>
  `<section class="panel pad ops"><h2>${title}</h2>${body}</section>`;
const line = (a, b) =>
  `<div class="opline"><div>${a}</div><div>${b}</div></div>`;
const tiles = (values) =>
  `<div class="tiles">${values.map(([title, num, detail]) => `<section class="panel pad"><small>${title}</small><strong>${num}</strong><p>${detail}</p></section>`).join("")}</div>`;
function benchmarks() {
  const b = BENCH,
    auto = b.summary.find((s) => s.method === "Auto"),
    allCases = [...b.rows, ...b.challenge.rows],
    load = b.load;
  $("#content").innerHTML =
    heading("Benchmarks", action("benchFile", "Export results", "Download")) +
    tiles([
      ["Recall at 5", pct(auto.recall_at_5), "Automatic ranking"],
      ["MRR at 5", auto.mrr_at_5.toFixed(3), "First relevant match"],
      ["Queries", b.queries, `${b.corpus} synthetic tickets`],
      ["API p95", load.p95_ms + " ms", "Local read requests"],
    ]) +
    box(
      "Retrieval comparison",
      `<p>Each query has five relevant tickets. Precision and recall at five are equal in this test. Higher is better for both scores and MRR.</p>
 <div class="comparison"><div class="rankrow"><small>Ranking</small><small>Recall at 5</small><small>MRR</small><small>p95</small></div>
 ${b.summary.map((s) => `<div class="rankrow ${s.method == "Auto" ? "selected" : ""}"><b>${esc(s.method)}</b><div class="meter"><span><i style="width:${pct(s.recall_at_5)}"></i></span>${pct(s.recall_at_5)}</div><span>${s.mrr_at_5.toFixed(3)}</span><span>${s.p95_ms.toFixed(1)} ms</span></div>`).join("")}</div>
 <p>Auto uses semantic search for everyday language and blends keyword matches for codes. Timings cover warm ranking on one machine. They exclude database access and report generation.</p>`,
    ) +
    box(
      "Additional paraphrases",
      `<p>We tested 120 more ways to describe the same 24 issues after choosing the ranking method. These synthetic cases reuse the original ticket collection.</p>` +
        Object.entries(b.challenge.summary)
          .map(([name, score]) =>
            line(
              esc(name),
              pct(score.recall_at_5) +
                " recall · " +
                score.mrr_at_5.toFixed(3) +
                " MRR",
            ),
          )
          .join(""),
    ) +
    box(
      "Inspect a query",
      `<label>Test case<select id="caseSelect">${allCases
        .filter((r) => r.method == "Auto")
        .map((r, i) => `<option value="${i}">${esc(r.query)}</option>`)
        .join("")}</select></label><div id="hits"></div>`,
    ) +
    box(
      "Local API load test",
      `<p>${load.requests} authenticated reads · ${load.concurrency} concurrent clients · ${load.errors} errors · ${load.rps} requests per second</p><p>Median ${load.p50_ms} ms · p95 ${load.p95_ms} ms · p99 ${load.p99_ms} ms</p><p>PostgreSQL and Redis on loopback. Synthetic workloads measure retrieval and read latency only. Evaluate answer quality separately with human-reviewed outcomes.</p>`,
    );
  const select = $("#caseSelect");
  function change() {
    const r = allCases.filter((x) => x.method === "Auto")[+select.value];
    $("#hits").innerHTML =
      `<p>${+select.value < b.queries ? "Comparison" : "Additional paraphrase"} · Expected topic · ${esc(r.label)} · ${pct(r.recall_at_5)} recall</p>` +
      r.hits
        .map((key, i) =>
          line(
            `${i + 1}. ${esc(b.docs[key].text)}`,
            b.docs[key].label === r.label
              ? '<b class="good">Match</b>'
              : "Miss",
          ),
        )
        .join("");
  }
  select.onchange = change;
  change();
}
function citations(ids = []) {
  return ids
    .map((id) =>
      state.tickets.some((t) => t.id === +id)
        ? `<a class="link" href="#ticket/${+id}">Ticket #${+id}</a>`
        : "Source unavailable",
    )
    .join(" · ");
}
function assessment(a) {
  if (!a) return "";
  return `<section class="assessment"><b>Cause · ${esc(a.cause)}</b><div>${+a.supported} of ${+a.total} checks supported by the evidence</div>${a.conflicts.map((c) => `<p>${esc(c)}</p>`).join("")}${a.questions?.length ? `<details><summary>Missing details</summary>${a.questions.map((q) => `<p>${esc(q)}</p>`).join("")}</details>` : ""}${citations(a.sources)}</section>`;
}
const audit = (rows) =>
  box(
    "Recent activity",
    rows
      .map((r) =>
        line(
          `${esc(r.action)} ${r.ticket_id ? "· #" + r.ticket_id : ""} · User #${r.actor}`,
          timeLabel(r.created_at),
        ),
      )
      .join("") || "<p>No activity recorded yet.</p>",
  );
async function operations() {
  const el = $("#content"),
    { runs, reviews, audit: records } = await api("/operations");
  if (!el.isConnected) return;
  const calls = runs.flatMap((r) => r.stats.calls || []),
    tokens = calls.reduce((a, c) => a + (c.input || 0) + (c.output || 0), 0);
  const cost =
    calls.length && calls.every((c) => c.usd != null)
      ? "$" + calls.reduce((a, c) => a + c.usd, 0).toFixed(5)
      : "—";
  const data = reviews.map((r) => r.review);
  el.innerHTML =
    heading("AI operations", action("outcomes", "Export reviews", "Download")) +
    (state.demo
      ? box(
          "Demo workspace",
          "<p>Reports here are scripted examples. Resolve a sample ticket and choose Review actual fix in its report to try outcome tracking. Live accounts include model timing and token usage.</p>",
        )
      : "") +
    tiles([
      ["Recent runs", runs.length, "Up to 100 reports and chats"],
      [
        "Reported tokens",
        calls.length ? tokens.toLocaleString() : "—",
        "Input and output",
      ],
      [
        "Estimated cost",
        cost,
        cost === "—"
          ? "Pricing or usage unavailable"
          : "Configured model prices",
      ],
      ["Reviewed fixes", data.length, "Latest 500 outcomes"],
    ]) +
    box(
      "Runs",
      runs
        .map(
          (
            r,
          ) => `<details class="run"><summary>#${r.ticket_id} · ${esc(r.stage)} · ${pretty(r.state)} · ${timeLabel(r.created_at)}</summary><p>${esc(r.stats.prompt)} · ${r.stats.elapsed_ms ?? "—"} ms · ${r.stats.retrieved?.length ? citations(r.stats.retrieved) : "No retrieved sources"}</p>
 ${(r.stats.calls || []).map((c) => line(`${esc(pretty(c.stage))} · ${esc(c.model)} · attempt ${c.attempt}`, `${esc(c.error || (c.input ?? "—") + " in / " + (c.output ?? "—") + " out")} · ${c.ms} ms`)).join("")}
 <a class="link" href="#ticket/${r.ticket_id}/${r.stage === "Chat" ? "chat" : "report"}">Open ticket</a></details>`,
        )
        .join("") ||
        "<p>Generate a report or start a conversation to see usage and timing.</p>",
    ) +
    box(
      "Evidence strength and outcomes",
      `<p>Correct leading causes by evidence level under the current scoring rules. Earlier scores and unknown outcomes are excluded.</p>` +
        ["LOW", "MEDIUM", "HIGH"]
          .map((level) => {
            const rows = data.filter(
                (r) =>
                  r.rubric === "evidence-v2" &&
                  r.level === level &&
                  r.cause !== "unknown",
              ),
              correct = rows.filter((r) => r.cause === "correct").length;
            return line(
              pretty(level),
              rows.length
                ? `${correct} / ${rows.length} · ${pct(correct / rows.length)}`
                : "Awaiting reviews",
            );
          })
          .join("") +
        data
          .map((r) =>
            line(
              esc(r.suggested || "No proposed check matched"),
              esc(r.actual),
            ),
          )
          .join(""),
    ) +
    audit(records);
  controls.outcomes = () =>
    download(
      JSON.stringify(reviews, null, 2),
      "reviewed-outcomes.json",
      "application/json",
    );
  if (runs.some((r) => ["running", "queued"].includes(r.state)))
    setTimeout(() => {
      if (el.isConnected && state.route === "operations" && !dlg.open)
        operations().catch(showError);
    }, 4000);
}
const opbutton = (key, id, label) =>
  `<button type="button" class="link" data-action="${key}" data-id="${id}">${label}</button>`;
async function team() {
  const el = $("#content"),
    d = await api("/team");
  if (!el.isConnected) return;
  if (!d.role) {
    el.innerHTML =
      heading("Team workspace") +
      box(
        "Work together",
        `<p>Create a team or use an invitation. Tickets stay private until you share them.</p><div class="row wrap">${action("createTeam", "Create team", "Plus", "btn primary")}${action("joinTeam", "Join team", "Link")}</div>`,
      );
    return;
  }
  const admin = d.role === "ADMIN";
  state.team = d;
  const shared = new Set(d.queue.map((t) => t.id));
  el.innerHTML =
    heading(
      esc(d.name),
      state.demo
        ? ""
        : admin
          ? action("inviteTeam", "Invite member", "Plus")
          : action("leaveTeam", "Leave team"),
    ) +
    box(
      "Team queue · " + pretty(d.role),
      d.queue
        .map(
          (
            t,
          ) => `<details class="run"><summary>#${t.id} · ${esc(t.title)} · ${pretty(t.status)}</summary><p class="prose">${esc(t.description)}</p><p>${esc(t.resolution)}</p>
 <div class="row wrap">${t.assigned_to ? "Assigned to #" + t.assigned_to : "Unassigned"} ${admin ? opbutton("assignTeam", t.id, "Assign") : ""} ${admin || t.assigned_to === state.user.id ? opbutton("workTeam", t.id, "Update status") : ""}</div></details>`,
        )
        .join("") || "<p>Shared and assigned tickets will appear here.</p>",
    ) +
    box(
      "Your tickets",
      `<p>Sharing gives admins and assigned agents access to the ticket and resolution. Conversations and reports stay private.</p>` +
        state.tickets
          .map((t) =>
            line(
              `#${t.id} · ${esc(t.title)}`,
              opbutton(
                shared.has(t.id) ? "privateTeam" : "shareTeam",
                t.id,
                shared.has(t.id) ? "Stop sharing" : "Share with team",
              ),
            ),
          )
          .join(""),
    ) +
    (admin
      ? box(
          "Members",
          d.members
            .map((m) =>
              line(
                `${esc(m.name)} · #${m.id} · ${pretty(m.role)}`,
                state.demo || m.role === "ADMIN"
                  ? ""
                  : opbutton("removeTeam", m.id, "Remove"),
              ),
            )
            .join(""),
        ) + audit(d.audit)
      : "");
}
function opform(id, title, fields, button = "Save") {
  modal(title, `<form id="op-${id}">${fields}${submit(button)}</form>`);
}
Object.assign(controls, {
  benchFile: () =>
    download(
      JSON.stringify(BENCH, null, 2),
      "omnicopy-benchmark.json",
      "application/json",
    ),
  createTeam: () =>
    opform(
      "create",
      "Create a team",
      '<label>Team name<input required name="name" minlength="2" maxlength="100"></label>',
      "Create team",
    ),
  joinTeam: () =>
    opform(
      "join",
      "Join a team",
      '<label>Invitation code<input required name="code"></label>',
      "Join team",
    ),
  inviteTeam: () =>
    opform(
      "invite",
      "Invite a member",
      `<label>Role<select name="role">${options(["AGENT", "CUSTOMER"])}</select></label>`,
      "Create invitation",
    ),
  assignTeam: (el) =>
    opform(
      "assign/" + el.dataset.id,
      "Assign ticket",
      `<label>Agent<select name="agent_id"><option value="">Unassigned</option>${state.team.members
        .filter((m) => m.role !== "CUSTOMER")
        .map(
          (m) => `<option value="${m.id}">${esc(m.name)} · #${m.id}</option>`,
        )
        .join("")}</select></label>`,
    ),
  workTeam: (el) =>
    opform(
      "work/" + el.dataset.id,
      "Update shared ticket",
      `<label>Status<select name="status">${options(["IN_PROGRESS", "PENDING", "RESOLVED"])}</select></label><label>Resolution (required to resolve)<textarea name="resolution" maxlength="10000"></textarea></label>`,
    ),
  removeTeam: (el) =>
    opform(
      "members/" + el.dataset.id,
      "Remove team member",
      "<p>Their access and assignments will be removed.</p>",
      "Remove",
    ),
  leaveTeam: () =>
    opform(
      "members/" + state.user.id,
      "Leave team",
      "<p>Your shared tickets will become private.</p>",
      "Leave team",
    ),
  shareTeam: (el) =>
    opform(
      "share/" + el.dataset.id + "?enabled=true",
      "Share this ticket?",
      "<p>Team admins and assigned agents can read the description, change status and record a resolution.</p>",
      "Share ticket",
    ),
  privateTeam: (el) =>
    opform(
      "share/" + el.dataset.id + "?enabled=false",
      "Stop sharing?",
      "<p>This removes the current team assignment.</p>",
      "Stop sharing",
    ),
  clarify: async () => {
    const { questions } = await api("/tickets/" + state.id + "/diagnosis");
    if (!questions.length) return toast("The key details are already present.");
    opform(
      "clarify",
      "Add diagnostic details",
      `<p>Keep secrets out. Saving new details clears the previous report.</p>${questions.map((q, i) => `<label>${esc(q)}<textarea rows="2" name="q${i}" maxlength="800"></textarea></label>`).join("")}`,
      "Update ticket",
    );
  },
  queueReport: async () => {
    await api("/tickets/" + state.id + "/jobs", "POST");
    go("operations");
  },
  reviewFix: () =>
    opform(
      "review",
      "Compare with the actual fix",
      `<p>${esc(current().resolution)}</p><label>Which check helped?<select name="step"><option value="">None matched</option>${state.report.suggestions.initial_steps.map((s) => `<option value="${s.step_number}">${s.step_number}. ${esc(s.suggestion.action)}</option>`).join("")}</select></label><label>Was the leading cause correct?<select name="cause">${options(["unknown", "correct", "incorrect"])}</select></label><label>Were the claims grounded in the evidence?<select name="grounded">${options(["unknown", "yes", "no"])}</select></label><label>Unsupported check numbers, separated by commas<input name="unsupported" placeholder="Optional"></label>`,
      "Save review",
    ),
});
async function platformSubmit(id, data) {
  if (id === "clarify") {
    const t = current(),
      answers = Object.entries(data)
        .filter(([, v]) => v)
        .map(
          ([k, v]) =>
            dlg.querySelector('[name="' + k + '"]').parentNode.textContent +
            " " +
            v,
        );
    if (!answers.length) throw Error("Add at least one answer.");
    const description = [t.description, ...answers].join("\n");
    if (description.length > 10000)
      throw Error("Shorten the description to 10,000 characters.");
    await api("/tickets/" + t.id, "PATCH", {
      title: t.title,
      priority: t.priority,
      description,
    });
  } else if (id === "review") {
    await api("/tickets/" + state.id + "/review", "POST", {
      ...data,
      step: +data.step || null,
      run_id: state.report.run_id,
      unsupported: data.unsupported
        ? data.unsupported.split(",").map(Number)
        : [],
    });
    dlg.close();
    return toast("Review saved in AI operations");
  } else {
    let method = "POST",
      path = "/team/" + id;
    if (id === "create") path = "/team";
    if (id.startsWith("members/")) method = "DELETE";
    if (/^(assign|work|share)\//.test(id)) method = "PUT";
    if ("agent_id" in data) data.agent_id = +data.agent_id || null;
    const response = await api(path, method, data);
    if (id === "invite")
      return modal(
        "Single-use invitation",
        `<p>Send this code privately. It expires in 24 hours.</p><input readonly value="${esc(response.code)}" aria-label="Invitation code">`,
      );
  }
  dlg.close();
  await refresh();
  render();
}
