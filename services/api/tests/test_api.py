from fastapi.testclient import TestClient

from insightpilot.main import create_app


def test_health_openapi_and_validation(settings):
    app = create_app(settings)
    with TestClient(app) as client:
        assert client.get("/healthz").json() == {"status": "ok"}
        schema = client.get("/openapi.json").json()
        assert "/api/v1/tasks" in schema["paths"]
        response = client.post(
            "/api/v1/tasks",
            json={"objective": "short", "max_pages": 6, "search_engines": ["google"]},
        )
        assert response.status_code == 422


def test_demo_session_is_explicitly_mock(settings):
    app = create_app(settings)
    with TestClient(app) as client:
        response = client.post("/api/v1/demo/sessions", json={"topic": "Enterprise AI"})
        assert response.status_code == 201
        assert response.json()["mode"] == "mock"


def test_task_lifecycle_endpoints_and_sse_replay(settings):
    app = create_app(settings.model_copy(update={"inline_worker": False}))
    with TestClient(app) as client:
        assert client.get("/readyz").status_code == 200
        created = client.post(
            "/api/v1/tasks",
            json={
                "objective": "Compare enterprise knowledge products",
                "search_engines": ["google", "google", "bing"],
                "max_pages": 5,
                "executor": "playwright",
            },
        )
        assert created.status_code == 201
        task = created.json()
        assert task["search_engines"] == ["google", "bing"]
        task_id = task["id"]
        assert client.get(f"/api/v1/tasks/{task_id}").status_code == 200
        assert client.get(f"/api/v1/tasks/{task_id}/report").status_code == 409
        assert (
            client.post(
                f"/api/v1/tasks/{task_id}/questions",
                json={"question": "What differs?"},
            ).status_code
            == 409
        )
        cancelled = client.post(f"/api/v1/tasks/{task_id}/cancel")
        assert cancelled.json()["status"] == "cancelled"
        with client.stream("GET", f"/api/v1/tasks/{task_id}/events") as replay:
            replay_text = "".join(replay.iter_text())
        assert "event: task.created" in replay_text
        assert "event: task.status_changed" in replay_text
        assert client.get("/api/v1/tasks/missing").status_code == 404
        assert client.get("/metrics").status_code == 200
