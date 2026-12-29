from datetime import datetime, timedelta, timezone
from unittest.mock import Mock
import pytest
from src.event_clusterer import EventClusterer

@pytest.fixture
def clusterer():
    obj = EventClusterer(Mock(), Mock())
    obj.search = Mock()
    obj.search.version = "test-model@v1"
    return obj

@pytest.fixture
def messages():
    date = datetime(2026, 12, 29, tzinfo=timezone.utc)
    return [
        {
            "id": 101,
            "channel_id": 1001,
            "channel_username": "channel_one",
            "cleaned_text": "Повышение ключевой ставки",
            "date": date,
            "is_processed": True
        },
        {
            "id": 102,
            "channel_id": 1002,
            "channel_username": "channel_two",
            "cleaned_text": "Центральный банк повысил ключевую ставку",
            "date": date + timedelta(minutes=5),
            "is_processed": True
        }
    ]

@pytest.mark.parametrize("score, expected", [
    (0.95, 1),
    (0.85, 1),
    (0.80, 2)
])
def test_cluster_similarity(clusterer, messages, score, expected):
    clusterer.mongo.get_event_messages.return_value = messages
    clusterer.search.search.side_effect = [
        [{"channel_id": 1002, "message_id": 102, "score": score}],
        [{"channel_id": 1001, "message_id": 101, "score": score}]
    ]
    start = messages[0]["date"]
    end = start + timedelta(days=1)
    events = clusterer.build(start, end)
    assert len(events) == expected
    clusterer.mongo.save_events.assert_called_once_with(start, end, events)


def test_empty_messages(clusterer):
    clusterer.mongo.get_event_messages.return_value = []
    start = datetime(2026, 12, 29, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    events = clusterer.build(start, end)
    assert events == []
    clusterer.search.search.assert_not_called()