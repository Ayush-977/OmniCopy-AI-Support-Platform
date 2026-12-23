// Disposable examples for the preview. No account, storage, network or model calls.
function exampleWorkspace() {
  const user = {
    id: 1,
    name: "Arjun Mehta",
    email: "arjun@example.com",
    role: "CUSTOMER",
  };
  const subjects = [
    "Unable to sign in with Google SSO",
    "API requests timing out on production",
    "Dashboard not loading after update",
    "Email notifications delayed",
    "Export to CSV missing columns",
    "Billing page shows duplicate invoice",
    "Workspace invitation link expired",
    "Search results are slow to load",
    "Mobile app crashes on launch",
    "Password reset email not received",
    "Webhook events arriving twice",
    "File upload stuck at 99%",
    "Incorrect timezone on reports",
    "Missing insights in weekly digest",
    "Unable to sync new contacts",
    "Project permissions not updating",
    "Calendar integration disconnected",
    "PDF export shows blank pages",
    "Cannot update profile picture",
    "Support widget not displaying",
    "Data import fails on large files",
    "Missing team activity logs",
    "Unable to save custom filter",
    "Reports showing stale data",
    "Customer list fails to refresh",
    "Dark theme preference resets",
    "Shared dashboard link unavailable",
    "Desktop notifications not appearing",
    "Scheduled report not delivered",
    "Mobile navigation overlaps header",
  ];
  const descriptions = [
    "When I select Continue with Google, the browser returns to the sign-in page without an error. This started this morning and affects two members of the design team.",
    "Production requests are returning 504 responses after 30 seconds. The staging environment is responding normally. The issue started shortly after the latest release.",
    "After the latest browser update, the overview stays blank. Reloading the page does not change it.",
    "Messages for new tickets are arriving about 20 minutes after the event. Other emails are on time.",
    "The exported CSV has the correct number of rows, but the priority and owner columns are missing.",
  ];
  const created = [5, 8, 6, 11, 7, 9, 14, 10, 12, 8, 10, 16, 11, 15];
  const resolved = [2, 3, 2, 6, 4, 5, 9, 6, 8, 4, 5, 9, 7, 10];
  const now = Date.now(),
    items = [],
    feedback = [],
    conversations = [],
    reports = {};
  const date = (d, minute) => {
    const t = new Date(now);
    t.setDate(t.getDate() - d);
    t.setHours(0, 0, 0, 0);
    return new Date(Math.min(now, t.getTime() + minute * 60000)).toISOString();
  };
  const todayMins = new Date(now).getHours() * 60 + new Date(now).getMinutes();
  let next = 1085;
  for (let d = 0; d < 14; d++) {
    let done = resolved[13 - d];
    for (let j = 0; j < created[13 - d]; j++) {
      const i = items.length,
        ix = i < 30 ? i : (i * 13) % 30;
      const finished =
        d === 0 ? [2, 4, 5, 7, 8, 9, 10, 11, 12, 14].includes(j) : j < done;
      const status = finished
        ? "RESOLVED"
        : i % 3 === 1
          ? "IN_PROGRESS"
          : i % 5 === 3
            ? "PENDING"
            : "OPEN";
      const priority = [
        "HIGH",
        "URGENT",
        "MEDIUM",
        "LOW",
        "MEDIUM",
        "LOW",
        "HIGH",
        "MEDIUM",
        "LOW",
        "MEDIUM",
        "HIGH",
        "MEDIUM",
        "MEDIUM",
        "LOW",
        "LOW",
      ][i % 15];
      const minute =
        d === 0
          ? Math.max(
              0,
              todayMins -
                [
                  2, 12, 28, 43, 65, 90, 119, 156, 205, 245, 270, 300, 380, 430,
                  470,
                ][j],
            )
          : 1100 - 40 * j;
      const updated = date(d, minute);
      const title =
        subjects[ix] +
        (i >= 30
          ? " · " +
            ["Design", "Engineering", "Sales", "Operations"][
              Math.floor(i / 30) - 1
            ]
          : "");
      items.push({
        id: next - i,
        title,
        description:
          descriptions[ix] ||
          title +
            ". The issue is reproducible on two different browsers and started after the latest workspace update.",
        created_by: 1,
        status,
        priority,
        created_at: date(d, Math.max(0, minute - (finished ? 87 : 10))),
        updated_at: updated,
        resolved_at: finished ? updated : null,
        resolution: finished
          ? ix === 2
            ? "Cleared outdated browser data and verified the new dashboard loads."
            : "Restored the previous workspace configuration and confirmed the issue was resolved with the requester."
          : null,
      });
    }
  }
  for (let i = 0; i < 12; i++)
    feedback.push({
      ticket_id: items[i + 3].id,
      worked: i % 4 !== 2,
      selected_suggestion: [
        "Check the service status page",
        "Compare browser versions",
        "Review recent changes",
        "Verify workspace settings",
        "Check delivery logs",
      ][i % 5],
    });
  function stats(group) {
    const total = group.length,
      ok = group.filter((x) => x.worked).length;
    return {
      total_feedback: total,
      successful_feedback: ok,
      failed_feedback: total - ok,
      successful: ok,
      failed: total - ok,
      success_rate: total ? Math.round((ok * 100) / total) : 0,
    };
  }
  const shared = new Set([1085, 1084, 1083]),
    reviews = new Map(),
    members = [
      { ...user, role: "ADMIN" },
      { id: 2, name: "Maya Rao", role: "AGENT" },
    ];
  const library = sampleLibrary();
  const audit = [];
  function event(action, ticket_id) {
    audit.unshift({
      actor: 1,
      action,
      ticket_id,
      created_at: new Date().toISOString(),
    });
  }
  async function request(path, method, data, emit, signal) {
    const [_, area, id, action] = path.split("/");
    if (area === "knowledge") return library.request(path, method, data);
    if (area === "team") {
      if (method === "GET")
        return {
          role: "ADMIN",
          name: "Sample support team",
          queue: items.filter((t) => shared.has(t.id)),
          members,
          audit,
        };
      const tid = Number(action?.split("?")[0]),
        t = items.find((t) => t.id === tid);
      if (!t) throw Error("Unavailable in this demo");
      if (id === "share") {
        if (path.endsWith("=true")) shared.add(tid);
        else {
          shared.delete(tid);
          t.assigned_to = null;
        }
      }
      if (id === "assign") t.assigned_to = data.agent_id;
      if (id === "work") {
        if (data.status === "RESOLVED" && !data.resolution)
          throw Error("Record a resolution first.");
        t.status = data.status;
        if (t.status === "RESOLVED") t.resolution = data.resolution;
        t.updated_at = new Date().toISOString();
        t.resolved_at = t.status === "RESOLVED" ? t.updated_at : null;
        reviews.delete(tid);
      }
      event(id, tid);
      return {};
    }
    if (area === "operations")
      return {
        runs: Object.entries(reports).map(([ticket_id, r]) => ({
          ticket_id: +ticket_id,
          state: "complete",
          stage: "Sample report",
          created_at: r.generated_at,
          stats: { prompt: "Scripted example", calls: [] },
        })),
        reviews: [...reviews.values()],
        audit,
      };
    if (area === "config") return { ai: true, local: true };
    if (area === "auth") return user;
    if (area === "analytics") {
      if (id === "feedback") return stats(feedback);
      if (id === "suggestion-performance")
        return [...new Set(feedback.map((x) => x.selected_suggestion))].map(
          (suggestion) => ({
            suggestion,
            ...stats(
              feedback.filter((x) => x.selected_suggestion === suggestion),
            ),
          }),
        );
    }
    if (area === "conversations")
      return conversations.find((c) => c.id === +id);
    if (area !== "tickets") throw Error("Unavailable in preview");
    const time = new Date().toISOString();
    if (!id) {
      if (method === "GET") return [...items];
      const t = {
        ...data,
        id: ++next,
        created_by: 1,
        priority:
          data.priority ||
          (/outage|critical/i.test(data.title) ? "URGENT" : "MEDIUM"),
        status: "OPEN",
        created_at: time,
        updated_at: time,
      };
      items.unshift(t);
      return t;
    }
    if (id === "search") {
      const terms =
        new URLSearchParams(path.split("?")[1])
          .get("query")
          .toLowerCase()
          .match(/\w{4,}/g) || [];
      return items
        .filter((x) =>
          terms.some((word) => x.title.toLowerCase().includes(word)),
        )
        .slice(0, 6)
        .map((x) => ({ ticket_id: String(x.id) }));
    }
    const t = items.find((x) => x.id === +id);
    if (!t) throw Error("Ticket not found");
    if (method === "DELETE") {
      items.splice(items.indexOf(t), 1);
      shared.delete(+id);
      delete reports[id];
      reviews.delete(+id);
      for (let i = feedback.length - 1; i >= 0; i--)
        if (feedback[i].ticket_id === +id) feedback.splice(i, 1);
      return {};
    }
    if (action === "review") {
      const r = reports[id],
        checks = Object.fromEntries(
          r.suggestions.initial_steps.map((s) => [
            s.step_number,
            s.suggestion.action,
          ]),
        );
      if (data.unsupported.some((k) => !checks[k]))
        throw Error("Check the step numbers.");
      reviews.set(+id, {
        ticket_id: +id,
        review: {
          ...data,
          version: "demo",
          rubric: "evidence-v2",
          level: r.confidence.level,
          actual: t.resolution,
          suggested: checks[data.step],
          checks,
        },
      });
      event("review", +id);
      return {};
    }
    if (action === "report") return reports[id] || null;
    if (action === "feedback") {
      feedback.push({ ...data, ticket_id: t.id });
      return {};
    }
    if (action === "conversations")
      return conversations.filter((x) => x.ticket_id === t.id);
    async function wait() {
      await new Promise((r) => setTimeout(r, 280));
      signal.throwIfAborted();
    }
    if (action === "chat") {
      const c = conversations.find((x) => x.id === data.conversation_id) || {
        title: data.message,
        id: conversations.length + 1,
        ticket_id: t.id,
        messages: [],
      };
      if (!data.conversation_id) conversations.unshift(c);
      const hit = library.find(data.message + " " + t.title)[0];
      const reply = hit
        ? "Sample reference · " +
          hit.title +
          " · Section " +
          hit.section +
          "\n\n" +
          hit.excerpt
        : "Sample reply for “" +
          t.title +
          "”\n\nStart by recording the exact time and any visible error. Does this affect one person or the whole workspace?";
      for (const delta of reply.match(/[\s\S]{1,34}/g)) {
        await wait();
        emit("chat_delta", { delta });
      }
      c.messages.push(
        { role: "user", content: data.message },
        { role: "assistant", content: reply },
      );
      return { conversation_id: c.id, messages: [...c.messages], reply };
    }
    if (action === "suggestions") {
      for (const message of [
        "Reviewing sample ticket…",
        "Preparing example report…",
      ]) {
        await wait();
        emit("progress", { message });
      }
      const report = sampleReport(t, time, library);
      emit("suggestion_snapshot", {
        snapshot: report.suggestions.incident_summary,
      });
      await wait();
      event("sample report", +id);
      reviews.delete(+id);
      return (reports[id] = report);
    }
    if (method === "GET") return t;
    if (action === "resolve") {
      t.resolved_at = time;
      t.status = "RESOLVED";
    } else if (action === "status" && data.status !== "CLOSED")
      t.resolved_at = null;
    else if (!action) {
      if (t.title !== data.title || t.description !== data.description)
        delete reports[id];
      data.priority ||= "MEDIUM";
    }
    reviews.delete(+id);
    Object.assign(t, data, { updated_at: time });
    return t;
  }
  if (window.OMNI_PREVIEW)
    reports[1085] = sampleReport(items[0], new Date().toISOString(), library);
  return { request };
}

