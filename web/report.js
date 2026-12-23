// The independent review on each entry takes precedence over the generator's
// own assessment. Never promote an unreviewed diagnosis to a verified fact.
const originalDimensions = [
  ["ticket_clarity", "Ticket clarity", 20],
  ["historical_similarity", "Similar cases", 20],
  ["relevant_resolution", "Relevant fixes", 30],
  ["evidence_consistency", "Consistency", 15],
  ["diagnostic_specificity", "Diagnostic detail", 15],
];
const reportMode = window.matchMedia("(max-width: 880px)");
const reviewStatus = (item) =>
  ["SUPPORTED", "UNSUPPORTED"].includes(item?.status)
    ? item.status
    : "UNVERIFIED";
const reportText = (text, fallback = "") =>
  esc(String(text ?? "").trim() || fallback);
const reviewLabel = (item) => statusPill(reviewStatus(item));
function evidencePanel(c) {
  const available = Number.isFinite(c.score) && c.score >= 0 && c.score <= 100;
  const score = available ? c.score : 0;
  const level = available
    ? score < 40
      ? "Low"
      : score < 80
        ? "Medium"
        : "High"
    : "Unknown";
  const scores = c.score_breakdown || {};
  const modern = c.rubric === "evidence-v2";
  const reportDimensions = modern
    ? [
        ["ticket_clarity", "Incident details", 20],
        ["diagnostic_specificity", "Technical signs", 15],
        ["relevant_resolution", "Prior fixes", 25],
        ["knowledge_support", "Cited articles", 20],
        ["review_support", "Reviewed advice", 20],
      ]
    : originalDimensions;
  const capped =
    available &&
    reportDimensions.every(([k]) => Number.isFinite(scores[k])) &&
    reportDimensions.reduce((sum, [k]) => sum + scores[k], 0) > score;
  const bars = reportDimensions
    .map(([key, label, max]) => {
      const n = scores[key],
        value = Number.isFinite(n) ? n : null;
      return `<div class="dimension"><div>${label}<span>${value ?? "–"} / ${max}</span></div><progress aria-label="${label}" value="${value ?? 0}" max="${max}"></progress></div>`;
    })
    .join("");
  return `<section class="panel evidence-panel">
 <h2>Evidence strength</h2>
 <div class="scoreline">
 <div class="dial"><svg viewBox="0 0 80 80" aria-hidden="true"><circle cx="40" cy="40" r="35"/><circle cx="40" cy="40" r="35" pathLength="100" stroke-dasharray="${score} 100"/></svg><div>${available ? score : "–"}<small>/ 100</small></div></div>
 <div><b>${level}${available ? " evidence" : ""}</b><p>${!available ? "No score was saved." : score < 40 ? "Gather more evidence before choosing a fix." : score < 80 ? "Verify the cause before making changes." : "Confirm the cause against current observations."}</p></div></div>
 <details class="breakdown-report" ${reportMode.matches ? "" : "open"}><summary>Score breakdown ${icon("ChevronDown", 16)}</summary>${bars}
 ${modern ? `<div class="kb-reason"><b>${capped ? "Score limited from " + Number(c.raw_score) + " to " + score : "How to read this score"}</b><p>${esc(c.reason)}</p></div>` : capped ? "<p>Evidence limits lowered this earlier score.</p>" : ""}
 <p>The score measures how much evidence is available. It cannot tell you how likely a cause is.</p></details></section>`;
}
function reviewSummary(c, v) {
  const warnings = [];
  if (c.evaluation_status === "PARTIAL")
    warnings.push(
      `Historical review is incomplete. Checked ${Number(c.evaluated_count) || 0} of ${Number(c.total_count) || 0} previous resolutions.`,
    );
  if (v.status !== "COMPLETED") {
    const fallback = {
      PARTIAL: "Some items could not be checked. Review them manually.",
      RATE_LIMITED:
        "The provider reached its request limit. Review these suggestions manually.",
      FAILED: "Automated checks failed. Review all suggestions manually.",
    };
    warnings.push(
      reportText(
        v.message,
        fallback[v.status] ||
          "Automated review is unavailable. Verify each suggestion before use.",
      ),
    );
  }
  return warnings.length
    ? `<div class="report-alert" role="status">${icon("TriangleAlert", 17)}<div>${warnings.join("<br>")}</div></div>`
    : "";
}
function reviewReason(item) {
  const status = reviewStatus(item);
  const prefix =
    status === "UNSUPPORTED"
      ? "Unsupported. Do not rely on this suggestion."
      : status === "UNVERIFIED"
        ? "Needs verification."
        : "Why this helps";
  return `<div class="reason reason-${status}">${icon(status === "SUPPORTED" ? "CircleCheck" : "Info", 15)}<div><b>${prefix}</b><span>${reportText(item.reason, "No review details are available.")} ${citations(item.suggestion?.source_ticket_ids)}${referenceLinks(item)}</span></div></div>`;
}
function stepCard(item, index, first) {
  const step = item.suggestion || {};
  const priority = ["HIGH", "MEDIUM", "LOW"].includes(step.priority)
    ? pretty(step.priority) + " priority"
    : "";
  const unsupported = reviewStatus(item) === "UNSUPPORTED";
  return `<details class="diagnostic ${unsupported ? "rejected" : ""}" ${index === first ? "open" : ""}>
 <summary><span class="step-no">${esc(item.step_number ?? index + 1)}</span><span class="step-title">${reportText(step.action, "Action unavailable")}</span>${reviewLabel(item)}${icon("ChevronDown", 17)}</summary>
 <div class="step-body">
 ${unsupported ? reviewReason(item) : ""}
 <div class="expected"><b>Expected result</b> ${reportText(step.expected_result, "No result specified.")}</div>
 <div class="outcomes">
 <div><b>${icon("Check", 15)}If you see this</b>${reportText(step.if_result_positive, "Record the result for review.")}</div>
 <div><b>${icon("ArrowRight", 15)}If you don’t</b>${reportText(step.if_result_negative, "Record what happened instead.")}</div>
 </div>
 ${unsupported ? "" : reviewReason(item)}
 <div class="step-foot"><small>${esc(priority)}</small>${unsupported ? "" : `<button class="link" data-action="rateStep" data-step="${index}">${icon("ThumbsUp", 14)} Rate this step</button>`}</div>
 </div></details>`;
}
function findings(items, isCause) {
  if (!items.length) return "";
  const sources = {
    CURRENT_TICKET: "Current ticket",
    KNOWLEDGE_BASE: "Knowledge base",
    HISTORICAL_TICKETS: "Previous tickets",
    MIXED: "Current and previous tickets",
    GENERAL_KNOWLEDGE: "General knowledge",
  };
  return `<section class="report-section"><h2>${isCause ? "Possible causes" : "Further investigation"}</h2>${items
    .map((item) => {
      const s = item.suggestion || {};
      return `<article class="finding"><div class="finding-title"><b>${reportText(isCause ? s.cause : s.area, isCause ? "Unspecified cause" : "Additional check")}</b>${reviewLabel(item)}</div>
    ${isCause ? `<p>${reportText(s.evidence, "No direct evidence was provided.")}</p><small>Source · ${esc(Object.hasOwn(sources, s.evidence_source) ? sources[s.evidence_source] : "Unspecified")}</small>` : `<p>${reportText(s.action)}</p><p><b>Purpose</b> ${reportText(s.purpose)}</p>`}
    ${reviewReason(item)}</article>`;
    })
    .join("")}</section>`;
}
function placeEvidence() {
  if (printingReport) return;
  const panel = $(".evidence-panel");
  if (!panel) return;
  const narrow = reportMode.matches;
  const target = $(narrow ? "#inline-score" : ".ticket-rail");
  if (target && panel.parentElement !== target) {
    target.prepend(panel);
    panel.querySelector("details").open = !narrow;
  }
}
reportMode.addEventListener("change", placeEvidence);
function reportTab() {
  const report = state.report;
  const tab = $("#tab");
  $(".evidence-panel")?.remove();
  const generate =
    (state.config.ai && !state.demo && !state.config.local
      ? action("queueReport", "Run in background", "Timer")
      : "") +
    (state.config.ai
      ? action(
          "generate",
          report ? "Regenerate" : "Generate report",
          report ? "RefreshCw" : "Sparkles",
          report ? "btn" : "btn primary",
        )
      : "");
  if (!report) {
    tab.innerHTML =
      empty(
        "AI incident report",
        "Get a summary, a diagnostic plan and the evidence behind each recommendation.",
        generate,
        "Sparkles",
      ) + aiNotice();
    return;
  }
  const {
    confidence: c = {},
    validation: v = {},
    suggestions: s = {},
  } = report;
  const steps = s.initial_steps || [];
  const first = steps.findIndex((item) => reviewStatus(item) !== "UNSUPPORTED");
  const time =
    report.generated_at &&
    Number.isFinite(parseTime(report.generated_at).getTime())
      ? timeLabel(report.generated_at)
      : "";
  const history =
    c.evaluation_status === "PARTIAL"
      ? ""
      : c.total_count > 0
        ? `Reviewed ${Number(c.evaluated_count) || 0} of ${Number(c.total_count)} previous resolutions.`
        : "";
  tab.innerHTML = `<div class="incident">
 <div class="report-tools"><small>${state.demo ? "Sample report" : "Generated"}${time ? " · " + esc(time) : ""}</small><div>${generate}${action("json", "Export JSON", "Download")}${tool("printReport", "Printer", "Print or save as PDF")}</div></div>
 ${reviewSummary(c, v)}
 <section class="report-intro"><h2>${icon("Sparkles", 19)}Incident summary</h2>
 <p>${reportText(s.incident_summary || report.incident_summary, "No summary was provided.")}</p></section>
 ${assessment(report.assessment)}<div id="inline-score"></div>
 <section class="checks"><div class="section-name"><h2>Troubleshooting steps</h2>${steps.length > 1 ? action("toggleSteps", "Expand all", "", "link") : ""}</div>
 ${steps.length ? steps.map((item, i) => stepCard(item, i, first)).join("") : "<p>No steps are available for this report.</p>"}
 </section>
 <section class="escalate">${icon("ArrowUpRight", 19)}<div><h2>When to escalate</h2><p>${reportText(s.escalation_criteria || report.escalation_criteria, "No escalation criteria were provided.")}</p></div></section>
 ${findings(s.likely_causes || [], true)}
 ${findings(s.further_investigation || [], false)}
 ${referenceSummary(report)}<section class="report-section history"><h2>Previous resolutions</h2><p>${reportText(s.historical_resolution_summary || report.historical_resolution_summary, "No previous resolution was supplied.")}</p>${history ? "<small>" + history + "</small>" : ""}</section>
 <div class="report-footer"><small>${state.demo ? "Illustrative sample. No AI provider was called." : v.status === "COMPLETED" ? "Automated checks completed. Review the evidence before applying changes." : "Review unverified suggestions before applying changes."}</small>${report.run_id && current().status === "RESOLVED" ? action("reviewFix", "Review actual fix", "ListChecks") : ""}${action("feedback", "Feedback", "ThumbsUp")}</div>
 </div>`;
  $(reportMode.matches ? "#inline-score" : ".ticket-rail").insertAdjacentHTML(
    "afterbegin",
    evidencePanel(c),
  );
  for (const el of tab.querySelectorAll(".diagnostic"))
    el.addEventListener("toggle", updateDisclosure);
  updateDisclosure();
}
function updateDisclosure() {
  const btn = $("[data-action=toggleSteps]");
  if (btn)
    btn.textContent = $(".diagnostic:not([open])")
      ? "Expand all"
      : "Collapse all";
}
Object.assign(controls, {
  toggleSteps: () => {
    const open = !!$(".diagnostic:not([open])");
    for (const el of document.querySelectorAll(".diagnostic")) el.open = open;
    updateDisclosure();
  },
  rateStep: (button) => {
    feedbackForm();
    const value =
      state.report.suggestions.initial_steps[+button.dataset.step].suggestion
        .action;
    $("#selected-suggestion").value = value;
    if ($("#suggestion")) $("#suggestion").value = value;
    $("select[name=worked]").focus();
  },
  printReport: () => window.print(),
});
// Include collapsed diagnostics in the printout and preserve the reading state.
let printClosed = [];
let printingReport = false;
window.addEventListener("beforeprint", () => {
  if (!$(".incident") || printingReport) return;
  printingReport = true;
  printClosed = [
    ...document.querySelectorAll(
      ".diagnostic:not([open]), .breakdown-report:not([open])",
    ),
  ];
  printClosed.forEach((el) => (el.open = true));
});
window.addEventListener("afterprint", () => {
  printClosed.forEach((el) => (el.open = false));
  printClosed = [];
  printingReport = false;
  requestAnimationFrame(placeEvidence);
});
async function generateReport() {
  const tab = $("#tab");
  $(".evidence-panel")?.remove();
  tab.innerHTML = `<div class="row" role="status"><i class="spinner"></i><b id="progress">Reviewing the incident…</b></div><p>Draft · Awaiting validation</p><div class="prose" id="snapshot"></div>`;
  try {
    const result = await api(
      "/tickets/" + state.id + "/suggestions",
      "POST",
      null,
      (type, data) => {
        if (!tab.isConnected) return;
        if (type === "progress") $("#progress").textContent = data.message;
        if (type === "suggestion_snapshot")
          $("#snapshot").textContent = data.snapshot;
      },
    );
    if (tab.isConnected) state.report = result;
  } finally {
    if (tab.isConnected) reportTab();
  }
}
