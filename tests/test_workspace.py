"""Live routes and migrations with isolated SQLite and local model responses."""

import json

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic_ai.models.test import TestModel
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from alembic import command
from app.core.config import settings
from app.core.database import get_db
from app.main import app
from app.services import ai_service, conversation_service


@pytest.fixture
def client(monkeypatch, tmp_path):
    db = tmp_path / "workspace.db"
    url = f"sqlite+aiosqlite:///{db.as_posix()}"
    monkeypatch.setattr(settings, "DATABASE_URL", url)
    monkeypatch.setenv("GROQ_API_KEY", "test-local-model-only")
    command.upgrade(Config("alembic.ini"), "head")
    engine = create_async_engine(url)
    sessions = async_sessionmaker(engine, expire_on_commit=False)

    async def database():
        async with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = database
    try:
        with TestClient(app) as client:
            try:
                yield client
            finally:
                client.portal.call(engine.dispose)
    finally:
        app.dependency_overrides.pop(get_db)


def login(client, name):
    user = {
        "name": name,
        "email": name + "@example.com",
        "password": "ExampleOnly-2026",
    }
    assert client.post("/auth/register", json=user).status_code == 201
    response = client.post(
        "/auth/login", data={"username": user["email"], "password": user["password"]}
    )
    assert response.status_code == 200
    return {"Authorization": "Bearer " + response.json()["access_token"]}


problem = {
    "title": "Calendar outage",
    "description": "Calendar fails to sync on the desktop app.",
}


def test_ticket_lifecycle_and_isolation(client, monkeypatch):
    assert client.get("/").status_code == 200
    assert client.get("/health/ready").status_code == 200
    assert client.get("/tickets").status_code == 401
    a, b = login(client, "alice"), login(client, "ravi")
    created = client.post("/tickets", headers=a, json=problem)
    assert created.status_code == 201
    assert created.json()["priority"] == "URGENT"
    path = "/tickets/" + str(created.json()["id"])
    assert client.get("/tickets", headers=b).json() == []
    assert client.get(path + "/report", headers=b).status_code == 404
    assert client.patch(path, headers=b, json=problem).status_code == 404
    assert client.delete(path, headers=b).status_code == 404
    assert client.get("/tickets/search/similar?query=calendar", headers=b).json() == []
    assert (
        len(client.get("/tickets/search/similar?query=calendar", headers=a).json()) == 1
    )
    assert (
        client.patch(path, headers=a, json={**problem, "priority": "LOW"}).json()[
            "priority"
        ]
        == "LOW"
    )
    assert (
        client.patch(
            path + "/status", headers=a, json={"status": "RESOLVED"}
        ).status_code
        == 400
    )
    changed = client.patch(path + "/status", headers=a, json={"status": "IN_PROGRESS"})
    assert changed.json()["status"] == "IN_PROGRESS"
    result = client.post(
        path + "/resolve", headers=a, json={"resolution": "Reconnected the calendar."}
    )
    assert result.json()["resolved_at"]
    assert client.get("/analytics/dashboard", headers=a).json()["resolved_tickets"] == 1
    assert (
        client.post(
            path + "/feedback",
            headers=a,
            json={"selected_suggestion": "Review sync logs", "worked": True},
        ).status_code
        == 200
    )
    assert client.get("/analytics/feedback", headers=a).json()["success_rate"] == 100
    assert client.get("/analytics/feedback", headers=b).json()["total_feedback"] == 0
    monkeypatch.delenv("GROQ_API_KEY")
    assert client.post(path + "/suggestions", headers=a).status_code == 503
    assert client.delete(path, headers=a).status_code == 200
    assert client.get("/tickets", headers=a).json() == []
    assert client.get("/analytics/feedback", headers=a).json()["total_feedback"] == 0


def complete(res):
    assert "event: complete" in res.text, res.text
    return json.loads(res.text.split("event: complete\ndata: ")[-1])


