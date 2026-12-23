from types import SimpleNamespace

import pytest

import app.services.ai_service as ai_service
from app.services.ai_service import (
    CauseValidation,
    FurtherInvestigation,
    InvestigationValidation,
    LikelyCause,
    ResolutionEvaluation,
    ResolutionEvaluationResponse,
    StepValidation,
    SuggestionValidationResponse,
    TicketSuggestions,
    TroubleshootingStep,
    build_evidence_aware_suggestions,
    has_complete_validation_coverage,
    normalize_suggestion_validations,
)
from app.services.resolution_filter import filter_historical_resolutions


def make_suggestions():
    return TicketSuggestions(
        incident_summary="Users cannot sign in to the application.",
        likely_causes=[
            LikelyCause(
                cause="Authentication service unavailable",
                evidence="The ticket reports that sign-in is failing.",
                evidence_source="CURRENT_TICKET",
                status="UNVERIFIED",
            )
        ],
        initial_steps=[
            TroubleshootingStep(
                step=1,
                action="Check authentication service health.",
                expected_result="The health endpoint responds successfully.",
                priority="HIGH",
                if_result_positive="Review recent authentication errors.",
                if_result_negative="Escalate to the identity platform owner.",
            )
        ],
        further_investigation=[
            FurtherInvestigation(
                area="Deployment history",
                action="Review recent authentication service releases.",
                purpose="Identify whether the outage followed a release.",
            )
        ],
        historical_resolution_summary="No verified historical resolution.",
        escalation_criteria="Escalate if the authentication service is unavailable.",
    )


def test_evaluation_response_tracks_completeness():
    response = ResolutionEvaluationResponse(
        evaluations=[
            ResolutionEvaluation(
                ticket_id="10",
                relevance="RELEVANT",
                reason="The recorded fix addresses the same authentication issue.",
            )
        ],
        evaluation_status="PARTIAL",
        evaluated_count=1,
        total_count=3,
    )

    assert response.evaluation_status == "PARTIAL"
    assert response.evaluated_count == 1
    assert response.total_count == 3


def test_filter_historical_resolutions_only_exposes_relevant_resolution():
    tickets = [
        {
            "ticket_id": "10",
            "description": "Title: Login\nDescription: Sign-in fails",
            "resolution": "Corrected the identity provider configuration.",
        },
        {
            "ticket_id": "11",
            "description": "Title: Email\nDescription: Mail is unavailable",
            "resolution": "Restarted the mail relay.",
        },
    ]
    evaluations = [
        SimpleNamespace(
            ticket_id="10",
            relevance="RELEVANT",
            reason="The resolution directly addresses sign-in.",
        ),
        SimpleNamespace(
            ticket_id="11",
            relevance="IRRELEVANT",
            reason="This is a separate mail-system issue.",
        ),
    ]

    result = filter_historical_resolutions(tickets, evaluations)

    assert result[0]["relevance"] == "RELEVANT"
    assert result[0]["resolution"] == ("Corrected the identity provider configuration.")
    assert result[1]["relevance"] == "IRRELEVANT"
    assert "resolution" not in result[1]


def test_missing_evaluation_is_uncertain_and_does_not_expose_resolution():
    tickets = [
        {
            "ticket_id": "12",
            "description": "Title: Login\nDescription: Sign-in fails",
            "resolution": "Reset the password.",
        }
    ]

    result = filter_historical_resolutions(tickets, [])

    assert result[0]["relevance"] == "UNCERTAIN"
    assert "resolution" not in result[0]


def test_normalizer_fills_missing_and_duplicate_validation_results():
    suggestions = make_suggestions()
    validation = SuggestionValidationResponse(
        cause_validations=[
            CauseValidation(
                cause_index=0,
                status="SUPPORTED",
                reason="The ticket contains direct evidence.",
            ),
            CauseValidation(
                cause_index=0,
                status="UNSUPPORTED",
                reason="Duplicate result should not be trusted.",
            ),
        ],
        step_validations=[],
        investigation_validations=[
            InvestigationValidation(
                item_index=0,
                status="SUPPORTED",
                reason="A release review is relevant.",
            )
        ],
    )

    normalized = normalize_suggestion_validations(
        validation,
        suggestions,
    )

    assert normalized.cause_validations[0].status == "UNVERIFIED"
    assert normalized.step_validations[0].status == "UNVERIFIED"
    assert normalized.investigation_validations[0].status == "SUPPORTED"


def test_evidence_aware_report_keeps_validation_separate_from_ai_status():
    suggestions = make_suggestions()
    validation = SuggestionValidationResponse(
        cause_validations=[
            CauseValidation(
                cause_index=0,
                status="UNVERIFIED",
                reason="A sign-in failure does not establish service downtime.",
            )
        ],
        step_validations=[
            StepValidation(
                step_number=1,
                status="SUPPORTED",
                reason="A health check is a safe diagnostic.",
            )
        ],
        investigation_validations=[
            InvestigationValidation(
                item_index=0,
                status="SUPPORTED",
                reason="Release history may reveal a relevant change.",
            )
        ],
    )

    report = build_evidence_aware_suggestions(suggestions, validation)

    assert report["likely_causes"][0]["status"] == "UNVERIFIED"
    assert report["likely_causes"][0]["classification"] == "PLAUSIBLE_UNVERIFIED"
    assert report["initial_steps"][0]["status"] == "SUPPORTED"
    assert report["further_investigation"][0]["status"] == "SUPPORTED"


