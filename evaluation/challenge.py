"""Additional synthetic paraphrases. The strategy is fixed before evaluation."""

import json
import statistics

from app.services.ranking import choose
from evaluation.benchmark import ROOT, data, measure, original


def challenge():
    for line in (ROOT / "challenge.txt").read_text().splitlines():
        label, *queries = line.split("|")
        for q in queries:
            yield label, q


def evaluate():
    import onnxruntime as ort

    ort.disable_telemetry_events()
    import numpy as np
    from chromadb.utils.embedding_functions import DefaultEmbeddingFunction

    model = DefaultEmbeddingFunction()
    records, _ = data()
    docs = {k: t["text"] for k, t in records.items()}
    matrix = np.asarray(model(list(docs.values())))
    cases = list(challenge())
    vectors = model([q for label, q in cases])
    results = []
    for (label, q), vec in zip(cases, vectors, strict=True):
        sims = dict(zip(docs, map(float, matrix @ vec)))
        relevant = {k for k, t in records.items() if t["label"] == label}
        methods = {
            "Auto": [k for k, v in choose(q, docs, sims)],
            "Original keyword": original(q, docs),
            "MiniLM": sorted(sims, key=sims.get, reverse=True)[:5],
        }
        for method, hits in methods.items():
            results.append(
                dict(
                    method=method,
                    query=q,
                    label=label,
                    hits=hits,
                    **measure(hits, relevant),
                )
            )
    summary = {
        m: {
            metric: round(
                statistics.mean(r[metric] for r in results if r["method"] == m), 4
            )
            for metric in ("recall_at_5", "precision_at_5", "mrr_at_5")
        }
        for m in methods
    }
    return {"queries": len(cases), "summary": summary, "rows": results}


if __name__ == "__main__":
    results = evaluate()
    print(results["summary"])
    (ROOT / "challenge.json").write_text(json.dumps(results, indent=2))
