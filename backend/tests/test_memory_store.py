"""Tests for the memory store: save, read, update, delete.

These are the only tests that touch a database, and the database is a
throwaway SQLite file. Nothing here needs a model server.
"""

import pytest


def test_save_memory_returns_nothing(main_module):
    """save_memory is a write-only call. It has no return value, and callers
    must not expect one."""
    result = main_module.save_memory("preference", "User likes dark mode")
    assert result is None


def test_save_then_read_round_trip(main_module):
    main_module.save_memory("personal", "User's name is Sibusiso")

    memories = main_module.get_memories()

    assert len(memories) == 1
    assert memories[0]["category"] == "personal"
    assert memories[0]["memory"] == "User's name is Sibusiso"
    assert isinstance(memories[0]["id"], int)


def test_saved_memory_gets_default_user(main_module, db_session):
    from models import Memory

    main_module.save_memory("general", "Something worth keeping")

    row = db_session.query(Memory).one()
    assert row.user_id == "default_user"


def test_get_memories_is_empty_on_a_fresh_database(main_module):
    assert main_module.get_memories() == []


def test_get_memories_preserves_insert_order(main_module):
    """IDs are assigned in insertion order, and get_memories does not sort,
    so the list comes back oldest first."""
    for index in range(5):
        main_module.save_memory("general", f"Memory {index}")

    memories = main_module.get_memories()

    ids = [memory["id"] for memory in memories]
    assert ids == sorted(ids)
    assert [memory["memory"] for memory in memories][0] == "Memory 0"


def test_update_memory_replaces_category_and_text(main_module):
    main_module.save_memory("general", "User lives in East London")
    memory_id = main_module.get_memories()[0]["id"]

    updated = main_module.update_memory(memory_id, "personal", "User lives in Johannesburg")

    assert updated is True

    memories = main_module.get_memories()
    assert len(memories) == 1
    assert memories[0]["category"] == "personal"
    assert memories[0]["memory"] == "User lives in Johannesburg"


def test_update_memory_reports_failure_for_unknown_id(main_module):
    assert main_module.update_memory(9999, "personal", "nothing") is False


def test_update_memory_leaves_the_row_count_unchanged(main_module):
    """An update must never create a second row. This is the whole point of
    the de-duplication path."""
    main_module.save_memory("preference", "User likes Java")
    memory_id = main_module.get_memories()[0]["id"]

    main_module.update_memory(memory_id, "preference", "User likes Python")

    assert len(main_module.get_memories()) == 1


def test_delete_memory_removes_one_row(main_module):
    main_module.save_memory("general", "First")
    main_module.save_memory("general", "Second")
    first_id = main_module.get_memories()[0]["id"]

    deleted = main_module.delete_memory(first_id)

    assert deleted is True

    remaining = main_module.get_memories()
    assert len(remaining) == 1
    assert remaining[0]["memory"] == "Second"


def test_delete_memory_reports_failure_for_unknown_id(main_module):
    assert main_module.delete_memory(12345) is False


def test_delete_memory_on_an_empty_database_is_safe(main_module):
    assert main_module.delete_memory(1) is False


def test_delete_twice_reports_failure_the_second_time(main_module):
    main_module.save_memory("general", "Only one")
    memory_id = main_module.get_memories()[0]["id"]

    assert main_module.delete_memory(memory_id) is True
    assert main_module.delete_memory(memory_id) is False


def test_long_memory_text_is_not_truncated(main_module):
    """The column is Text, not a fixed width string, so a long memory must
    survive the round trip intact."""
    long_text = "User said: " + ("a very long sentence. " * 200)

    main_module.save_memory("general", long_text)

    assert main_module.get_memories()[0]["memory"] == long_text


def test_unicode_memory_survives_the_round_trip(main_module):
    text = "User is learning isiZulu and writes 6767 ❤️"

    main_module.save_memory("personal", text)

    assert main_module.get_memories()[0]["memory"] == text


def test_empty_memory_text_is_stored_as_given(main_module):
    """The database does not reject an empty string, only NULL. This records
    the current behaviour rather than claiming it is desirable."""
    main_module.save_memory("general", "")

    memories = main_module.get_memories()
    assert len(memories) == 1
    assert memories[0]["memory"] == ""


def test_each_save_opens_and_closes_its_own_session(main_module):
    """save_memory must not leak a session. A hundred writes in a row is the
    cheapest way to prove it."""
    for index in range(100):
        main_module.save_memory("general", f"Memory {index}")

    assert len(main_module.get_memories()) == 100


@pytest.fixture()
def main_module(clean_db):
    import main

    return main


@pytest.fixture()
def db_session(clean_db):
    import database

    session = database.SessionLocal()
    yield session
    session.close()
