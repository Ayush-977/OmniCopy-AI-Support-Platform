
def split_ticket_document(description: str):
    problem, separator, resolution = description.partition(
        "\nResolution:"
    )

    return (
        problem,
        resolution.strip() if separator else None
    )



def filter_historical_resolutions(resolved_tickets: list, evaluations: list):
    evaluation_map = {
        str(item.ticket_id): item
        for item in evaluations
    }

    evaluated_resolutions = []
    valid_relevance = {"RELEVANT", "IRRELEVANT", "UNCERTAIN"}

    for ticket in resolved_tickets:
        ticket_id = str(ticket["ticket_id"])

        description = ticket.get("description", "")
        metadata = ticket.get("metadata") or {}

        # Support the new separate resolution field.
        resolution = (
            ticket.get("resolution")
            or metadata.get("resolution")
        )

        # Backward compatibility with older indexed documents.
        if not resolution:
            description, resolution = split_ticket_document(description)

        result = evaluation_map.get(ticket_id)

        relevance = "UNCERTAIN"
        reason = "No valid evaluation was returned."

        if result:
            relevance = result.relevance
            reason = result.reason

        if relevance not in valid_relevance:
            relevance = "UNCERTAIN"
            reason = "Invalid evaluation category."

        if not isinstance(resolution, str) or not resolution.strip():
            relevance = "UNCERTAIN"
            reason = "No recorded resolution is available."
            resolution = None

        evaluated_ticket = {
            "ticket_id": ticket_id,
            "description": description,
            "relevance": relevance,
            "reason": reason
        }

        if relevance == "RELEVANT":
            evaluated_ticket["resolution"] = resolution.strip()

        evaluated_resolutions.append(evaluated_ticket)

    return evaluated_resolutions
