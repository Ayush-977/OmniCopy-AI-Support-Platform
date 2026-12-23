from app.services.diagnosis import assess
from app.services.ranking import choose, rank, rewrite
from evaluation.benchmark import data, measure


def test_ranking_bounds():
    docs = {"7": "Export timeout 504", "2": "Metadata missing"}
    assert choose("504", docs, {"99": 1})[0][0] == "7"
    assert "authentication" in rewrite("MFA")
    assert not rank("Unique", docs, {"2": 0.05})
    assert measure(["2", "7"], {"7", "3"}) == {
        "recall_at_5": 0.5,
        "precision_at_5": 0.2,
        "mrr_at_5": 0.5,
    }
    docs, queries = data()
    assert len(docs) == 120 and len(queries) == 48


def test_mismatched_evidence():
    step = {"suggestion": {"source_ticket_ids": [10, 20]}, "status": "SUPPORTED"}
    history = [
        dict(ticket_id="10", resolution="Enable caching", relevance="RELEVANT"),
        dict(ticket_id="11", resolution="Disable caching", relevance="RELEVANT"),
    ]
    result = assess(
        "Unable to login",
        dict(likely_causes=[], initial_steps=[step], further_investigation=[]),
        history,
    )
    assert result["conflicts"] and result["supported"] == 0
    assert step["suggestion"]["source_ticket_ids"] == [10]


def test_second_benchmark():
    from evaluation.challenge import challenge

    cases = list(challenge())
    assert len({q for l, q in cases}) == 120
    assert set(l for l, q in cases) == {r["label"] for r in data()[1]}


def test_reviews_are_not_probabilities():
    from evaluation.outcomes import summarize

    rows = [
        dict(
            review=dict(
                version="v",
                level="LOW",
                step=None,
                cause="unknown",
                grounded="unknown",
                unsupported=[1],
                checks={"1": "a", "2": "b"},
            )
        )
    ]
    summary = summarize(rows)["v"]
    assert (
        summary["fully_grounded_fraction"] is None
        and summary["flagged_check_fraction"] == 0.5
    )
    assert summary["cause_by_evidence"]["LOW"]["correct_fraction"] is None