@pytest.mark.asyncio
async def test_evaluate_resolutions_reports_complete_results(monkeypatch):
    async def fake_run(prompt):
        return SimpleNamespace(
            output=ResolutionEvaluationResponse(
                evaluations=[
                    ResolutionEvaluation(
                        ticket_id="21",
                        relevance="RELEVANT",
                        reason="Both tickets concern the identity provider.",
                    )
                ]
            )
        )

    monkeypatch.setattr(
        ai_service.evaluation_agent,
        "run",
        fake_run,
    )

    result = await ai_service.evaluate_resolutions(
        "Users cannot sign in.",
        [
            {
                "ticket_id": "21",
                "description": "Identity provider login failure",
                "resolution": "Restored the identity provider service.",
            }
        ],
    )

    assert result.evaluation_status == "COMPLETE"
    assert result.evaluated_count == 1
    assert result.total_count == 1


@pytest.mark.asyncio
async def test_evaluate_resolutions_empty_history_is_complete():
    result = await ai_service.evaluate_resolutions(
        "Users cannot sign in.",
        [],
    )

    assert result.evaluation_status == "COMPLETE"
    assert result.evaluated_count == 0
    assert result.total_count == 0


@pytest.mark.asyncio
async def test_validate_suggestions_returns_unverified_on_provider_failure(monkeypatch):
    async def fake_run(prompt):
        raise RuntimeError("provider unavailable")

    monkeypatch.setattr(
        ai_service.suggestion_validation_agent,
        "run",
        fake_run,
    )

    validation, status, message = await ai_service.validate_suggestions(
        ticket_description="Users cannot sign in.",
        suggestions=make_suggestions(),
        similar_tickets=[],
        resolved_tickets=[],
    )

    assert status == "FAILED"
    assert "manual review" in message.lower()
    assert validation.cause_validations[0].status == "UNVERIFIED"
    assert validation.step_validations[0].status == "UNVERIFIED"
    assert validation.investigation_validations[0].status == "UNVERIFIED"


def test_validation_coverage_detects_missing_items():
    suggestions = make_suggestions()
    incomplete = SuggestionValidationResponse(
        cause_validations=[],
        step_validations=[
            StepValidation(
                step_number=1,
                status="SUPPORTED",
                reason="The health check is relevant.",
            )
        ],
        investigation_validations=[],
    )

    assert not has_complete_validation_coverage(
        incomplete,
        suggestions,
    )


def test_validation_coverage_accepts_a_complete_result():
    suggestions = make_suggestions()
    complete = SuggestionValidationResponse(
        cause_validations=[
            CauseValidation(
                cause_index=0,
                status="UNVERIFIED",
                reason="The cause is plausible but not established.",
            )
        ],
        step_validations=[
            StepValidation(
                step_number=1,
                status="SUPPORTED",
                reason="This is a safe diagnostic check.",
            )
        ],
        investigation_validations=[
            InvestigationValidation(
                item_index=0,
                status="SUPPORTED",
                reason="The deployment review adds useful evidence.",
            )
        ],
    )

    assert has_complete_validation_coverage(complete, suggestions)


@pytest.mark.asyncio
async def test_evaluate_resolutions_marks_unprocessed_items_partial(monkeypatch):
    class FakeRateLimitError(Exception):
        pass

    monkeypatch.setattr(
        ai_service,
        "ModelRateLimitError",
        FakeRateLimitError,
    )

    calls = 0

    async def fake_run(prompt):
        nonlocal calls
        calls += 1

        if calls == 2:
            raise FakeRateLimitError("rate limit")

        return SimpleNamespace(
            output=ResolutionEvaluationResponse(
                evaluations=[
                    ResolutionEvaluation(
                        ticket_id="31",
                        relevance="RELEVANT",
                        reason="The resolution addresses the same service issue.",
                    )
                ]
            )
        )

    monkeypatch.setattr(
        ai_service.evaluation_agent,
        "run",
        fake_run,
    )

    result = await ai_service.evaluate_resolutions(
        "The application service is unavailable.",
        [
            {
                "ticket_id": "31",
                "description": "App unavailable",
                "resolution": "Restored app",
            },
            {
                "ticket_id": "32",
                "description": "App unavailable",
                "resolution": "Restarted app",
            },
            {
                "ticket_id": "33",
                "description": "App unavailable",
                "resolution": "Fixed app",
            },
        ],
    )

    assert result.evaluation_status == "PARTIAL"
    assert result.evaluated_count == 1
    assert result.total_count == 3
    assert len(result.evaluations) == 3
    assert result.evaluations[1].relevance == "UNCERTAIN"
    assert "rate limit" in result.evaluations[1].reason.lower()


def test_streamed_draft_uses_plain_text_and_defers_verdicts():
    draft = make_suggestions()
    draft.likely_causes[0].status = "CONFIRMED"
    text = ai_service.format_partial_suggestions(draft)
    assert text.startswith("Incident summary\nUsers cannot sign in")
    assert "1. Check authentication service health." in text
    assert "awaiting review" in text
    assert "CONFIRMED" not in text
    assert "###" not in text and "**" not in text
    assert ai_service.format_partial_suggestions(SimpleNamespace()) == ""


@pytest.mark.asyncio
async def test_batched_ids_ignore_duplicates_and_invented_ids(monkeypatch):
    async def run(prompt):
        return SimpleNamespace(
            output=ResolutionEvaluationResponse(
                evaluations=[
                    ResolutionEvaluation(
                        ticket_id=k, relevance="RELEVANT", reason="match"
                    )
                    for k in ("8", "8", "9", "99")
                ]
            )
        )

    monkeypatch.setattr(ai_service.evaluation_agent, "run", run)
    result = await ai_service.batch_resolutions(
        "sync failure", [{"ticket_id": "8"}, {"ticket_id": "9"}]
    )
    assert result.evaluation_status == "PARTIAL"
    assert [r.ticket_id for r in result.evaluations] == ["9"]
