"""Small private runbook corpus. Only the owner's rows ever enter ranking."""

import asyncio, hashlib, json, logging, re
from functools import lru_cache
from threading import Lock
from sqlalchemy import select
from app.core.config import settings
from app.models.knowledge import Article
from app.services.ranking import rank, terms, rewrite
from app.services.instrument import note


def fingerprint(text):
    return hashlib.sha256(" ".join(text.casefold().split()).encode()).hexdigest()


def split(text):
    # Paragraph boundaries where possible, with overlap across hard cuts.
    chunks = []
    text = text.strip()
    while text:
        end = min(len(text), 900)
        if end < len(text):
            end = next(
                (
                    n + 1
                    for sep in ("\n", ". ", " ")
                    if (n := text.rfind(sep, 500, 900)) >= 500
                ),
                end,
            )
        chunks.append(text[:end].strip())
        if end == len(text):
            break
        overlap = text.find(" ", end - 100, end)
        text = text[overlap + 1 if overlap >= 0 else end :].lstrip()
    return chunks


_lock = Lock()


@lru_cache(maxsize=1)
def model():
    import onnxruntime

    onnxruntime.disable_telemetry_events()
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    return DefaultEmbeddingFunction()


def embed(texts):
    with _lock:
        return [[round(float(n), 6) for n in v] for v in model()(texts)]


async def embeddings(texts):
    if settings.local:
        return None
    try:
        return await asyncio.wait_for(asyncio.to_thread(embed, texts), 30)
    except Exception:
        logging.warning("Knowledge embeddings unavailable. Using BM25.")
        return None


def shortlist(query, rows, vector, limit):
    docs = {}
    meta = {}
    cos = {}
    generic = {
        "help",
        "problem",
        "issue",
        "working",
        "work",
        "support",
        "app",
        "error",
        "can",
        "cannot",
        "try",
        "need",
        "ticket",
        "after",
        "when",
        "failed",
        "fails",
        "please",
        "using",
        "from",
        "team",
        "our",
        "their",
        "they",
        "why",
        "what",
        "only",
        "could",
        "should",
        "any",
        "steps",
        "check",
        "users",
        "user",
        "today",
        "start",
        "first",
        "about",
        "with",
        "without",
        "still",
        "does",
        "some",
        "have",
        "there",
        "that",
        "into",
        "every",
        "before",
        "more",
        "then",
        "getting",
        "getting",
        "new",
        "shows",
        "current",
        "your",
        "here",
        "just",
        "will",
        "would",
        "get",
        "happens",
    }
    q = set(terms(rewrite(query))) - generic
    for row in rows:
        for i, part in enumerate(row.passages):
            k = f"{row.id}:{i}"
            text = row.title + "\n" + part
            similarity = 0
            if vector and row.vectors and i < len(row.vectors):
                similarity = sum(
                    x * y for x, y in zip(vector, row.vectors[i], strict=True)
                )
            matched = q.intersection(terms(text))
            if similarity < 0.46 and not (
                len(matched) >= 2
                or any(
                    len(w) >= 6
                    or any(c.isdigit() for c in w)
                    or w
                    in {
                        "api",
                        "login",
                        "sync",
                        "cache",
                        "403",
                        "504",
                        "sso",
                        "mfa",
                        "otp",
                        "dns",
                        "smtp",
                        "csv",
                        "pdf",
                        "redis",
                        "oauth",
                    }
                    for w in matched
                )
            ):
                continue
            if similarity >= 0.46:
                cos[k] = similarity
            docs[k] = text
            meta[k] = (row, i, part)
    selected = []
    seen = set()
    seen_content = []
    for k, score in rank(query, docs, cos, limit=40, min_score=0.1):
        row, i, part = meta[k]
        if row.id in seen:
            continue
        tokens = set(terms(part))
        if not tokens or any(
            len(tokens & prior) / len(tokens | prior) >= 0.8 for prior in seen_content
        ):
            continue
        seen_content.append(tokens)
        seen.add(row.id)
        selected.append(
            dict(
                ref=f"K{len(selected) + 1}",
                article_id=row.id,
                title=row.title,
                section=i + 1,
                excerpt=part,
                score=score,
            )
        )
        if len(selected) >= limit:
            break
    return selected


async def search_articles(db, owner, query, limit=4):
    rows = (
        await db.scalars(
            select(Article)
            .where(Article.owner == owner)
            .order_by(Article.created_at.desc(), Article.id)
        )
    ).all()
    if not rows:
        return []
    vec = await embeddings([query[:1200]]) if any(r.vectors for r in rows) else None
    found = await asyncio.to_thread(
        shortlist, query, rows, vec[0] if vec else None, limit
    )
    note(knowledge_ids=[r["article_id"] for r in found])
    return found


def context(found):
    return json.dumps(
        [{k: r[k] for k in ("ref", "title", "section", "excerpt")} for r in found],
        ensure_ascii=False,
    )


def checked_sources(items, found):
    """Keep only issued refs. Invalid references cannot support a conclusion."""
    valid = {r["ref"] for r in found}
    used = set()
    endorsed = set()
    invalid = 0
    for key in ("likely_causes", "initial_steps", "further_investigation"):
        for item in items[key]:
            s = item["suggestion"]
            refs = set(s.get("knowledge_refs", []))
            approved = valid.intersection(item.pop("grounded_refs", []))
            s["knowledge_refs"] = sorted(refs & approved)
            if refs - approved or (
                s.get("evidence_source") == "KNOWLEDGE_BASE" and not refs
            ):
                invalid += 1
                if item["status"] != "UNSUPPORTED":
                    item.update(
                        status="UNVERIFIED",
                        classification="PLAUSIBLE_UNVERIFIED",
                        reason="The cited passage was unavailable. Verify this suggestion manually.",
                    )
                if "status" in s:
                    s["status"] = "UNVERIFIED"
            used.update(refs & approved)
            if item["status"] == "SUPPORTED" and key != "further_investigation":
                endorsed.update(refs & approved)
    return {
        "retrieved": len(found),
        "rejected": invalid,
        "sources": [
            {k: r[k] for k in ("ref", "article_id", "title", "section")}
            | dict(supported=r["ref"] in endorsed)
            for r in found
            if r["ref"] in used
        ],
    }


def chat_references(reply, found):
    lookup = {r["ref"]: r for r in found}
    used = {}

    def replace(m):
        key = m.group(1).upper()
        if key not in lookup:
            return "[unverified source]"
        used[key] = lookup[key]
        return f"[{key}]"

    reply = re.sub(r"\[(K\d+)\]", replace, reply, flags=re.I)
    if used:
        reply += "\n\nKnowledge sources\n" + "\n".join(
            f"[{key}] {r['title']} · section {r['section']}" for key, r in used.items()
        )
    return reply
