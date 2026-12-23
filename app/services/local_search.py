"""Keyword retrieval over the local SQLite database, scoped before ranking."""

import re
import sqlite3
from contextlib import closing

from sqlalchemy.engine import make_url

from app.core.config import settings


def _terms(text):
    return set(re.findall(r"\w{3,}", text.casefold())) - {
        "the",
        "for",
        "and",
        "with",
        "from",
        "that",
        "this",
        "are",
        "when",
        "have",
    }


def search(query, owner, limit, exclude, resolved=False):
    words = _terms(query)
    sql = "SELECT * FROM tickets WHERE created_by = ? AND id != ?"
    if resolved:
        sql += " AND status = 'RESOLVED'"
    matches = []
    with closing(sqlite3.connect(make_url(settings.DATABASE_URL).database)) as db:
        db.row_factory = sqlite3.Row
        for row in db.execute(sql, (owner, exclude or -1)):
            terms = _terms(row["title"] + " " + row["description"])
            if not words & terms:
                continue
            matches.append(
                {
                    "ticket_id": str(row["id"]),
                    "description": f"Title: {row['title']}\nDescription: {row['description']}",
                    "resolution": row["resolution"],
                    "metadata": {
                        k: row[k] for k in ("status", "priority", "resolution")
                    }
                    | {"ticket_id": row["id"], "user_id": owner},
                    "distance": 1 - len(words & terms) / len(words | terms),
                }
            )
    return sorted(matches, key=lambda item: item["distance"])[:limit]
