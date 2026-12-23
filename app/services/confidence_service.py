"""Evidence rubric v2. Never interpret its points as a probability."""

import re


def signals(text):
    text = (text or "").casefold()
    patterns = {
        "symptom": r"fails?|failed|timeout|timed out|missing|blank|crash(?:es|ed)?|loop|redirects?|returns?|denied|refused|stuck|slow|unable|cannot|delayed|unavailable|down|incorrect|expired|error|duplicate|[45]\d\d",
        "scope": r"(?:all|one|two|multiple|some|\d+) (?:people|customers?|users?|members?|servers?|devices?)|team|everyone|only (?:me|on)|production|staging|desktop|mobile|android|ios|windows",
        "time": r"today|yesterday|this morning|since \w+|started (?:at|on)|after (?:a |the )?(?:update|deployment|release|upgrade|patch)|\d{1,2}:\d{2}|\d+ (?:minutes?|hours?|seconds?|days?)",
        "reproduction": r"every (?:time|attempt)|when (?:i|we|opening|using|logging|uploading|selecting)|reproduc(?:ed|es|ible)|tried \w+|instead of|during startup|on each",
        "component": r"api|authentication|login|sign[- ]in|sso|oauth|calendar|sync|upload|export|import|dashboard|pdf|browser|email|webhook|billing|invoice|redis|database|postgresql|server|backend|frontend|network|dns|smtp|cache|password|mfa|otp",
        "error": r"(?:(?:http|status|error|code|returns?|returned)[ /:]*[45]\d{2}|[45]\d{2} (?:error|forbidden|unauthorized|not found|bad gateway))|sqlstate|\w+exception|traceback|connection refused|permission denied|out of memory|deadlock|connection timed out|too many requests|invalid_grant|econnreset|enotfound",
        "observation": r"(?:\d+\s?(?:ms|seconds?|mb|gb|%|minutes?)|v\d+\.\d+(?:\.\d+)?|(?:logs?|trace|console) (?:says?|show|shows|reads?|reports?|contains?)|(?:staging|incognito|mobile|desktop|browser) (?:still )?works|(?:get|post|put|patch) /\w+)",
    }
    return {
        k: bool(re.search(r"\b(?:" + v + r")(?!\w)", text)) for k, v in patterns.items()
    }


def calculate_ticket_clarity(ticket_description):
    s = signals(ticket_description)
    return 5 * sum(s[k] for k in ("symptom", "scope", "time", "reproduction"))


def calculate_diagnostic_specificity_score(ticket_description):
    s = signals(ticket_description)
    return 3 * s["component"] + 7 * s["error"] + 5 * s["observation"]


def independent(texts):
    seen = []
    for text in texts:
        words = set(re.findall(r"\w+", text.casefold()))
        if len(words) < 2:
            continue
        if any(len(words & prev) / len(words | prev) >= 0.8 for prev in seen):
            continue
        seen.append(words)
    return len(seen)


