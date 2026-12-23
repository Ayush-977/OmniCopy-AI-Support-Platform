# Evaluation guide

These are synthetic regression tests. They measure how well ranking retrieves tickets with the same label. They do not measure how often an AI answer resolves a user problem.

## Retrieval

Run these commands at the project root with Python 3.12 and the full requirements installed. The neural run needs cached Chroma all-MiniLM-L6-v2 and FlashRank ms-marco-TinyBERT-L-2-v2 weights or access to download them. Set RANKER_DIR to the parent of the cached FlashRank directory. ONNX telemetry is explicitly disabled.

```sh
python -m evaluation.benchmark --out lexical.json
python -m evaluation.benchmark --neural --out evaluation/results.json
python -m evaluation.challenge
```

The reference set has 24 authored issues, five templated ticket variants each and 48 comparison queries. The additional 120 individually written paraphrases use the same 24 topics and records. These are related examples, so similarity to the reference text can inflate scores. The second set was evaluated after choosing Auto. Neither set is a customer holdout. There are no unanswerable queries in these tests. Test unrelated tickets and noisy histories from your own domain before relying on any cutoff.

| Method | Comparison Recall@5 | Comparison MRR@5 | Additional Recall@5 | Additional MRR@5 |
| --- | ---: | ---: | ---: | ---: |
| Original keyword | 43.75% | 0.5729 | 69.33% | 0.8411 |
| BM25 with expansion | 52.92% | 0.6441 | — | — |
| MiniLM | 84.58% | 0.9444 | 90.00% | 0.9688 |
| Hybrid | 73.75% | 0.8635 | — | — |
| Hybrid and TinyBERT | 73.33% | 0.8531 | — | — |
| Auto | 85.42% | 0.9375 | 90.17% | 0.9729 |

Each query has five relevant records. Recall divides relevant hits by five known positives and precision divides by five slots, so both are equal here. MRR uses the reciprocal rank of the first correct result in the top five and zero on a miss. The comparison times a warm query against precomputed in-memory corpus vectors. The additional set embeds queries in batches and reports no latency. Production searches first filter owner and metadata in SQL, cap the candidate pool at the latest 1,500 matching tickets, and use at most 40 vector neighbors. Cache entries contain rankings for two minutes. Local mode uses only lexical ranking.

## API read load

Use a disposable server on loopback with registration enabled. The test adds one random account and ten synthetic tickets. Never point it at a persistent deployment. The recorded run used Uvicorn, PostgreSQL, Redis, a Chroma service and Celery. The measured portion covers 160 GET requests with eight concurrent clients across tickets, dashboard analytics, operations and account details. Registration, creation, embedding and generation are outside the measured interval.

```sh
python -m evaluation.load --port 8000 --out evaluation/load.json
python -m evaluation.publish
```

Recorded p50 was 25.89 ms, p95 was 57.26 ms and p99 was 68.98 ms. There were 0 errors and throughput was 262.25 reads/second during this short local run. This is a smoke test, not a capacity guarantee. The publish command only refreshes web/benchmarks.js with the selected synthetic JSON files. Do not place private or customer data in the web directory.

## Answer quality

With a configured provider, generate a report before resolving each test ticket. Have a reviewer compare the leading cause, supporting claims and every proposed check with the actual fix. Choose **Review actual fix** after resolution, then **AI operations** and **Export reviews**. Keep the export private.

```sh
python -m evaluation.outcomes reviewed-outcomes.json
```

The scorer groups by prompt version, excludes unknown labels from the grounded and correct-cause denominators, and reports the fraction of checks marked unsupported, helpful-check rate, latency and available price estimates. A fully grounded report is a human judgement. Missing flags can understate the unsupported rate. Evidence bands are compared with observed outcomes and are not calibrated probabilities. Export a snapshot before editing, regenerating or reopening a ticket because the active review belongs to its latest report and resolution. No live answer-quality, provider latency or cost result has been assumed.

For a deployment benchmark, sample unseen resolved tickets across teams and dates, redact private details, keep final fixes hidden until review and exclude later records from retrieval. Include sparse descriptions, no matches, conflicting fixes and known failed actions. Compare prompt versions on identical frozen cases with independent reviewers. Report coverage, disagreements, errors, latency and cost alongside averages.
