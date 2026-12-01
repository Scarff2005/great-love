"""Tests for the forget path.

Two separate model calls make up a forget request: one decides whether the
message is a forget request at all, and a second picks which stored memory it
refers to. Testing them separately matters, because a failure in the first
sends the message down the remember path instead, and a failure in the second
deletes nothing while telling the user it did.
"""

import pytest


def test_yes_is_a_forget_request(main_module, ollama_replies):
    ollama_replies("YES")

    assert main_module.detect_forget_request("Forget that I live in Cape Town") is True


def test_no_is_not_a_forget_request(main_module, ollama_replies):
    ollama_replies("NO")

    assert main_module.detect_forget_request("My name is Sibusiso") is False


def test_lowercase_yes_is_accepted(main_module, ollama_replies):
    ollama_replies("yes")

    assert main_module.detect_forget_request("delete that please") is True


def test_padded_yes_is_accepted(main_module, ollama_replies):
    ollama_replies("  YES\n")

    assert main_module.detect_forget_request("remove that memory") is True


def test_anything_other_than_yes_is_treated_as_no(main_module, ollama_replies):
    """The safe failure mode. A model that rambles must not trigger a delete,
    because a wrong NO costs nothing and a wrong YES loses a memory."""
    ollama_replies("I'm not sure, it depends what you mean")

    assert main_module.detect_forget_request("hmm") is False


def test_forget_request_sends_the_message_to_the_model(main_module, ollama_replies):
    ollama_replies("NO")

    main_module.detect_forget_request("Forget my address")

    calls = _calls()
    assert len(calls) == 1
    assert calls[0]["messages"][-1]["content"] == "Forget my address"


def test_find_memory_to_forget_returns_none_without_any_memories(main_module):
    """No memories means no model call at all. This is the cheap short circuit
    before the expensive one."""
    assert main_module.find_memory_to_forget("forget everything") is None
    assert _calls() == []


def test_find_memory_to_forget_returns_the_chosen_id(main_module, ollama_replies):
    main_module.save_memory("personal", "User lives in Cape Town")
    main_module.save_memory("personal", "User's name is Sibusiso")
    cape_town_id = main_module.get_memories()[0]["id"]

    ollama_replies(str(cape_town_id))

    assert main_module.find_memory_to_forget("Forget where I live") == cape_town_id


def test_find_memory_to_forget_returns_none_for_none_reply(main_module, ollama_replies):
    main_module.save_memory("personal", "User lives in Cape Town")

    ollama_replies("NONE")

    assert main_module.find_memory_to_forget("Forget my dog's name") is None


def test_find_memory_to_forget_returns_none_for_unparseable_reply(main_module, ollama_replies):
    """A model that answers with a sentence rather than an id must not be
    allowed to raise out of the request handler."""
    main_module.save_memory("personal", "User lives in Cape Town")

    ollama_replies("I think you mean the first one")

    assert main_module.find_memory_to_forget("Forget where I live") is None


def test_find_memory_to_forget_returns_none_for_an_id_with_trailing_text(main_module, ollama_replies):
    """int("3 because that is the address") raises. Returning None is correct
    here, though it does mean a slightly chatty model cannot forget anything.
    This test documents that boundary."""
    main_module.save_memory("personal", "User lives in Cape Town")

    ollama_replies("3 because that is the address")

    assert main_module.find_memory_to_forget("forget it") is None


def test_find_memory_to_forget_sends_every_memory_to_the_model(main_module, ollama_replies):
    main_module.save_memory("personal", "User lives in Cape Town")
    main_module.save_memory("preference", "User likes Java")
    main_module.save_memory("project", "User is building Great Love")

    ollama_replies("NONE")
    main_module.find_memory_to_forget("forget something")

    prompt = _calls()[0]["messages"][1]["content"]
    assert "User lives in Cape Town" in prompt
    assert "User likes Java" in prompt
    assert "User is building Great Love" in prompt


def test_find_memory_to_forget_numbers_each_memory_by_id(main_module, ollama_replies):
    """The model is asked to answer with an id, so the prompt must show the
    ids alongside the text. Without them the model can only answer NONE."""
    main_module.save_memory("personal", "User lives in Cape Town")
    first_id = main_module.get_memories()[0]["id"]

    ollama_replies("NONE")
    main_module.find_memory_to_forget("forget it")

    prompt = _calls()[0]["messages"][1]["content"]
    assert f"{first_id}: User lives in Cape Town" in prompt


def test_find_memory_to_forget_works_without_a_database(main_module):
    """Called before anything was ever saved, the function must return None
    rather than raise."""
    assert main_module.find_memory_to_forget("forget it") is None


def _calls():
    import sys

    return sys.modules["ollama"].calls


@pytest.fixture()
def main_module(clean_db):
    import main

    return main


@pytest.fixture(autouse=True)
def _reset_fake():
    import sys

    fake = sys.modules["ollama"]
    fake.reset()
    yield
    fake.reset()
