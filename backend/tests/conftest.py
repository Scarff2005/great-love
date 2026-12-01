"""Shared fixtures for the Great Love backend test suite.

Two things happen before any test module is imported:

1. ``GREAT_LOVE_DATABASE_URL`` is pointed at a throwaway file, so the suite
   never reads or writes the ``great_love.db`` that sits next to the source.
2. A stand-in ``ollama`` module is installed in ``sys.modules``, so the tests
   run without a model server. Every LLM reply is queued explicitly by the
   test that needs it, which means a test can never accidentally depend on
   whatever a real model would have said that day.
"""

import os
import sys
import tempfile
import types
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


_TEST_DB_DIR = Path(tempfile.mkdtemp(prefix="great-love-tests-"))
os.environ["GREAT_LOVE_DATABASE_URL"] = f"sqlite:///{_TEST_DB_DIR / 'test.db'}"


class FakeOllama(types.ModuleType):
    """A scripted replacement for the ollama package.

    ``queue()`` pushes the next reply the model would return. Every call to
    ``chat()`` pops one reply and records the arguments, so a test can assert
    both what came out and what was asked.
    """

    def __init__(self):
        super().__init__("ollama")
        self._replies = []
        self.calls = []

    def queue(self, *replies):
        self._replies.extend(replies)

    def reset(self):
        self._replies.clear()
        self.calls.clear()

    def chat(self, model, messages):
        self.calls.append({"model": model, "messages": messages})

        if not self._replies:
            raise AssertionError(
                "ollama.chat was called but the test did not queue a reply. "
                "Queue one with the ollama_replies fixture."
            )

        return {"message": {"content": self._replies.pop(0)}}


fake_ollama = FakeOllama()
sys.modules["ollama"] = fake_ollama


import pytest  # noqa: E402


@pytest.fixture()
def ollama_replies():
    """Queue scripted replies for the next LLM calls."""
    fake_ollama.reset()
    yield fake_ollama.queue
    fake_ollama.reset()


@pytest.fixture()
def ollama_calls():
    """Inspect the messages that were sent to the model."""
    fake_ollama.reset()
    return fake_ollama.calls


@pytest.fixture()
def clean_db():
    """Drop and recreate every table before the test runs."""
    import database

    database.Base.metadata.drop_all(bind=database.engine)
    database.Base.metadata.create_all(bind=database.engine)
    yield
    database.Base.metadata.drop_all(bind=database.engine)


@pytest.fixture()
def client(clean_db):
    """A test client over the real application, on an empty database."""
    from fastapi.testclient import TestClient

    from main import app

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def seeded_memory(client):
    """Two memories stored through the API, returned as dicts."""

    def _seed(entries):
        stored = []
        for category, text in entries:
            response = client.post(
                "/memory",
                params={"memory": text, "category": category},
            )
            assert response.status_code == 200, response.text

        listed = client.get("/memories").json()
        stored.extend(listed)
        return stored

    return _seed
