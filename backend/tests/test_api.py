"""Tests for the HTTP surface.

These run against the real FastAPI application with a throwaway database and
a scripted model, so they cover routing, request parsing and response shape
without needing anything running on port 11434.
"""

import pytest


def test_home_reports_the_backend_is_alive(client):
    response = client.get("/")

    assert response.status_code == 200
    assert "message" in response.json()


def test_memories_is_an_empty_list_before_anything_is_saved(client):
    response = client.get("/memories")

    assert response.status_code == 200
    assert response.json() == []


def test_create_memory_requires_the_memory_parameter(client):
    response = client.post("/memory")

    assert response.status_code == 422


def test_create_memory_stores_the_text(client):
    response = client.post("/memory", params={"memory": "User likes Java"})

    assert response.status_code == 200
    assert response.json()["message"] == "Memory saved successfully."

    stored = client.get("/memories").json()
    assert len(stored) == 1
    assert stored[0]["memory"] == "User likes Java"


def test_create_memory_defaults_to_the_general_category(client):
    client.post("/memory", params={"memory": "Something"})

    assert client.get("/memories").json()[0]["category"] == "general"


def test_create_memory_accepts_an_explicit_category(client):
    client.post("/memory", params={"memory": "User likes Java", "category": "preference"})

    assert client.get("/memories").json()[0]["category"] == "preference"


def test_create_memory_does_not_validate_the_category(client):
    """The endpoint accepts any category string. Recorded, not celebrated:
    the extraction path folds unknown categories into general, but a direct
    call to /memory does no such thing."""
    client.post("/memory", params={"memory": "Something", "category": "not-a-real-category"})

    assert client.get("/memories").json()[0]["category"] == "not-a-real-category"


def test_delete_memory_removes_it(client):
    client.post("/memory", params={"memory": "User likes Java"})
    memory_id = client.get("/memories").json()[0]["id"]

    response = client.delete(f"/memory/{memory_id}")

    assert response.status_code == 200
    assert response.json()["success"] is True
    assert client.get("/memories").json() == []


def test_delete_memory_reports_a_missing_id(client):
    response = client.delete("/memory/424242")

    assert response.status_code == 200
    assert response.json()["success"] is False
    assert "not found" in response.json()["message"].lower()


def test_delete_memory_rejects_a_non_numeric_id(client):
    response = client.delete("/memory/not-an-id")

    assert response.status_code == 422


def test_chat_rejects_an_empty_message_list(client):
    """messages[-1] on an empty list raises IndexError, which surfaces as a
    500. A 400 is the correct answer to a request with no messages in it."""
    response = client.post("/chat", json={"messages": []})

    assert response.status_code == 400


def test_chat_returns_the_model_reply(client, ollama_replies):
    ollama_replies("NO", "NONE", "Hello, I am Great Love.")

    response = client.post(
        "/chat",
        json={"messages": [{"role": "user", "content": "Hello."}]},
    )

    assert response.status_code == 200
    assert response.json() == {"reply": "Hello, I am Great Love."}


def test_chat_rejects_a_message_without_content(client):
    response = client.post("/chat", json={"messages": [{"role": "user"}]})

    assert response.status_code == 422


def test_chat_requires_the_messages_key(client):
    response = client.post("/chat", json={})

    assert response.status_code == 422


def test_openapi_schema_is_served(client):
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    for path in ("/", "/memory", "/memories", "/memory/{memory_id}", "/chat"):
        assert path in paths


@pytest.fixture(autouse=True)
def _reset_fake():
    import sys

    fake = sys.modules["ollama"]
    fake.reset()
    yield
    fake.reset()
