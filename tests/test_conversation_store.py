import pytest

from backend.core.conversations.models import Conversation
from backend.core.conversations.store import (
    ConversationNotFoundError,
    ConversationNotValid,
    ConversationStore,
)
from backend.core.llm.base import Message


def test_create_then_get(tmp_path):
    store = ConversationStore(tmp_path)
    conv = store.create(Conversation(title="Hello"))
    assert store.get(conv.id).title == "Hello"


def test_save(tmp_path):
    store = ConversationStore(tmp_path)
    conv = store.create(Conversation(title="Hello"))
    conv.messages = [Message(role="user", content="Hi")]
    original_updated_at = conv.updated_at

    conv.title = "Updated"
    conv.messages = [Message(role="user", content="Hi again")]
    store.save(conv)

    saved = store.get(conv.id)
    assert saved.messages == conv.messages
    assert saved.updated_at > original_updated_at


def test_delete_then_get(tmp_path):
    store = ConversationStore(tmp_path)
    conv = store.create(Conversation(title="Hello"))
    store.delete(conv.id)
    with pytest.raises(ConversationNotFoundError):
        store.get(conv.id)


def test_invalid_conversation_id(tmp_path):
    store = ConversationStore(tmp_path)

    with pytest.raises(ConversationNotFoundError):
        store.get("invalid-id")


def test_conversation_not_valid(tmp_path):
    store = ConversationStore(tmp_path)
    # Create a valid conversation and save it
    conv = store.create(Conversation(title="Hello"))
    # Manually corrupt the conversation file to make it invalid
    path = tmp_path / f"{conv.id}.json"
    path.write_text("invalid json", encoding="utf-8")

    with pytest.raises(ConversationNotValid):
        store.get(conv.id)


def test_size_bytes(tmp_path):
    store = ConversationStore(tmp_path)
    conv = store.create(Conversation(title="Hello"))
    size = store.size(conv.id)
    assert size > 0


def test_size_bytes_after_update(tmp_path):
    store = ConversationStore(tmp_path)
    conv = store.create(Conversation(title="Hello"))
    original_size = store.size(conv.id)

    # Update the conversation
    conv.messages = [Message(role="user", content="Hi")]
    store.save(conv)
    updated_size = store.size(conv.id)

    assert updated_size > original_size
