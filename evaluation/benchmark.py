"""Synthetic retrieval regression benchmark, no LLM and no user data."""

import argparse
import json
import math
import random
import re
import statistics
import time
from pathlib import Path

from app.services.ranking import choose, rank, rerank

ROOT = Path(__file__).parent


def data():
    docs = []
    queries = []
    variants = [
        "{t}. {d}.",
        "Help needed with {t}. {d} on the desktop.",
        "Production incident. {d}. Reproduced during review.",
        "After an update, {d}. Support ticket about {t}.",
        "Customer report from the design team. {d}. First noticed this morning.",
    ]
    for line in (ROOT / "scenarios.txt").read_text().splitlines():
        label, title, desc, fix, q1, q2 = line.split("|")
        for ix, fmt in enumerate(variants):
            docs.append(
                dict(label=label, text=fmt.format(t=title, d=desc), resolution=fix)
            )
        for query in (q1, q2):
            queries.append(dict(query=query, label=label))
    random.Random(781).shuffle(docs)
    return {str(i + 1): doc for i, doc in enumerate(docs)}, queries


def original(query, docs):
    def words(s):
        return set(re.findall(r"\w{3,}", s.lower())) - set(
            "the for and with from that this are when have".split()
        )

    w = words(query)
    vals = {
        k: len(w & words(t)) / len(w | words(t))
        for k, t in docs.items()
        if w & words(t)
    }
    return sorted(vals, key=vals.get, reverse=True)[:5]


def measure(ids, truth):
    hits = [i for i, k in enumerate(ids[:5], 1) if k in truth]
    return dict(
        recall_at_5=len(hits) / len(truth),
        precision_at_5=len(hits) / 5,
        mrr_at_5=1 / hits[0] if hits else 0,
    )


def run(neural=False):
    records, queries = data()
    docs = {k: d["text"] for k, d in records.items()}
    strategies = ["Original keyword", "BM25"]
    if neural:
        import onnxruntime as ort

        ort.disable_telemetry_events()
        import numpy as np
        from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

        embed = DefaultEmbeddingFunction()
        matrix = np.array(embed(list(docs.values())))
        rerank("warmup", {"0": "Ticket index"})
        strategies += ["MiniLM", "Hybrid", "Hybrid + TinyBERT", "Auto"]
    rows = []
    for row in queries:
        q = row["query"]
        truth = {k for k, t in records.items() if t["label"] == row["label"]}
        for method in strategies:
            ts = time.perf_counter()
            if method == "Original keyword":
                ids = original(q, docs)
            elif method == "BM25":
                ids = [k for k, _ in rank(q, docs)]
            else:
                sims = dict(zip(docs, map(float, matrix @ embed([q])[0])))
                if method == "MiniLM":
                    ids = sorted(sims, key=sims.get, reverse=True)[:5]
                elif method == "Auto":
                    ids = [k for k, _ in choose(q, docs, sims)]
                else:
                    ids = [
                        k
                        for k, _ in rank(
                            q,
                            docs,
                            sims,
                            cross=rerank if "TinyBERT" in method else None,
                        )
                    ]
            rows.append(
                {
                    **row,
                    "method": method,
                    "ms": (time.perf_counter() - ts) * 1000,
                    "hits": ids,
                    **measure(ids, truth),
                }
            )
    summary = []
    for method in strategies:
        subset = [r for r in rows if r["method"] == method]
        summary.append(
            dict(
                method=method,
                p95_ms=round(
                    sorted(r["ms"] for r in subset)[math.ceil(0.95 * len(subset)) - 1],
                    2,
                ),
                **{
                    metric: round(statistics.mean(r[metric] for r in subset), 4)
                    for metric in ("recall_at_5", "precision_at_5", "mrr_at_5")
                },
            )
        )
    return dict(corpus=len(docs), queries=len(queries), summary=summary, rows=rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--neural", action="store_true")
    p.add_argument("--out", type=Path, default=ROOT / "results.json")
    args = p.parse_args()
    result = run(args.neural)
    args.out.write_text(json.dumps(result, indent=2))
    print(result["summary"])
