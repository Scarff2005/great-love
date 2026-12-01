"""Tests for the memory extraction step.

extract_memory asks the model a single question: does this message contain
something worth remembering, and if so, which category. Everything after the
model's reply is parsing, and the parsing is what these tests pin down.

The model itself is scripted through the ollama_replies fixture, so the tests
describe the contract rather than one afternoon of model output.
"""

import pytest


def test_none_reply_is_treated_as_nothing_to_remember(main_module, ollama_replies):
    ollama_replies("NONE")

    assert main_module.extract_memory("Hello.") is None


def test_lowercase_none_is_also_nothing(main_module, ollama_replies):
    ollama_replies("none")

    assert main_module.extract_memory("What's the weather today?") is None


def test_none_with_surrounding_whitespace_is_still_none(main_module, ollama_replies):
    ollama_replies("   NONE\n")

    assert main_module.extract_memory("Hello there") is None


def test_labelled_reply_is_split_into_category_and_text(main_module, ollama_replies):
    ollama_replies("preference|User's favorite programming language is Java.")

    result = main_module.extract_memory("My favorite programming language is Java.")

    assert result == {
        "category": "preference",
        "memory": "User's favorite programming language is Java.",
    }


def test_category_is_lowercased(main_module, ollama_replies):
    ollama_replies("PREFERENCE|User likes dark mode.")

    result = main_module.extract_memory("I like dark mode")

    assert result["category"] == "preference"


def test_category_with_padding_is_trimmed(main_module, ollama_replies):
    ollama_replies("  education  |  User studies Applications Development.  ")

    result = main_module.extract_memory("I study Applications Development")

    assert result["category"] == "education"
    assert result["memory"] == "User studies Applications Development."


@pytest.mark.parametrize(
    "category",
    ["personal", "education", "preference", "project", "general"],
)
def test_every_allowed_category_passes_through(main_module, ollama_replies, category):
    ollama_replies(f"{category}|Some memory text.")

    result = main_module.extract_memory("something worth keeping")

    assert result["category"] == category


def test_unknown_category_falls_back_to_general(main_module, ollama_replies):
    """The model is instructed to use five categories and sometimes invents a
    sixth. Storing an invented category means nothing can ever query it, so
    it is folded into general instead."""
    ollama_replies("relationships|User has a sister named Thandi.")

    result = main_module.extract_memory("My sister is called Thandi")

    assert result["category"] == "general"
    assert result["memory"] == "User has a sister named Thandi."


def test_a_reply_without_a_separator_is_discarded(main_module, ollama_replies):
    """Free prose instead of CATEGORY|MEMORY means the parse failed. Returning
    None is the safe answer: nothing is written from a malformed reply."""
    ollama_replies("I think the user likes Java, but I am not certain.")

    assert main_module.extract_memory("I like Java") is None


def test_empty_memory_half_is_discarded(main_module, ollama_replies):
    ollama_replies("preference|")

    assert main_module.extract_memory("I like Java") is None


def test_whitespace_only_memory_half_is_discarded(main_module, ollama_replies):
    ollama_replies("preference|    ")

    assert main_module.extract_memory("I like Java") is None


def test_text_after_the_first_separator_is_kept(main_module, ollama_replies):
    """split("|", 1) means a memory that itself contains a pipe survives
    intact rather than being cut in half."""
    ollama_replies("general|User writes shell commands like a|b|c")

    result = main_module.extract_memory("I write pipes")

    assert result["category"] == "general"
    assert result["memory"] == "User writes shell commands like a|b|c"


def test_markdown_fencing_is_not_stripped(main_module, ollama_replies):
    """The prompt asks for no markdown and the model mostly obeys. When it
    does not, the fence ends up inside the category and the category falls
    back to general. Recorded rather than silently corrected."""
    ollama_replies("```\npreference|User likes dark mode.\n```")

    result = main_module.extract_memory("I like dark mode")

    assert result["category"] == "general"
    assert "User likes dark mode." in result["memory"]


def test_the_message_is_sent_to_the_model_unmodified(main_module, ollama_replies):
    ollama_replies("NONE")

    main_module.extract_memory("My name is Sibusiso.")

    recorded = _last_call()
    assert recorded["model"] == "llama3.2"
    assert recorded["messages"][-1]["role"] == "user"
    assert recorded["messages"][-1]["content"] == "My name is Sibusiso."


def test_the_model_is_asked_for_a_category_and_a_memory(main_module, ollama_replies):
    ollama_replies("NONE")

    main_module.extract_memory("anything")

    recorded = _last_call()
    system_prompt = recorded["messages"][0]["content"]

    assert recorded["messages"][0]["role"] == "system"
    assert "CATEGORY|MEMORY" in system_prompt
    for category in ("personal", "education", "preference", "project", "general"):
        assert category in system_prompt


def test_each_extraction_makes_exactly_one_model_call(main_module, ollama_replies):
    ollama_replies("NONE")

    main_module.extract_memory("Hello.")

    assert len(_calls()) == 1


def _calls():
    import sys

    return sys.modules["ollama"].calls


def _last_call():
    return _calls()[-1]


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
