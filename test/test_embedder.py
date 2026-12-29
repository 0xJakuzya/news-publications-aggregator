from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import Mock, MagicMock
import pytest
from src.embedder import Embedder, embedding_payload, point_id

@pytest.fixture
def embedder():
    obj = Embedder.__new__(Embedder)
    obj.mongo = Mock()
    obj.qdrant = Mock()
    obj.model = Mock()
    obj.version = "test-model@v1"
    obj.index_version = "news_messages:test-model@v1"
    obj.mongo.get_messages_by_keys.return_value = {}
    obj.qdrant.get_points.return_value = {}
    return obj

@pytest.fixture
def message():
    return {
        "_id": "test_message",
        "id": 101,
        "channel_id": 1001,
        "channel_username": "test_channel",
        "cleaned_text": "Новости экономики",
        "date": datetime(2026, 12, 29, tzinfo=timezone.utc),
        "is_processed": True,
        "embedding_pending": True
    }

def test_new_embedding(embedder, message):
    key = (message["channel_id"], message["id"])
    embedder.model.encode.return_value = [[0.1, 0.2]]
    embedder.mongo.get_messages_by_keys.return_value = {key: message}
    count = embedder.embedded_batch([message])
    assert count == 1
    embedder.model.encode.assert_called_once()
    embedder.qdrant.upsert.assert_called_once()
    embedder.mongo.mark_indexed.assert_called_once_with(message, embedder.index_version)

def test_skip_existing_embedding(embedder, message):
    pid = point_id(message["channel_id"], message["id"])
    payload = embedding_payload(message, embedder.version)
    embedder.qdrant.get_points.return_value = {
        pid: SimpleNamespace(payload=payload)
    }
    count = embedder.embedded_batch([message])
    assert count == 0
    embedder.model.encode.assert_not_called()
    embedder.mongo.mark_indexed.assert_called_once_with(message, embedder.index_version)

def test_no_pending_messages(embedder):
    cursor = MagicMock()
    cursor.__enter__.return_value = iter([])
    embedder.mongo.iter_index_messages.return_value = cursor
    count = embedder.process_messages()
    assert count == 0
    embedder.model.encode.assert_not_called()
    embedder.qdrant.get_points.assert_not_called()

def test_indexing_failure(embedder, message):
    key = (message["channel_id"], message["id"])
    embedder.model.encode.return_value = [[0.1, 0.2]]
    embedder.mongo.get_messages_by_keys.return_value = {key: message}
    embedder.qdrant.upsert.side_effect = RuntimeError("Qdrant error")
    with pytest.raises(RuntimeError):
        embedder.embedded_batch([message])

    embedder.mongo.mark_indexed.assert_not_called()

def test_updated_embedding(embedder, message):
    pid = point_id(message["channel_id"], message["id"])
    key = (message["channel_id"], message["id"])
    payload = embedding_payload(message, embedder.version)
    payload["text_hash"] = "old_hash"
    embedder.qdrant.get_points.return_value = {
        pid: SimpleNamespace(payload=payload)
    }
    embedder.model.encode.return_value = [[0.1, 0.2]]
    embedder.mongo.get_messages_by_keys.return_value = {key: message}
    count = embedder.embedded_batch([message])
    assert count == 1
    embedder.model.encode.assert_called_once()
    embedder.mongo.mark_indexed.assert_called_once_with(message, embedder.index_version)

def test_remove_invalid_embedding(embedder, message):
    pid = point_id(message["channel_id"], message["id"])
    key = (message["channel_id"], message["id"])
    payload = embedding_payload(message, embedder.version)
    message["cleaned_text"] = ""
    embedder.qdrant.get_points.return_value = {
        pid: SimpleNamespace(payload=payload)
    }
    embedder.mongo.get_messages_by_keys.return_value = {key: message}
    count = embedder.embedded_batch([message])
    assert count == 0
    embedder.model.encode.assert_not_called()
    embedder.qdrant.delete_points.assert_called_once_with([pid])