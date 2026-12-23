"""Bake an explicitly selected synthetic benchmark into the offline dashboard."""

import json

from evaluation.benchmark import ROOT, data

if __name__ == "__main__":
    results = json.loads((ROOT / "results.json").read_text())
    results["challenge"] = json.loads((ROOT / "challenge.json").read_text())
    results["docs"] = data()[0]
    results["load"] = json.loads((ROOT / "load.json").read_text())
    (ROOT.parent / "web/benchmarks.js").write_text(
        "const BENCH="
        + json.dumps(results, separators=(",", ":")).replace("<", r"\u003c")
        + ";\n"
    )
