import os
from .mongodb import MongoDBClient
from .scrapers import TelegramScraper
from .utils import config

class MessageCollector:
    def __init__(self, session_name=None):
        self.mongo = MongoDBClient()
        self.scraper = TelegramScraper(session_name or os.getenv("SESSION_NAME"))

    async def run(self, interactive=False):
        channels = config.get("channels") or []
        limit = config.get("pipeline", {}).get("messages_per_channel", 50)
        count = 0
        try:
            await self.scraper.connect(interactive=interactive)
            for channel in channels:
                source = f"telegram:{channel}"
                last_id = self.mongo.get_checkpoint(source)
                messages = await self.scraper.parse(channel, limit=limit, min_id=last_id)
                if messages:
                    count += self.mongo.save_raw_messages(messages)
                    self.mongo.save_checkpoint(source, max(msg["id"] for msg in messages))
        finally:
            await self.scraper.disconnect()
        return count

    def close(self):
        self.mongo.close()