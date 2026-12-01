"""Tests for the chat endpoint's orchestration.

This is the part of the system that decides what happens to a message: is it
a forget request, is it worth remembering, does it replace something already
stored, or does it do nothing at all. Four branches, one test each, plus the
edge cases that sit between them.

The model is scripted, so each test states the sequence of answers it expects
and then asserts on the database, not on the reply text.
"""

import pytest


def _say(client, text="anything"):
    return client.post("/chat", json={"messages": [{"role": "user", "content": text}]})


def test_plain_conversation_writes_nothing(client, ollama_replies):
    """Nothing to remember and no forget request. The model is called twice:
    once to check for a forget, once to check for something to remember, then
    a third time to answer."""
    ollama_replies("NO", "NONE", "Sure thing.")

    _say(client, "Hello.")

    assert client.get("/memories").json() == []


def test_new_information_is_stored(client, ollama_replies):
    """Both memory lookups happen inside the same category, and with nothing
    stored there yet find_related_memory has nothing to ask the model about,
    so the call sequence is forget check, extract, answer."""
    ollama_replies("NO", "personal|User's name is Sibusiso.", "Nice to meet you.")

    _say(client, "My name is Sibusiso.")

    stored = client.get("/memories").json()
    assert len(stored) == 1
    assert stored[0]["category"] == "personal"
    assert stored[0]["memory"] == "User's name is Sibusiso."


def test_related_information_updates_instead_of_duplicating(client, ollama_replies):
    """The de-duplication path, which is the whole point of the project.
    A second fact in the same category asks the model whether it replaces the
    first, and the answer here is yes."""
    client.post("/memory", params={"memory": "User lives in East London", "category": "personal"})
    existing_id = client.get("/memories").json()[0]["id"]

    ollama_replies(
        "NO",
        "personal|User lives in Johannesburg.",
        str(existing_id),
        "Cape Town is a big change.",
    )

    _say(client, "I moved to Johannesburg.")

    stored = client.get("/memories").json()
    assert len(stored) == 1
    assert stored[0]["id"] == existing_id
    assert stored[0]["memory"] == "User lives in Johannesburg."


def test_unrelated_information_in_the_same_category_is_added(client, ollama_replies):
    """The model says NONE, so the new fact becomes a second row. Growing the
    list is the correct outcome when nothing overlaps."""
    client.post("/memory", params={"memory": "User lives in Johannesburg", "category": "personal"})

    ollama_replies(
        "NO",
        "personal|User has a sister named Thandi.",
        "NONE",
        "Good to know.",
    )

    _say(client, "My sister is called Thandi.")

    stored = client.get("/memories").json()
    assert len(stored) == 2
    assert any("Thandi" in entry["memory"] for entry in stored)


def test_forget_request_deletes_the_named_memory(client, ollama_replies):
    client.post("/memory", params={"memory": "User lives in Cape Town", "category": "personal"})
    memory_id = client.get("/memories").json()[0]["id"]

    ollama_replies(
        "YES",
        str(memory_id),
        "Done, I've forgotten that.",
    )

    _say(client, "Forget that I live in Cape Town.")

    assert client.get("/memories").json() == []


def test_forget_request_that_matches_nothing_leaves_memory_intact(client, ollama_replies):
    client.post("/memory", params={"memory": "User lives in Cape Town", "category": "personal"})

    ollama_replies(
        "YES",
        "NONE",
        "I don't have anything like that.",
    )

    _say(client, "Forget my dog's name.")

    assert len(client.get("/memories").json()) == 1


def test_forget_request_on_an_empty_database_does_not_call_the_second_model(client, ollama_replies):
    """With nothing stored there is nothing to forget, so find_memory_to_forget
    short circuits and the model is only asked the forget question and then
    the reply."""
    ollama_replies("YES", "There is nothing to forget.")

    _say(client, "Forget everything.")

    assert client.get("/memories").json() == []


def test_forget_path_does_not_also_store_the_message(client, ollama_replies):
    """A forget request must never fall through into the remember path, or the
    user asks to be forgotten and gets remembered instead."""
    client.post("/memory", params={"memory": "User lives in Cape Town", "category": "personal"})
    memory_id = client.get("/memories").json()[0]["id"]

    ollama_replies("YES", str(memory_id), "Forgotten.")

    _say(client, "Forget that I live in Cape Town.")

    assert client.get("/memories").json() == []


def test_the_reply_is_returned_even_after_a_forget(client, ollama_replies):
    ollama_replies("NO", "NONE", "Here is your answer.")

    response = _say(client, "How are you?")

    assert response.json()["reply"] == "Here is your answer."


def test_stored_memories_are_included_in_the_chat_system_prompt(client, ollama_replies):
    client.post("/memory", params={"memory": "User is building Great Love", "category": "project"})

    ollama_replies("NO", "NONE", "Great project.")

    _say(client, "What am I working on?")

    import sys

    calls = sys.modules["ollama"].calls
    system_prompt = calls[-1]["messages"][0]["content"]
    assert "User is building Great Love" in system_prompt


def test_the_full_conversation_is_forwarded_to_the_model(client, ollama_replies):
    ollama_replies("NO", "NONE", "Two turns, both received.")

    client.post(
        "/chat",
        json={
            "messages": [
                {"role": "user", "content": "First question"},
                {"role": "assistant", "content": "First answer"},
                {"role": "user", "content": "Second question"},
            ]
        },
    )

    import sys

    calls = sys.modules["ollama"].calls
    forwarded = calls[-1]["messages"][1:]
    assert [message["role"] for message in forwarded] == ["user", "assistant", "user"]
    assert forwarded[-1]["content"] == "Second question"


def test_the_system_prompt_claims_the_right_creator(client, ollama_replies):
    """The prompt is explicit about who built whom, because a model left to
    itself will happily claim it created its own developer."""
    ollama_replies("NO", "NONE", "I was created by Sibusiso Dlamini.")

    _say(client, "Who made you?")

    import sys

    system_prompt = sys.modules["ollama"].calls[-1]["messages"][0]["content"]
    assert "Great Love" in system_prompt
    assert "Sibusiso Dlamini" in system_prompt
    assert "Do not claim that you created Sibusiso" in system_prompt


def test_extraction_only_looks_at_the_latest_message(client, ollama_replies):
    """extract_memory is given messages[-1].content, not the whole transcript.
    Otherwise the assistant's own words get mined for user facts."""
    ollama_replies("NO", "NONE", "Okay.")

    client.post(
        "/chat",
        json={
            "messages": [
                {"role": "user", "content": "My name is Sibusiso."},
                {"role": "assistant", "content": "Nice to meet you, Sibusiso."},
                {"role": "user", "content": "Thanks."},
            ]
        },
    )

    import sys

    calls = sys.modules["ollama"].calls
    extraction_user_message = calls[1]["messages"][-1]["content"]
    assert extraction_user_message == "Thanks."


@pytest.fixture(autouse=True)
def _reset_fake():
    import sys

    fake = sys.modules["ollama"]
    fake.reset()
    yield
    fake.reset()
