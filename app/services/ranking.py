"""Reproducible ranking shared by API, reports and the offline evaluation."""

import math
import os
import re
from collections import Counter
from functools import lru_cache
from threading import Lock

STOP = set(
    "a an and are as at be but by do does for from has have how i in is it my of on or please that the this to was we when with you your".split()
)
ALIASES = {
    "sso": "single sign on login",
    "signin": "login",
    "login": "sign in",
    "mfa": "two factor authentication",
    "otp": "verification code",
    "latency": "slow delay",
    "timeout": "timed out",
    "invoice": "billing",
    "csv": "spreadsheet",
    "email": "mail",
    "sync": "synchronize",
    "403": "forbidden",
    "404": "missing",
    "429": "rate limit",
    "504": "gateway timeout",
    "pdf": "document",
    "webhook": "callback",
}
lock = Lock()


def terms(text):
    return [
        w
        for w in re.findall(r"[\w]+(?:[-.][\w]+)*", text.casefold())
        if w not in STOP and len(w) > 1
    ][:600]


def rewrite(query):
    words = terms(query)
    return " ".join(
        dict.fromkeys(
            [*words, *(part for w in words for part in ALIASES.get(w, "").split())]
        )
    )


def bm25(query, docs):
    if not docs:
        return {}
    counts = {k: Counter(terms(text)) for k, text in docs.items()}
    avg = sum(sum(v.values()) for v in counts.values()) / len(counts) or 1
    freq = Counter(w for bag in counts.values() for w in bag)
    q = set(terms(query))
    expand = set(terms(rewrite(query))) - q
    weights = {
        w: math.log(1 + (len(docs) - freq[w] + 0.5) / (freq[w] + 0.5))
        * (0.35 if w in expand else 2.5 if any(x.isdigit() for x in w) else 1)
        for w in q | expand
    }
    scores = {}
    for k, bag in counts.items():
        norm = 1.5 * (0.25 + 0.75 * sum(bag.values()) / avg)
        value = sum(
            weights[w] * bag[w] * 2.5 / (bag[w] + norm)
            for w in sorted(bag.keys() & weights.keys())
        )
        if value:
            scores[k] = value
    return scores


@lru_cache(maxsize=1)
def load_ranker():
    import onnxruntime as ort

    ort.disable_telemetry_events()
    from flashrank import Ranker

    return Ranker(
        model_name="ms-marco-TinyBERT-L-2-v2",
        cache_dir=os.getenv("RANKER_DIR", os.path.expanduser("~/.cache/omni-rank")),
        max_length=256,
    )


def rerank(query, docs):
    from flashrank import RerankRequest

    with lock:
        scores = load_ranker().rerank(
            RerankRequest(
                query=query[:650],
                passages=[{"id": k, "text": text[:1500]} for k, text in docs.items()],
            )
        )
    return {r["id"]: float(r["score"]) for r in scores}


def rank(query, docs, dense=None, limit=5, cross=None, min_score=0.12):
    """Dense values are cosine similarities. Never score text from resolutions."""
    lex = bm25(query, docs)
    dense = {k: v for k, v in (dense or {}).items() if k in docs and v >= 0.27}
    if not lex and not dense:
        return []

    def ordered(values):
        return sorted(values, key=lambda k: (-values[k], str(k)))

    fusion = Counter()
    for values in (lex, dense):
        for i, k in enumerate(ordered(values)[:40]):
            fusion[k] += 1 / (16 + i)
    shortlist = ordered(fusion)[: max(limit, 16)]
    neural = cross(query, {k: docs[k] for k in shortlist}) if cross else {}
    maximum = max(lex.values(), default=1)
    scores = {}
    for k in shortlist:
        score = (
            0.25 * 8 * fusion[k]
            + 0.32 * lex.get(k, 0) / maximum
            + 0.43 * max(0, dense.get(k, 0))
        )
        if cross:
            score = 0.60 * score + 0.40 * neural.get(k, 0)
        if score >= min_score:
            scores[k] = score
    return [(key, round(scores[key], 5)) for key in ordered(scores)[:limit]]


def choose(query, docs, dense, limit=5, mode="auto"):
    if mode == "auto" and not re.search(r"\b\w*\d{3,}\w*\b", query):
        matches = sorted(
            ((k, v) for k, v in dense.items() if k in docs and v >= 0.27),
            key=lambda t: -t[1],
        )
        if matches:
            return matches[:limit]
    return rank(query, docs, dense, limit, cross=rerank if mode == "cross" else None)
