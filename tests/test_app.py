import pytest

from app import create_app


@pytest.fixture
def client():
    # A fresh app for every test, so tests don't share tasks.
    return create_app().test_client()


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok"}


def test_list_is_empty_at_start(client):
    assert client.get("/tasks").get_json() == []


def test_add_and_get_task(client):
    response = client.post("/tasks", json={"title": "  Study Trivy  "})
    assert response.status_code == 201
    task = response.get_json()
    assert task == {"id": 1, "title": "Study Trivy", "done": False}
    assert client.get("/tasks/1").get_json() == task
    assert client.get("/tasks").get_json() == [task]


@pytest.mark.parametrize("body", [{}, {"title": ""}, {"title": "   "}, {"title": 42}, ["not", "a", "dict"]])
def test_add_task_rejects_bad_input(client, body):
    response = client.post("/tasks", json=body)
    assert response.status_code == 400
    assert response.get_json() == {"error": "title is required"}


def test_add_task_rejects_non_json(client):
    response = client.post("/tasks", data="hello", content_type="text/plain")
    assert response.status_code == 400


def test_mark_done(client):
    client.post("/tasks", json={"title": "Push image"})
    response = client.patch("/tasks/1/done")
    assert response.status_code == 200
    assert response.get_json()["done"] is True


def test_delete_task(client):
    client.post("/tasks", json={"title": "Delete me"})
    assert client.delete("/tasks/1").status_code == 204
    assert client.get("/tasks/1").status_code == 404


@pytest.mark.parametrize("method,url", [("get", "/tasks/99"), ("patch", "/tasks/99/done"), ("delete", "/tasks/99")])
def test_unknown_task_returns_404(client, method, url):
    response = getattr(client, method)(url)
    assert response.status_code == 404
    assert response.get_json() == {"error": "task not found"}


def test_security_headers_on_every_answer(client):
    for response in (client.get("/health"), client.get("/tasks/99")):
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert "default-src 'none'" in response.headers["Content-Security-Policy"]
        assert response.headers["Cross-Origin-Resource-Policy"] == "same-origin"


def test_metrics_endpoint(client):
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert b"flask_http_request_total" in response.data


def test_unknown_url_answers_in_json(client):
    response = client.get("/does-not-exist")
    assert response.status_code == 404
    assert response.get_json() == {"error": "not found"}


def test_wrong_method_answers_in_json(client):
    response = client.put("/tasks")
    assert response.status_code == 405
    assert response.is_json