def calculate_confidence(
    ticket_description,
    similar_tickets,
    resolved_tickets,
    *,
    items=None,
    knowledge=None,
    assessment=None,
    validation_status="UNVERIFIED",
    history_complete=True,
):
    """Score a finished review. Retrieval counts and raw similarity earn no points."""
    items = items or {}
    assessment = assessment or {}
    knowledge = knowledge or {}
    s = signals(ticket_description)
    steps = items.get("initial_steps", [])
    causes = items.get("likely_causes", [])
    reviewed = [x for x in steps + causes if x.get("status") == "SUPPORTED"]
    cited = {
        str(i) for x in reviewed for i in x["suggestion"].get("source_ticket_ids", [])
    }
    fixes = {
        str(r["ticket_id"]): r["resolution"]
        for r in resolved_tickets or []
        if r.get("ticket_id")
        and r.get("relevance") == "RELEVANT"
        and isinstance(r.get("resolution"), str)
        and str(r["ticket_id"]) in cited
    }
    nfix = independent(fixes.values())
    docs = {r["article_id"] for r in knowledge.get("sources", []) if r.get("supported")}
    first = bool(causes and causes[0].get("status") == "SUPPORTED")
    supported = sum(x.get("status") == "SUPPORTED" for x in steps)
    review_points = 8 * first + (12 * supported // len(steps) if steps else 0)
    breakdown = {
        "ticket_clarity": calculate_ticket_clarity(ticket_description),
        "diagnostic_specificity": calculate_diagnostic_specificity_score(
            ticket_description
        ),
        "relevant_resolution": (0, 18, 25)[min(nfix, 2)],
        "knowledge_support": (0, 15, 20)[min(len(docs), 2)],
        "review_support": review_points,
    }
    raw = sum(breakdown.values())
    limits = []

    def cap(n, reason):
        limits.append({"max": n, "reason": reason})

    if not s["symptom"] or not s["component"]:
        cap(39, "Identify the affected feature and the observed failure.")
    if assessment.get("conflicts"):
        cap(39, "Sources disagree. Check which instructions apply.")
    if assessment.get("rejected_citations"):
        cap(39, "A cited source could not be verified.")
    if validation_status in ("FAILED", "UNVERIFIED", "RATE_LIMITED"):
        cap(39, "The recommendation review was unavailable.")
    elif validation_status != "COMPLETED" or not history_complete:
        cap(59, "Part of the evidence review is incomplete.")
    if not (s["error"] or s["observation"]):
        cap(59, "Add a specific error, measurement or log observation.")
    if nfix + len(docs) < 2:
        cap(79, "High evidence requires two distinct supporting sources.")
    if not first or not steps or supported < len(steps):
        cap(
            79,
            "The leading cause and all initial checks need support for a high rating.",
        )
    if not s["scope"] or not (s["time"] or s["reproduction"]):
        cap(79, "Add scope and timing or reproduction details.")
    limit = min((r["max"] for r in limits), default=100)
    score = min(raw, limit)
    level = "HIGH" if score >= 80 else "MEDIUM" if score >= 40 else "LOW"
    reason = f"Supported checks {supported}/{len(steps)} · Prior fixes {nfix} · Articles {len(docs)}. "
    reason += next(
        (x["reason"] for x in limits if x["max"] == limit),
        "Confirm the cause against the current incident.",
    )
    return {
        "confidence_score": score,
        "confidence_level": level,
        "score_breakdown": breakdown,
        "raw_score": raw,
        "limits": sorted(limits, key=lambda x: x["max"]),
        "reason": reason,
        "rubric": "evidence-v2",
        "counts": {"fixes": nfix, "articles": len(docs), "checks": supported},
    }


# Retained for applications importing the standalone v1 metrics. They do not
# contribute to the current report score.
def _get_ticket_id(ticket: dict) -> str | None:
    if not isinstance(ticket, dict):
        return None

    ticket_id = ticket.get("ticket_id")

    if ticket_id is None:
        return None

    return str(ticket_id)


def _get_relevant_resolutions(resolved_tickets: list) -> list:
    """
    Extract unique, evaluated historical tickets
    containing relevant resolution information.
    """

    relevant = []
    seen_ids = set()

    for ticket in resolved_tickets or []:
        if not isinstance(ticket, dict):
            continue

        # Only count resolutions approved by evaluation.
        if ticket.get("relevance") != "RELEVANT":
            continue

        # Resolution is stored as a top-level field.
        resolution = ticket.get("resolution")

        if not isinstance(resolution, str):
            continue

        resolution = resolution.strip()

        if not resolution:
            continue

        ticket_id = _get_ticket_id(ticket)

        # Avoid counting duplicate ticket IDs.
        if ticket_id is not None:
            if ticket_id in seen_ids:
                continue

            seen_ids.add(ticket_id)

        relevant.append(
            {
                "ticket_id": ticket_id,
                "resolution": resolution,
                "description": ticket.get("description", ""),
                "reason": ticket.get("reason", ""),
            }
        )

    return relevant


def calculate_similarity_score(similar_tickets: list, resolved_tickets: list) -> int:
    """
    Score unique, relevant similar tickets.
    Maximum: 20.
    """

    resolution_ids = {
        _get_ticket_id(ticket) for ticket in _get_relevant_resolutions(resolved_tickets)
    }

    relevant_ids = set()

    for ticket in similar_tickets or []:
        if not isinstance(ticket, dict):
            continue

        if ticket.get("relevance") != "RELEVANT":
            continue

        ticket_id = _get_ticket_id(ticket)

        if ticket_id is None:
            continue

        # Avoid counting the same ticket twice.
        if ticket_id in resolution_ids:
            continue

        relevant_ids.add(ticket_id)

    count = len(relevant_ids)

    if count == 0:
        return 0

    if count == 1:
        return 7

    if count == 2:
        return 14

    return 20


def calculate_historical_evidence_score(resolved_tickets: list) -> int:
    """
    Score unique relevant historical resolutions.
    Maximum: 30.
    """

    count = len(_get_relevant_resolutions(resolved_tickets))

    scores = {
        0: 0,
        1: 12,
        2: 20,
        3: 25,
    }

    if count >= 4:
        return 30

    return scores[count]


def calculate_evidence_consistency_score(resolved_tickets: list) -> int:
    """
    Measure lexical consistency between historical resolutions.
    Maximum: 15.

    This is a supporting heuristic, not semantic proof.
    """

    relevant = _get_relevant_resolutions(resolved_tickets)

    if len(relevant) < 2:
        return 0

    stop_words = {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "was",
        "were",
        "has",
        "have",
        "had",
        "been",
        "into",
        "after",
        "before",
        "then",
        "when",
        "their",
        "they",
        "there",
        "which",
        "while",
        "issue",
        "problem",
        "ticket",
        "fixed",
        "resolved",
        "service",
        "system",
    }

    resolution_words = []

    for ticket in relevant:
        words = set(re.findall(r"\b[a-zA-Z]{3,}\b", ticket["resolution"].lower()))

        words -= stop_words

        if words:
            resolution_words.append(words)

    if len(resolution_words) < 2:
        return 0

    overlaps = []

    for index in range(len(resolution_words)):
        for other_index in range(index + 1, len(resolution_words)):
            first = resolution_words[index]
            second = resolution_words[other_index]

            union = first | second

            if not union:
                continue

            similarity = len(first & second) / len(union)

            overlaps.append(similarity)

    if not overlaps:
        return 0

    average_overlap = sum(overlaps) / len(overlaps)

    return min(15, round(average_overlap * 15))
