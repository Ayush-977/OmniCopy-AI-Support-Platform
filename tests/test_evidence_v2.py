from app.services.confidence_service import calculate_confidence
from app.services.diagnosis import assess
from app.services.knowledge import split, checked_sources
from types import SimpleNamespace
from app.services.knowledge import shortlist

detail = "All users on production see HTTP 504 from the API after deployment when opening reports. The gateway returns a timeout after 30 seconds."


def score(
    text=detail,
    *,
    assessment=None,
    fix="Corrected upstream connection pool size",
    review="COMPLETED",
    support=True,
):
    history = [
        {"ticket_id": str(i), "resolution": r, "relevance": "RELEVANT"}
        for i, r in enumerate(["Increased gateway timeout", fix], 1)
    ]
    item = {
        "status": "SUPPORTED" if support else "UNVERIFIED",
        "suggestion": {"source_ticket_ids": [1, 2]},
    }
    docs = {"sources": [{"article_id": "one", "supported": support}]}
    return calculate_confidence(
        text,
        [],
        history,
        items={"likely_causes": [item], "initial_steps": [item]},
        assessment=assessment,
        knowledge=docs,
        validation_status=review,
    )


def test_rubric_limits_and_duplicate_fixes():
    r = score()
    assert r["confidence_score"] == 95 and r["confidence_level"] == "HIGH"
    assert score(fix="Increased gateway timeout.")["counts"]["fixes"] == 1
    assert score(text="Please help " * 100)["confidence_score"] <= 39
    assert score(review="PARTIAL")["confidence_score"] <= 59
    assert score(assessment={"rejected_citations": 1})["confidence_score"] <= 39
    assert score(support=False)["confidence_score"] == 35
    assert (
        calculate_confidence(
            "Login error",
            [],
            [
                {
                    "ticket_id": "7",
                    "resolution": "Check service logs",
                    "relevance": "RELEVANT",
                }
            ],
        )["counts"]["fixes"]
        == 0
    )


def test_review_must_back_passage_and_conflicts_lower_score():
    guide = {
        "article_id": "abc",
        "title": "Runbook",
        "section": 2,
        "ref": "K1",
        "excerpt": "Enable caching for this component.",
    }
    step = {"status": "SUPPORTED", "suggestion": {"knowledge_refs": ["K1"]}}
    items = {"initial_steps": [step], "likely_causes": [], "further_investigation": []}
    assert checked_sources(items, [guide])["rejected"] == 1
    assert step["status"] == "UNVERIFIED"
    step.update(
        status="SUPPORTED", grounded_refs=["K1"], suggestion={"knowledge_refs": ["K1"]}
    )
    a = assess(
        detail,
        items,
        [{"relevance": "RELEVANT", "resolution": "Disable caching", "ticket_id": "8"}],
        [guide],
    )
    assert a["conflicts"] and score(assessment=a)["confidence_score"] == 39


def test_passages_select_exact_section_and_avoid_duplicates():
    chunks = split(
        "Introduction and background. " * 50
        + "\nVPN gateway timeout. Inspect gateway connection logs."
    )
    assert len(chunks) > 1 and max(map(len, chunks)) <= 900
    doc = SimpleNamespace(title="Guide", id="a", vectors=None, passages=chunks)
    hits = shortlist("gateway timeout", [doc], None, 4)
    assert len(hits) == 1 and hits[0]["section"] == len(chunks)


def test_numbers_and_repeated_guide_content_do_not_inflate_scores():
    assert (
        calculate_confidence("Invoice 500 is missing", [], [])["score_breakdown"][
            "diagnostic_specificity"
        ]
        == 3
    )
    text = "If calendar sync stops, check the last successful sync time."
    articles = [
        SimpleNamespace(title="Calendar", id=i, vectors=None, passages=[text + "." * i])
        for i in (1, 2)
    ]
    assert len(shortlist("calendar sync", articles, None, 4)) == 1
