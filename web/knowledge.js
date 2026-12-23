// Private article library and exact passage references.
const articleButton = (id, part, label) =>
  `<button type="button" data-action="readArticle" data-id="${esc(id)}" data-part="${Number(part) || 0}" class="link kb-source">${icon("BookOpen", 15)}${esc(label)}</button>`;
function referenceLinks(item) {
  const refs = item.suggestion?.knowledge_refs || [];
  return (state.report?.knowledge?.sources || [])
    .filter((r) => refs.includes(r.ref))
    .map((r) =>
      articleButton(
        r.article_id,
        r.section,
        r.ref + " · " + r.title + " · Section " + r.section,
      ),
    )
    .join("");
}
function referenceSummary(report) {
  const kb = report.knowledge;
  if (!kb) return "";
  const n = kb.sources.filter((s) => s.supported).length;
  return `<section class="report-section knowledge-note"><h2>Knowledge sources</h2><p>${kb.retrieved ? Number(kb.retrieved) + " matching passages retrieved. " + n + " articles support a cause or initial check." : "No matching articles found. The report received no knowledge base points."}</p>${kb.sources.map((r) => articleButton(r.article_id, r.section, r.ref + " · " + r.title + " · Section " + r.section)).join("")}<a href="#knowledge" class="link">Open knowledge base ${icon("ArrowRight", 14)}</a></section>`;
}
async function knowledgePage() {
  const el = $("#content");
  el.innerHTML =
    heading(
      "Knowledge base",
      action("addArticle", "Add article", "Plus", "btn primary"),
    ) +
    `<section class="panel pad kb-banner"><div class="row">${icon("BookOpen", 21)}<h2>Private reference library</h2></div><p>${state.demo ? "Explore example guides and search your own text in this tab. The demo uses scripted AI responses and resets on reload." : "Add troubleshooting guides, procedures or FAQs. Reports and chat automatically look for relevant sections. Only your account can access these articles."}</p><form id="kb-search" class="row"><input type="search" name="q" required minlength="2" maxlength="2000" aria-label="Search knowledge base" placeholder="Search passages or try an error code"><button class="btn">${icon("Search", 16)}Search</button></form><div id="kb-results" aria-live="polite"></div></section><div id="kb-list"></div>`;
  const rows = await api("/knowledge");
  if (!el.isConnected) return;
  $("#kb-list").innerHTML = box(
    "Articles · " + rows.length,
    rows.length
      ? rows
          .map((r) =>
            line(
              `${articleButton(r.id, 0, r.title)}<small>${r.sections} section${r.sections === 1 ? "" : "s"} · ${esc(r.mode)} · ${timeLabel(r.created_at)}</small>`,
              `<button class="tool" data-action="deleteArticle" data-id="${esc(r.id)}" aria-label="Delete ${esc(r.title)}">${icon("Trash2", 17)}</button>`,
            ),
          )
          .join("")
      : empty(
          "No articles yet",
          "Add a guide, then try a search to check the passages that AI can use.",
          action("addArticle", "Add your first article", "BookOpen"),
          "BookOpen",
        ),
  );
}
Object.assign(controls, {
  addArticle: () => {
    modal(
      "Add knowledge article",
      `<form id="kb-add"><p>Paste text or import a UTF-8 .txt or .md file. Remove passwords, keys and personal data first. In the full app, matching passages may be sent to your configured AI provider.</p>
 <label>Import file (optional)<input id="kb-file" type="file" accept=".txt,.md,text/plain,text/markdown"></label>
 <label>Title<input name="title" required minlength="2" maxlength="150" placeholder="Example — SSO sign-in checklist"></label>
 <label>Article text<textarea required name="text" rows="8" maxlength="20000" minlength="30" placeholder="Describe the symptoms, checks and verified resolution…"></textarea></label><small>30–20,000 characters</small>${submit("Save article")}</form>`,
    );
    const file = $("#kb-file"),
      title = $("#kb-add [name=title]"),
      body = $("#kb-add textarea");
    file.onchange = async () => {
      const f = file.files[0];
      if (!f) return;
      try {
        if (f.size > 80000 || !/\.(txt|md)$/i.test(f.name))
          throw Error("Choose a UTF-8 text or Markdown file under 80 KB.");
        const text = new TextDecoder("utf-8", { fatal: true }).decode(
          await f.arrayBuffer(),
        );
        if (text.length > 20000 || text.includes("\0"))
          throw Error(
            "Choose plain text containing at most 20,000 characters.",
          );
        body.value = text;
        title.value ||= f.name.replace(/\.(txt|md)$/i, "").slice(0, 150);
        $("#dialog .error").textContent = "";
      } catch (e) {
        showError(e);
      }
    };
  },
  readArticle: async (el) => {
    const r = await api("/knowledge/" + encodeURIComponent(el.dataset.id)),
      part = +el.dataset.part;
    modal(
      esc(r.title),
      `<div class="kb-reader">${r.passages.map((p, i) => `<article class="${part === i + 1 ? "target" : ""}"><b>Section ${i + 1}</b><p class="prose">${esc(p)}</p></article>`).join("")}</div>`,
    );
    $(".kb-reader .target")?.scrollIntoView({ block: "nearest" });
  },
  deleteArticle: (el) =>
    modal(
      "Remove this article?",
      `<form id="kb-delete"><p>This stops future retrieval. Existing answers can still contain material from this article. Their source links will become unavailable.</p><input type="hidden" name="articleId" value="${esc(el.dataset.id)}">${submit("Remove article", "danger")}</form>`,
    ),
});
async function knowledgeSubmit(form, data) {
  if (form === "kb-search") {
    const root = $("#kb-results"),
      rows = await api("/knowledge/search?q=" + encodeURIComponent(data.q));
    if (root.isConnected)
      root.innerHTML = rows.length
        ? rows
            .map(
              (r) =>
                `<article>${articleButton(r.article_id, r.section, r.title + " · Section " + r.section)}<p class="prose">${esc(r.excerpt)}</p></article>`,
            )
            .join("")
        : "<p>No matching passages. Try a specific symptom or error code.</p>";
    return;
  }
  if (form === "kb-add") await api("/knowledge", "POST", data);
  if (form === "kb-delete")
    await api("/knowledge/" + encodeURIComponent(data.articleId), "DELETE");
  dlg.close();
  await knowledgePage();
  toast(form === "kb-add" ? "Article indexed" : "Article removed");
}
function sampleLibrary() {
  let serial = 3;
  const rows = [
    [
      "Google SSO sign-in checklist",
      "When Google sign-in redirects to the login screen, reproduce it in a fresh browser profile. If that works, compare cookie settings and extensions. Otherwise check the identity provider’s sign-in event at the same time.",
    ],
    [
      "API gateway timeouts",
      "For HTTP 504 errors, compare upstream request duration with the gateway timeout. Record a request ID and check whether the upstream service completed the request before changing any settings.",
    ],
    [
      "CSV export fields",
      "When a CSV export lacks the owner or priority column, inspect the selected fields in the export dialog. Confirm that the account can view each field before repeating the export.",
    ],
  ].map(([title, text], i) => ({
    title,
    id: "sample" + (i + 1),
    passages: [text],
    mode: "Example",
    created_at: new Date().toISOString(),
    sections: 1,
  }));
  function find(query) {
    const q = new Set(query.toLowerCase().match(/[\p{L}\d]{3,}/gu) || []);
    return rows
      .flatMap((r) =>
        r.passages.map((excerpt, i) => ({
          article_id: r.id,
          section: i + 1,
          title: r.title,
          excerpt,
          n: [
            ...new Set(
              (r.title + " " + excerpt)
                .toLowerCase()
                .match(/[\p{L}\d]{3,}/gu) || [],
            ),
          ].filter(
            (w) =>
              q.has(w) &&
              ![
                "the",
                "and",
                "for",
                "that",
                "with",
                "from",
                "are",
                "this",
                "what",
                "can",
                "when",
                "how",
                "any",
              ].includes(w),
          ).length,
        })),
      )
      .filter((x) => x.n > 0)
      .sort((a, b) => b.n - a.n)
      .slice(0, 4);
  }
  return {
    find,
    request(path, method, data) {
      if (path === "/knowledge" && method === "GET") return rows;
      if (path.startsWith("/knowledge/search?"))
        return find(new URLSearchParams(path.split("?")[1]).get("q"));
      if (method === "POST") {
        if (data.text.length < 30 || data.text.length > 20000)
          throw Error("Enter 30–20,000 characters.");
        if (rows.some((r) => r.passages.join("") === data.text))
          throw Error("This article is already in your knowledge base.");
        const passages = data.text.match(/[\s\S]{1,900}/g);
        rows.unshift({
          id: "sample" + ++serial,
          title: data.title,
          passages,
          sections: passages.length,
          mode: "Demo",
          created_at: new Date().toISOString(),
        });
        return {};
      }
      const index = rows.findIndex((r) => r.id === path.split("/")[2]);
      if (index < 0) throw Error("This article is unavailable.");
      if (method === "DELETE") {
        rows.splice(index, 1);
        return {};
      }
      return rows[index];
    },
  };
}
