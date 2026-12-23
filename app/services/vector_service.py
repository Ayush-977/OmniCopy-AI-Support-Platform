from app.core.config import settings
from app.services.local_search import search
from app.core.chroma import ticket_collection


def _format_results(results: dict) -> list[dict]:
    tickets = []

    ids = results.get("ids", [[]])[0] or []
    documents = results.get("documents", [[]])[0] or []
    metadatas = results.get("metadatas", [[]])[0] or []
    distances = results.get("distances", [[]])[0] or []

    for index, record_id in enumerate(ids):
        metadata = (
            metadatas[index]
            if index < len(metadatas) and metadatas[index]
            else {}
        )
        tickets.append(
            {
                "ticket_id": str(record_id),
                "description": (
                    documents[index]
                    if index < len(documents)
                    else ""
                ),
                "resolution": metadata.get("resolution"),
                "metadata": metadata,
                "distance": (
                    distances[index]
                    if index < len(distances)
                    else None
                ),
            }
        )

    return tickets


def _owner_filter(user_id: int, exclude_ticket_id: int | None = None):
    conditions = [{"user_id": {"$eq": int(user_id)}}]

    if exclude_ticket_id is not None:
        conditions.append(
            {"ticket_id": {"$ne": int(exclude_ticket_id)}}
        )

    if len(conditions) == 1:
        return conditions[0]
    return {"$and": conditions}


def search_similar_tickets(
    query: str,
    user_id: int,
    limit: int = 3,
    exclude_ticket_id: int | None = None,
) -> list[dict]:
    query = query.strip()
    if not query:
        return []

    if settings.local:
        return search(query, user_id, limit, exclude_ticket_id)
    results = ticket_collection.query(
        query_texts=[query],
        n_results=max(1, min(int(limit), 40)),
        where=_owner_filter(user_id, exclude_ticket_id),
    )
    return _format_results(results)


def search_resolved_tickets(
    query: str,
    user_id: int,
    limit: int = 3,
    exclude_ticket_id: int | None = None,
) -> list[dict]:
    query = query.strip()
    if not query:
        return []

    if settings.local:
        return search(query, user_id, limit, exclude_ticket_id, resolved=True)
    owner_and_exclusion = _owner_filter(user_id, exclude_ticket_id)
    if "$and" in owner_and_exclusion:
        conditions = list(owner_and_exclusion["$and"])
    else:
        conditions = [owner_and_exclusion]

    conditions.append({"status": {"$eq": "RESOLVED"}})

    results = ticket_collection.query(
        query_texts=[query],
        n_results=max(1, min(int(limit), 40)),
        where={"$and": conditions},
    )
    return _format_results(results)


def index_ticket(ticket) -> None:
    if settings.local:
        return
    document = (
        f"Title: {ticket.title}\n"
        f"Description: {ticket.description}"
    )

    metadata = {
        "ticket_id": int(ticket.id),
        "user_id": int(ticket.created_by),
        "priority": str(ticket.priority),
        "status": str(ticket.status).upper(),
    }

    if ticket.resolution and ticket.resolution.strip():
        metadata["resolution"] = ticket.resolution.strip()

    ticket_collection.upsert(
        ids=[str(ticket.id)],
        documents=[document],
        metadatas=[metadata],
    )


def delete_ticket_index(ticket_id: int) -> None:
    if settings.local:
        return
    ticket_collection.delete(ids=[str(ticket_id)])
