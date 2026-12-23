
import re


def calculate_ticket_clarity(ticket_description: str) -> int:
    """
    Measure how clearly the ticket describes the incident.
    Maximum: 20.
    """

    if not ticket_description or not ticket_description.strip():
        return 0

    text = ticket_description.lower()
    words = text.split()

    score = 2

    if len(words) >= 8:
        score += 3

    if len(words) >= 15:
        score += 2

    # Actual and expected behavior.
    context_terms = [
        "expected", "actual", "instead",
        "when", "after", "before",
        "steps", "shows", "occurs"
    ]

    context_count = sum(
        1 for term in context_terms if term in text
    )

    score += min(context_count, 5)

    # Reproduction or timing information.
    reproduction_terms = [
        "reproduce", "consistently",
        "intermittent", "started",
        "since", "during", "every time"
    ]

    if any(term in text for term in reproduction_terms):
        score += 3

    # Scope of the incident.
    scope_terms = [
        "all users", "some users",
        "single user", "multiple users",
        "one server", "multiple servers",
        "production", "staging"
    ]

    if any(term in text for term in scope_terms):
        score += 3

    return min(score, 20)


def _get_ticket_id(ticket: dict) -> str | None:
    if not isinstance(ticket, dict):
        return None

    ticket_id = ticket.get("ticket_id")

    if ticket_id is None:
        return None

    return str(ticket_id)




def _get_relevant_resolutions(
    resolved_tickets: list
) -> list:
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

        relevant.append({
            "ticket_id": ticket_id,
            "resolution": resolution,
            "description": ticket.get("description", ""),
            "reason": ticket.get("reason", ""),
        })

    return relevant




def calculate_similarity_score(
    similar_tickets: list,
    resolved_tickets: list
) -> int:
    """
    Score unique, relevant similar tickets.
    Maximum: 20.
    """

    resolution_ids = {
        _get_ticket_id(ticket)
        for ticket in _get_relevant_resolutions(
            resolved_tickets
        )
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



def calculate_historical_evidence_score(
    resolved_tickets: list
) -> int:
    """
    Score unique relevant historical resolutions.
    Maximum: 30.
    """

    count = len(
        _get_relevant_resolutions(resolved_tickets)
    )

    scores = {
        0: 0,
        1: 12,
        2: 20,
        3: 25,
    }

    if count >= 4:
        return 30

    return scores[count]


def calculate_evidence_consistency_score(
    resolved_tickets: list
) -> int:
    """
    Measure lexical consistency between historical resolutions.
    Maximum: 15.

    This is a supporting heuristic, not semantic proof.
    """

    relevant = _get_relevant_resolutions(
        resolved_tickets
    )

    if len(relevant) < 2:
        return 0

    stop_words = {
        "the", "and", "for", "with", "from",
        "that", "this", "was", "were", "has",
        "have", "had", "been", "into", "after",
        "before", "then", "when", "their",
        "they", "there", "which", "while",
        "issue", "problem", "ticket", "fixed",
        "resolved", "service", "system",
    }

    resolution_words = []

    for ticket in relevant:

        words = set(
            re.findall(
                r"\b[a-zA-Z]{3,}\b",
                ticket["resolution"].lower()
            )
        )

        words -= stop_words

        if words:
            resolution_words.append(words)

    if len(resolution_words) < 2:
        return 0

    overlaps = []

    for index in range(len(resolution_words)):

        for other_index in range(
            index + 1,
            len(resolution_words)
        ):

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


def calculate_diagnostic_specificity_score(
    ticket_description: str
) -> int:
    """
    Measure concrete diagnostic information
    present in the CURRENT ticket.

    Maximum: 15.
    """

    if not ticket_description:
        return 0

    text = ticket_description.lower()

    score = 0

    # 1. Identifiable technical component: 4 points.
    component_terms = [
        "api", "frontend", "backend",
        "database", "postgresql", "mysql",
        "redis", "cache", "message queue",
        "authentication", "login",
        "load balancer", "firewall",
        "dns", "server", "network",
        "microservice", "payment"
    ]

    if any(term in text for term in component_terms):
        score += 4

    # 2. Concrete error information: 4 points.
    has_error_code = bool(
        re.search(
            r"\b(?:HTTP\s*)?[45]\d{2}\b",
            text,
            re.IGNORECASE
        )
    )

    specific_error_terms = [
        "connection refused",
        "connection timed out",
        "stack trace",
        "traceback",
        "sqlstate",
        "exception",
        "segmentation fault",
        "permission denied",
        "out of memory",
        "deadlock"
    ]

    if has_error_code or any(
        term in text for term in specific_error_terms
    ):
        score += 4

    # 3. Observable technical failure: 4 points.
    failure_terms = [
        "timeout", "latency",
        "crash", "crashed",
        "failed to connect",
        "connection reset",
        "http 500",
        "http 502",
        "http 503",
        "http 504",
        "error message",
        "query failed",
        "authentication failed"
    ]

    if any(term in text for term in failure_terms):
        score += 4

    # 4. Specific trigger or reproduction condition: 3 points.
    trigger_terms = [
        "after deployment",
        "after update",
        "after configuration change",
        "when uploading",
        "when logging in",
        "during startup",
        "since yesterday",
        "started at",
        "reproduces when"
    ]

    if any(term in text for term in trigger_terms):
        score += 3

    return min(score, 15)


def calculate_confidence(
    ticket_description: str,
    similar_tickets: list,
    resolved_tickets: list
) -> dict:
    """
    Calculate evidence strength from 0 to 100.

    This is NOT the probability that a proposed
    root cause is correct.

    Historical evidence alone cannot produce
    HIGH confidence.
    """

    clarity = calculate_ticket_clarity(
        ticket_description
    )

    similarity = calculate_similarity_score(
        similar_tickets,
        resolved_tickets
    )

    historical = calculate_historical_evidence_score(
        resolved_tickets
    )

    consistency = calculate_evidence_consistency_score(
        resolved_tickets
    )

    specificity = calculate_diagnostic_specificity_score(
        ticket_description
    )

    total_score = (
        clarity
        + similarity
        + historical
        + consistency
        + specificity
    )

    # Guardrail:
    # Weak current-ticket evidence must not be
    # compensated for by historical evidence alone.
    if specificity <= 3:
        total_score = min(total_score, 59)

    elif specificity <= 7:
        total_score = min(total_score, 79)

    total_score = min(total_score, 100)

    if total_score <= 39:
        confidence_level = "LOW"

    elif total_score <= 79:
        confidence_level = "MEDIUM"

    else:
        confidence_level = "HIGH"

    return {
        "confidence_score": total_score,
        "confidence_level": confidence_level,
        "score_breakdown": {
            "ticket_clarity": clarity,
            "historical_similarity": similarity,
            "relevant_resolution": historical,
            "evidence_consistency": consistency,
            "diagnostic_specificity": specificity
        }
    }
