import pytest

from app.database.model.sqlite_usage_store import SqliteUsageStore
from app.database.sqlite.initialize import initialize_database
from app.services.data_model.token_usage import TokenUsage

CHAT_A = "11111111-1111-4111-8111-111111111111"
CHAT_B = "22222222-2222-4222-8222-222222222222"


@pytest.fixture
def path(tmp_path):
    path = tmp_path / "mango.db"
    initialize_database(path)
    return path


def test_accumulates_usage_per_chat_and_in_total(path):
    clock = iter(
        [
            "2026-12-15T10:00:00+00:00",
            "2026-12-15T11:00:00+00:00",
            "2026-12-15T12:00:00+00:00",
        ]
    )
    store = SqliteUsageStore(path, now=lambda: next(clock))

    store.record(CHAT_A, TokenUsage(100, 20, 1))
    store.record(CHAT_A, TokenUsage(50, 10, 2))
    store.record(CHAT_B, TokenUsage(7, 3, 1))

    chat_a = store.get_chat_usage(CHAT_A)
    assert chat_a.usage == TokenUsage(150, 30, 3)
    assert chat_a.updated_at == "2026-12-15T11:00:00+00:00"
    summary = store.get_summary()
    assert summary.total == TokenUsage(157, 33, 4)
    assert summary.chat_count == 2
    assert [item.chat_id for item in store.get_chat_usages()] == [CHAT_B, CHAT_A]


def test_usage_survives_a_new_store_instance(path):
    SqliteUsageStore(path).record(CHAT_A, TokenUsage(5, 5, 1))

    assert SqliteUsageStore(path).get_chat_usage(CHAT_A).usage == TokenUsage(5, 5, 1)


def test_empty_database_has_zero_total_and_unknown_chat_is_none(path):
    store = SqliteUsageStore(path)

    assert store.get_chat_usage(CHAT_A) is None
    assert store.get_chat_usages() == []
    assert store.get_summary().total == TokenUsage()
    assert store.get_summary().chat_count == 0


def test_chats_updated_in_the_same_second_are_listed_most_recent_first(path):
    clock = iter(
        [
            "2026-12-15T10:00:00.100000+00:00",
            "2026-12-15T10:00:00.900000+00:00",
        ]
    )
    store = SqliteUsageStore(path, now=lambda: next(clock))

    store.record(CHAT_A, TokenUsage(1, 1, 1))
    store.record(CHAT_B, TokenUsage(1, 1, 1))

    assert [item.chat_id for item in store.get_chat_usages()] == [CHAT_B, CHAT_A]


def test_default_updated_at_includes_microseconds(path):
    store = SqliteUsageStore(path)

    store.record(CHAT_A, TokenUsage(1, 1, 1))

    updated_at = store.get_chat_usage(CHAT_A).updated_at
    seconds_part = updated_at.split("T")[1].split("+")[0]
    assert len(seconds_part.split(".")[1]) == 6