// The first ticket demonstrates how the finished report reads. Other tickets
// use a generic template so custom demo text never acquires invented facts.
function sampleReport(ticket, time, library) {
  const sso =
    ticket.id === 1085 &&
    ticket.title === "Unable to sign in with Google SSO" &&
    ticket.description ===
      "When I select Continue with Google, the browser returns to the sign-in page without an error. This started this morning and affects two members of the design team.";
  const entry = (suggestion, reason, status = "UNVERIFIED") => ({
    suggestion,
    status,
    reason,
  });
  const step = (
    position,
    action,
    expected_result,
    if_result_positive,
    if_result_negative,
    reason,
    priority = "MEDIUM",
  ) => ({
    step_number: position,
    ...entry(
      {
        action,
        expected_result,
        if_result_positive,
        if_result_negative,
        priority,
      },
      reason,
      sso ? "SUPPORTED" : "UNVERIFIED",
    ),
  });
  const suggestions = sso
    ? {
        incident_summary:
          "Two members of the design team have been unable to sign in since this morning. Selecting “Continue with Google” returns them to the sign-in page without an error message.",
        initial_steps: [
          step(
            1,
            "Try signing in from a fresh browser profile",
            "The workspace opens after Google sign-in.",
            "Compare the original profile’s cookie settings and extensions with the fresh profile.",
            "Note the time of the attempt and check the corresponding sign-in event in step 2.",
            "A fresh profile helps isolate browser state without deleting the user’s existing data.",
            "HIGH",
          ),
          step(
            2,
            "Check the sign-in event for the failed attempt",
            "An authorized administrator can see a successful Google sign-in at the recorded time.",
            "Ask the application team to trace session creation for that event.",
            "Ask the identity team to check whether the sign-in was blocked or never reached Google.",
            "The event helps locate where the sign-in flow stopped.",
            "HIGH",
          ),
          step(
            3,
            "Compare the scope across teams",
            "A colleague outside the design team can open the same workspace.",
            "Have an administrator compare access policies for the affected group.",
            "Check the identity provider’s service status and report the wider impact.",
            "Only two people have reported the issue. This check establishes whether others are affected.",
          ),
        ],
        likely_causes: [
          entry(
            {
              cause: "The application may be losing the sign-in session",
              evidence:
                "The browser returns to the sign-in page. The ticket does not say whether Google accepted the sign-in.",
              evidence_source: "CURRENT_TICKET",
              status: "UNVERIFIED",
            },
            "A sign-in event and a matching application log are needed to confirm this.",
          ),
          entry(
            {
              cause: "A team access policy may be blocking sign-in",
              evidence:
                "Both reports came from the design team. No comparison with another team is available.",
              evidence_source: "CURRENT_TICKET",
              status: "UNVERIFIED",
            },
            "The reports alone cannot establish a policy change.",
          ),
        ],
        further_investigation: [
          entry(
            {
              area: "Recent changes",
              action:
                "Compare the first failed sign-in time with the application’s release history.",
              purpose:
                "Establish whether the loop started after a release that affected sign-in.",
            },
            "The ticket gives only an approximate start time.",
          ),
        ],
        historical_resolution_summary:
          "No prior resolution was available for comparison.",
        escalation_criteria:
          "If Google records a successful sign-in but the loop continues in a fresh profile, send the event time and affected browser versions to the application team.",
      }
    : {
        incident_summary: ticket.description,
        initial_steps: [
          step(
            1,
            "Establish when the problem began",
            "The requester can identify the last successful attempt.",
            "Compare the last successful attempt with the first failure.",
            "Ask for the time and visible symptoms of the next occurrence.",
            "This is a sample diagnostic question. Check its relevance to this ticket.",
            "HIGH",
          ),
        ],
        likely_causes: [
          entry(
            {
              cause: "A change to the working environment",
              evidence: "The sample does not establish a cause.",
              evidence_source: "GENERAL_KNOWLEDGE",
              status: "UNVERIFIED",
            },
            "Compare the current conditions with a known working case.",
          ),
        ],
        further_investigation: [],
        historical_resolution_summary:
          "No previous resolutions were checked in this example.",
        escalation_criteria:
          "If the issue blocks other users, send the scope and recent observations to the service owner.",
      };
  const found = library.find(ticket.title + " " + ticket.description);
  const guide = sso && found.find((r) => r.article_id === "sample1");
  const sources = guide ? [{ ...guide, ref: "K1", supported: true }] : [];
  if (guide)
    for (const step of suggestions.initial_steps.slice(0, 2))
      step.suggestion.knowledge_refs = ["K1"];
  const total = sso ? 35 + (guide ? 15 : 0) : null;
  return {
    knowledge: { retrieved: found.length, sources },
    generated_at: time,
    run_id: "demo-" + ticket.id,
    assessment: {
      cause: "Unconfirmed",
      conflicts: [],
      sources: [],
      supported: suggestions.initial_steps.filter(
        (x) => x.status === "SUPPORTED",
      ).length,
      total: suggestions.initial_steps.length,
      questions: sso ? ["Does sign-in work in a private browser window?"] : [],
    },
    confidence: {
      score: total,
      raw_score: total,
      rubric: "evidence-v2",
      level: total === null ? "UNKNOWN" : total < 40 ? "LOW" : "MEDIUM",
      evaluation_status: "COMPLETE",
      evaluated_count: 0,
      total_count: 0,
      reason: sso
        ? "The checks are supported. A specific error or log observation would help identify the cause."
        : "This scripted example has no AI review. Generate a live report for an evidence score.",
      score_breakdown: sso
        ? {
            ticket_clarity: 20,
            diagnostic_specificity: 3,
            relevant_resolution: 0,
            knowledge_support: guide ? 15 : 0,
            review_support: 12,
          }
        : {},
    },
    validation: {
      status: sso ? "COMPLETED" : "UNVERIFIED",
      message: "The preview uses illustrative review labels.",
    },
    suggestions,
  };
}
