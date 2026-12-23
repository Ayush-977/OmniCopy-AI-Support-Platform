import re
from app.services.knowledge import checked_sources
from typing import TypedDict

from langgraph.graph import END, START, StateGraph


class State(TypedDict, total=False):
    text: str
    questions: list[str]
    next_step: str


def inspect(s):
    text = s["text"].lower()
    fields = [
        (
            r"\b(error|fails?|failed|slow|stuck|timeout|cannot|unable|crash\w*|missing|\d{3,})\b",
            "What happens when you try it? Include the exact error without secrets.",
        ),
        (
            r"\b(since|after|before|started|yesterday|today|minutes?|hours?|days?|\d+:\d+)\b",
            "When did this start and what changed?",
        ),
        (
            r"\b(everyone|all|team|users?|only|devices?|browser|desktop|mobile|windows|android|ios)\b",
            "Who is affected and on which device or app?",
        ),
        (
            r"\b(tried|attempted|restarted|reproduced|steps|cleared|tested)\b",
            "What steps reproduce it and what have you tried?",
        ),
    ]
    return {
        "questions": [
            q
            for pattern, q in fields
            if not re.search(pattern, text) and q.casefold() not in text
        ]
    }


graph = StateGraph(State)
graph.add_node("inspect", inspect)
graph.add_node("ask", lambda s: {"next_step": "clarify"})
graph.add_node("analyse", lambda s: {"next_step": "analyse"})
graph.add_edge(START, "inspect")
graph.add_conditional_edges(
    "inspect", lambda s: "ask" if s["questions"] else "analyse", ["ask", "analyse"]
)
for node in ("ask", "analyse"):
    graph.add_edge(node, END)
workflow = graph.compile()


def diagnosis(text):
    result = workflow.invoke({"text": text})
    return {"questions": result["questions"][:3], "next_step": result["next_step"]}


def assess(text, items, history, passages=None):
    valid = {int(t["ticket_id"]) for t in history if t.get("relevance") == "RELEVANT"}
    changes = {}
    rejected = 0
    for group in ("likely_causes", "initial_steps", "further_investigation"):
        for row in items[group]:
            s = row["suggestion"]
            ids = set(s.get("source_ticket_ids", []))
            s["source_ticket_ids"] = sorted(ids & valid)
            if ids - valid or (
                s.get("evidence_source") in ("MIXED", "HISTORICAL_TICKETS") and not ids
            ):
                rejected += 1
                if row["status"] != "UNSUPPORTED":
                    row.update(
                        status="UNVERIFIED",
                        classification="PLAUSIBLE_UNVERIFIED",
                        reason="The source could not be verified.",
                    )
                if "status" in s:
                    s["status"] = "UNVERIFIED"
    knowledge = checked_sources(items, passages or [])
    rejected += knowledge["rejected"]
    sources = [
        t["resolution"]
        for t in history
        if t.get("resolution") and t.get("relevance") == "RELEVANT"
    ]
    refs = {r["ref"] for r in knowledge["sources"]}
    sources.extend(r["excerpt"] for r in (passages or []) if r["ref"] in refs)
    for source in sources:
        for verb, object_ in re.findall(
            r"\b(enable[d]?|disable[d]?) (?:the )?([a-z0-9_-]+)", source.casefold()
        ):
            changes.setdefault(object_, set()).add(verb.startswith("enable"))
    conflicts = [
        f"Sources disagree on whether to enable {k}. Verify the current setting."
        for k, v in changes.items()
        if len(v) > 1
    ]
    steps = items["initial_steps"]
    backed = any(c["status"] == "SUPPORTED" for c in items["likely_causes"])
    return dict(
        **diagnosis(text),
        knowledge=knowledge,
        rejected_citations=rejected,
        sources=sorted(valid),
        conflicts=conflicts,
        cause="Conflicting evidence"
        if conflicts
        else "Supported hypothesis"
        if backed
        else "Unconfirmed",
        supported=sum(s["status"] == "SUPPORTED" for s in steps),
        total=len(steps),
    )