def test_conversation_stream(client):
    a, b = login(client, "alice"), login(client, "ravi")
    ticket = client.post("/tickets", headers=a, json=problem).json()
    path = "/tickets/" + str(ticket["id"])
    reply = "Review the calendar sync logs first."
    with conversation_service.conversation_agent.override(
        model=TestModel(custom_output_text=reply)
    ):
        res = client.post(
            path + "/chat", headers=a, json={"message": "How do I start?"}
        )
    data = complete(res)
    assert data["reply"] == reply
    assert "event: chat_delta" in res.text
    thread = "/conversations/" + str(data["conversation_id"])
    assert len(client.get(thread, headers=a).json()["messages"]) == 2
    assert client.get(thread, headers=b).status_code == 404
    assert client.delete(path, headers=a).status_code == 200
    assert client.get(thread, headers=a).status_code == 404


def test_report_stream_persistence_and_edit(client):
    a = login(client, "alice")
    ticket = client.post("/tickets", headers=a, json=problem).json()
    path = "/tickets/" + str(ticket["id"])
    report = {
        "incident_summary": "Sync delayed.",
        "likely_causes": [
            {
                "cause": "Connectivity",
                "evidence": "No logs",
                "evidence_source": "GENERAL_KNOWLEDGE",
                "status": "UNVERIFIED",
            }
        ],
        "initial_steps": [
            {
                "step": 1,
                "action": "Inspect sync logs",
                "expected_result": "Sync completed",
                "priority": "HIGH",
                "if_result_positive": "Confirm timing",
                "if_result_negative": "Capture errors",
            }
        ],
        "further_investigation": [],
        "historical_resolution_summary": "None",
        "escalation_criteria": "Persistent errors",
    }
    with (
        ai_service.suggestion_agent.override(
            model=TestModel(custom_output_args=report)
        ),
        ai_service.suggestion_validation_agent.override(
            model=TestModel(custom_output_args={})
        ),
    ):
        res = client.post(path + "/suggestions", headers=a)
    data = complete(res)
    assert "event: progress" in res.text
    assert data["suggestions"]["incident_summary"] == report["incident_summary"]
    assert data["suggestions"]["initial_steps"][0]["status"] == "UNVERIFIED"
    assert client.get(path + "/report", headers=a).json() == data
    assert data["assessment"]["supported"] == 0
    review = {
        "run_id": data["run_id"],
        "step": 1,
        "cause": "unknown",
        "grounded": "yes",
    }
    assert client.post(path + "/review", headers=a, json=review).status_code == 409
    assert client.post(
        path + "/resolve", headers=a, json={"resolution": "Checked logs"}
    ).is_success
    assert client.post(path + "/review", headers=a, json=review).is_success
    ops = client.get("/operations", headers=a).json()
    assert ops["runs"][0]["stats"]["calls"][0]["output"] > 0
    assert ops["reviews"][0]["review"]["actual"] == "Checked logs"
    assert (
        client.patch(
            path, headers=a, json={**problem, "title": "New issue"}
        ).status_code
        == 200
    )
    assert client.get(path + "/report", headers=a).json() is None


def test_teams(client):
    admin, agent, owner, outsider = [
        login(client, x) for x in ("john", "amit", "priti", "alex")
    ]
    assert client.post("/team", headers=admin, json={"name": "Service desk"}).is_success
    for user, role in ((agent, "AGENT"), (owner, "CUSTOMER")):
        code = client.post("/team/invite", headers=admin, json={"role": role}).json()
        assert client.post("/team/join", headers=user, json=code).json()["role"] == role
        assert client.post("/team/join", headers=outsider, json=code).status_code == 400
    tid = client.post("/tickets", headers=owner, json=problem).json()["id"]
    assert not client.get("/team", headers=admin).json()["queue"]
    path = f"/team/share/{tid}"
    assert client.put(path + "?enabled=true", headers=agent).status_code == 404
    assert client.put(path + "?enabled=true", headers=owner).is_success
    assert not client.get("/team", headers=agent).json()["queue"]
    agent_id = client.get("/auth/me", headers=agent).json()["id"]
    for user in (owner, agent, outsider, admin):
        response = client.put(
            f"/team/assign/{tid}", headers=user, json={"agent_id": agent_id}
        )
        assert response.status_code == (200 if user == admin else 403)
    t = client.get("/team", headers=agent).json()["queue"][0]
    assert t["id"] == tid and "report" not in t
    assert client.get(f"/tickets/{tid}/report", headers=agent).status_code == 404
    assert client.put(
        f"/team/work/{tid}",
        headers=agent,
        json={"status": "RESOLVED", "resolution": "Restarted sync"},
    ).is_success
    assert (
        client.get(f"/tickets/{tid}", headers=owner).json()["resolution"]
        == "Restarted sync"
    )
    assert client.delete(f"/team/members/{agent_id}", headers=admin).is_success
    assert (
        client.put(
            f"/team/work/{tid}", headers=agent, json={"status": "PENDING"}
        ).status_code
        == 403
    )
    assert client.put(path + "?enabled=false", headers=owner).is_success
    assert not client.get("/team", headers=admin).json()["queue"]


