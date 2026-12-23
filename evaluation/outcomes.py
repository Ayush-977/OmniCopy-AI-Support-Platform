"""Summarize an owner's reviewed-outcomes.json locally, without sending text."""

import argparse
import json
import statistics
from collections import defaultdict
from pathlib import Path


def ratio(a, b):
    return round(a / b, 4) if b else None


def summarize(records):
    versions = defaultdict(list)
    for row in records:
        r = row["review"]
        versions[r["version"]].append(r)
    results = {}
    for version, rows in versions.items():
        judged = [r for r in rows if r["grounded"] in ("yes", "no")]
        calibration = {}
        for band in ("LOW", "MEDIUM", "HIGH"):
            bucket = [
                r
                for r in rows
                if r["level"] == band and r["cause"] in ("correct", "incorrect")
            ]
            calibration[band] = dict(
                n=len(bucket),
                correct_fraction=ratio(
                    sum(r["cause"] == "correct" for r in bucket), len(bucket)
                ),
            )
        measured = [r for r in rows if r.get("elapsed_ms") is not None]
        priced = [r for r in rows if r.get("usd") is not None]
        results[version] = dict(
            reviews=len(rows),
            assessed=len(judged),
            fully_grounded_fraction=ratio(
                sum(r["grounded"] == "yes" for r in judged), len(judged)
            ),
            flagged_check_fraction=ratio(
                sum(len(set(r["unsupported"])) for r in rows),
                sum(len(r["checks"]) for r in rows),
            ),
            helpful_check_fraction=ratio(sum(bool(r["step"]) for r in rows), len(rows)),
            mean_ms=statistics.mean(r["elapsed_ms"] for r in measured)
            if measured
            else None,
            priced=len(priced),
            mean_usd=statistics.mean(r["usd"] for r in priced) if priced else None,
            cause_by_evidence=calibration,
        )
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file", type=Path)
    print(
        json.dumps(
            summarize(json.loads(parser.parse_args().file.read_text())), indent=2
        )
    )
