from app.services.confidence_service import (
    calculate_confidence,
    calculate_diagnostic_specificity_score,
    calculate_evidence_consistency_score,
    calculate_historical_evidence_score,
    calculate_similarity_score,
    calculate_ticket_clarity,
)


def test_ticket_clarity_is_bounded():
    assert calculate_ticket_clarity("") == 0
    score = calculate_ticket_clarity(
        "Production API returns HTTP 503 for all users after deployment."
    )
    assert 0 <= score <= 20


def test_similarity_score_counts_only_unique_relevant_ticket_ids():
    similar = [
        {"ticket_id": "1", "relevance": "RELEVANT"},
        {"ticket_id": "2", "relevance": "RELEVANT"},
        {"ticket_id": "2", "relevance": "RELEVANT"},
        {"ticket_id": "3", "relevance": "UNCERTAIN"},
    ]
    assert calculate_similarity_score(similar, []) == 14


def test_similarity_score_does_not_double_count_resolved_tickets():
    similar = [
        {"ticket_id": "1", "relevance": "RELEVANT"},
        {"ticket_id": "2", "relevance": "RELEVANT"},
    ]
    resolved = [
        {
            "ticket_id": "1",
            "relevance": "RELEVANT",
            "resolution": "Restored the authentication service.",
        }
    ]
    assert calculate_similarity_score(similar, resolved) == 7


def test_historical_score_requires_relevant_nonempty_resolution():
    assert calculate_historical_evidence_score(
        [{"ticket_id": "1", "relevance": "UNCERTAIN", "resolution": "Fix"}]
    ) == 0

    assert calculate_historical_evidence_score(
        [
            {
                "ticket_id": "1",
                "relevance": "RELEVANT",
                "resolution": "Restored the authentication service.",
            }
        ]
    ) == 12


def test_evidence_consistency_is_bounded_and_requires_two_resolutions():
    one = [
        {
            "ticket_id": "1",
            "relevance": "RELEVANT",
            "resolution": "Restarted authentication service and restored login.",
        }
    ]
    assert calculate_evidence_consistency_score(one) == 0

    two = one + [
        {
            "ticket_id": "2",
            "relevance": "RELEVANT",
            "resolution": "Restarted authentication service and restored login.",
        }
    ]
    assert calculate_evidence_consistency_score(two) == 15


def test_diagnostic_specificity_is_bounded():
    score = calculate_diagnostic_specificity_score(
        "The backend returned HTTP 503 after deployment."
    )
    assert 0 <= score <= 15


def test_confidence_has_expected_breakdown_and_does_not_exceed_100():
    result = calculate_confidence(
        ticket_description=(
            "All users receive HTTP 503 from the backend after deployment. "
            "The issue started at 10:00 and happens on every login attempt."
        ),
        similar_tickets=[
            {"ticket_id": "1", "relevance": "RELEVANT"},
            {"ticket_id": "2", "relevance": "RELEVANT"},
        ],
        resolved_tickets=[
            {
                "ticket_id": "3",
                "relevance": "RELEVANT",
                "resolution": "Restored backend service health.",
            }
        ],
    )

    assert 0 <= result["confidence_score"] <= 100
    assert result["confidence_level"] in {"LOW", "MEDIUM", "HIGH"}
    assert set(result["score_breakdown"]) == {
        "ticket_clarity",
        "historical_similarity",
        "relevant_resolution",
        "evidence_consistency",
        "diagnostic_specificity",
    }


def test_weak_current_ticket_specificity_caps_confidence():
    result = calculate_confidence(
        ticket_description="The whole system is down and nobody can log in.",
        similar_tickets=[
            {"ticket_id": str(i), "relevance": "RELEVANT"}
            for i in range(1, 6)
        ],
        resolved_tickets=[
            {
                "ticket_id": str(i + 10),
                "relevance": "RELEVANT",
                "resolution": "Restored the authentication service.",
            }
            for i in range(1, 6)
        ],
    )

    assert result["score_breakdown"]["diagnostic_specificity"] <= 3
    assert result["confidence_score"] <= 59