def test_limits_and_metrics(client, monkeypatch):
    assert client.get("/metrics").status_code == 404
    monkeypatch.setenv("METRICS_TOKEN", "test-token")
    assert (
        "omnicopy_model_seconds"
        in client.get("/metrics", headers={"authorization": "Bearer test-token"}).text
    )
    monkeypatch.setenv("AUTH_PER_MINUTE", "0")
    assert client.post("/auth/login").status_code == 429


def test_questions_filters(client):
    a = login(client, "sammy")
    tid = client.post("/tickets", headers=a, json=problem).json()["id"]
    assert client.get(f"/tickets/{tid}/diagnosis", headers=a).json()["questions"]
    assert not client.get(
        "/tickets/search/similar?query=calendar&status=RESOLVED", headers=a
    ).json()
    assert client.post(f"/tickets/{tid}/jobs", headers=a).status_code == 503


def test_closed_registration(client, monkeypatch):
    monkeypatch.setenv("ALLOW_SIGNUP", "false")
    assert not client.get("/config").json()["signup"]
    assert (
        client.post(
            "/auth/register",
            json=dict(name="Test Name", email="a@example.com", password="testonly82"),
        ).status_code
        == 403
    )


def test_work_queue_duplicate_and_replay(client, monkeypatch):
    from fastapi import HTTPException
    from sqlalchemy.ext.asyncio import async_sessionmaker

    from app.models.platform import Run
    from app.models.ticket import Ticket
    from app.services import runs
    from app.services.runs import reserve
    from app.tasks.ticket_tasks import generate_async

    a = login(client, "owner")
    b = login(client, "other")
    tid = client.post("/tickets", headers=a, json=problem).json()["id"]

    async def produce(*args, **kwargs):
        await kwargs["on_progress"]("checking", "Checking")
        return {"confidence": {"score": 0}, "validation": {"status": "PARTIAL"}}

    monkeypatch.setattr(runs, "generate_ticket_suggestions", produce)

    async def worker():
        engine = create_async_engine(settings.DATABASE_URL)
        try:
            async with async_sessionmaker(engine, expire_on_commit=False)() as db:
                t = await db.get(Ticket, tid)
                rid = await reserve(db, t, True)
                with pytest.raises(HTTPException) as err:
                    await reserve(db, t, True)
                assert err.value.status_code == 409
            await generate_async(rid)
            await generate_async(rid)
            async with async_sessionmaker(engine)() as db:
                assert (await db.get(Run, rid)).state == "complete"
        finally:
            await engine.dispose()

    client.portal.call(worker)
    assert len(client.get("/operations", headers=a).json()["runs"]) == 1
    assert not client.get("/operations", headers=b).json()["runs"]
    assert client.delete(f"/tickets/{tid}", headers=a).is_success
    assert not client.get("/operations", headers=a).json()["runs"]


guide = {
    "title": "Calendar sync",
    "text": "If a linked calendar fails to sync, inspect sync logs. Confirm permission to read appointments and compare the last successful import.",
}


