import asyncio
from unittest.mock import Mock, AsyncMock
import pytest
import src.collector as collector_module

@pytest.fixture
def collector(monkeypatch):
    mongo = Mock()
    scraper = Mock()
    scraper.connect = AsyncMock()
    scraper.disconnect = AsyncMock()
    scraper.parse = AsyncMock()
    
    monkeypatch.setattr(collector_module, "MongoDBClient", lambda: mongo)
    monkeypatch.setattr(collector_module, "TelegramScraper", lambda *args: scraper)
    monkeypatch.setattr(collector_module, "config", {
        "channels": ["rian_ru"],
        "pipeline": {"messages_per_channel": 50}
    })

    return collector_module.MessageCollector()

def test_collect_new_messages(collector):
    messages = [{"id": 101}, {"id": 102}]
    collector.mongo.get_checkpoint.return_value = 100
    collector.mongo.save_raw_messages.return_value = 2
    collector.scraper.parse.return_value = messages

    count = asyncio.run(collector.run())
    assert count == 2

    collector.scraper.parse.assert_awaited_once_with("rian_ru", limit=50, min_id=100)
    collector.mongo.save_raw_messages.assert_called_once_with(messages)
    collector.mongo.save_checkpoint.assert_called_once_with("telegram:rian_ru", 102)


def test_no_new_messages(collector):
    collector.mongo.get_checkpoint.return_value = 100
    collector.scraper.parse.return_value = []

    count = asyncio.run(collector.run())
    assert count == 0

    collector.mongo.save_raw_messages.assert_not_called()
    collector.mongo.save_checkpoint.assert_not_called()


def test_checkpoint_on_failure(collector):
    collector.mongo.get_checkpoint.return_value = 100
    collector.scraper.parse.return_value = [{"id": 101}]
    collector.mongo.save_raw_messages.side_effect = RuntimeError("Database error")

    with pytest.raises(RuntimeError):
        asyncio.run(collector.run())

    collector.mongo.save_checkpoint.assert_not_called()
    collector.scraper.disconnect.assert_awaited_once()