def test_private_documents(client):
    owner, other = login(client, "sam"), login(client, "ari")
    doc = client.post("/knowledge", json=guide, headers=owner)
    assert doc.status_code == 201, doc.text
    path = "/knowledge/" + doc.json()["id"]
    assert client.get(path, headers=owner).json()["passages"] == [guide["text"]]
    assert client.post("/knowledge", json=guide, headers=owner).status_code == 409
    assert client.get("/knowledge", headers=other).json() == []
    assert client.get(path, headers=other).status_code == 404
    assert client.delete(path, headers=other).status_code == 404
    q = "/knowledge/search?q=calendar"
    assert client.get(q, headers=other).json() == []
    assert client.get(q, headers=owner).json()[0]["excerpt"] == guide["text"]
    assert (
        client.get("/knowledge/search?q=invoice%20billing", headers=owner).json() == []
    )
    assert client.delete(path, headers=owner).is_success
    assert client.get(q, headers=owner).json() == []


def test_end_to_end_knowledge(client):
    from pydantic_ai import capture_run_messages

    owner = login(client, "sara")
    doc = client.post("/knowledge", json=guide, headers=owner).json()
    ticket = client.post("/tickets", json=problem, headers=owner).json()
    path = f"/tickets/{ticket['id']}"
    report = {
        "incident_summary": "Calendar sync fails.",
        "likely_causes": [
            {
                "cause": "Disconnected calendar",
                "evidence": "Investigate sync logs.",
                "evidence_source": "CURRENT_TICKET",
                "status": "UNVERIFIED",
            }
        ],
        "initial_steps": [
            {
                "step": 1,
                "action": "Inspect sync logs",
                "expected_result": "Successful import",
                "if_result_positive": "Confirm timing",
                "if_result_negative": "Capture errors",
                "knowledge_refs": ["K1"],
            }
        ],
        "further_investigation": [],
        "historical_resolution_summary": "None",
        "escalation_criteria": "Persistent errors",
    }
    review = {
        "cause_validations": [
            {"cause_index": 0, "status": "UNVERIFIED", "reason": "No logs"}
        ],
        "step_validations": [
            {
                "step_number": 1,
                "status": "SUPPORTED",
                "reason": "Matches the guide",
                "grounded_refs": ["K1"],
            }
        ],
    }
    with (
        ai_service.suggestion_agent.override(
            model=TestModel(custom_output_args=report)
        ),
        ai_service.suggestion_validation_agent.override(
            model=TestModel(custom_output_args=review)
        ),
        capture_run_messages() as messages,
    ):
        result = complete(client.post(path + "/suggestions", headers=owner))
    assert guide["text"] in str(messages)
    assert result["knowledge"]["sources"][0]["article_id"] == doc["id"]
    assert result["confidence"]["score_breakdown"]["knowledge_support"] == 15
    assert result["suggestions"]["initial_steps"][0]["suggestion"][
        "knowledge_refs"
    ] == ["K1"]
    assert client.get(path + "/report", headers=owner).json() == result
    with (
        conversation_service.conversation_agent.override(
            model=TestModel(custom_output_text="Inspect logs [K1]. See [K8].")
        ),
        capture_run_messages() as messages,
    ):
        chat = complete(
            client.post(
                path + "/chat", headers=owner, json={"message": "What do I check?"}
            )
        )
    assert guide["text"] in str(messages)
    assert "Calendar sync · section 1" in chat["reply"] and "K8" not in chat["reply"]
    assert client.delete("/knowledge/" + doc["id"], headers=owner).is_success
    with (
        ai_service.suggestion_agent.override(
            model=TestModel(custom_output_args=report)
        ),
        ai_service.suggestion_validation_agent.override(
            model=TestModel(custom_output_args=review)
        ),
    ):
        second = complete(client.post(path + "/suggestions", headers=owner))
    assert second["assessment"]["rejected_citations"] == 1
    assert second["confidence"]["level"] == "LOW" and not second["knowledge"]["sources"]
    assert second["suggestions"]["initial_steps"][0]["status"] == "UNVERIFIED"
