import os
from datetime import datetime
from hashlib import sha256
from pymongo import MongoClient, ReplaceOne
from dotenv import load_dotenv

load_dotenv()

class MongoDBClient:
    def __init__(self):
        self.uri = os.getenv("MONGO_ADDRESS")
        self.db_name = os.getenv("MONGO_DATABASE_NAME")
        self.client = MongoClient(self.uri)
        db = self.client[self.db_name]
        self.raw = db["raw_messages"]
        self.processed = db["processed_messages"]
        self.clusters = db["news_clusters"]
        self.selections = db["digest_selections"]
        self.drafts = db["digest_drafts"]
        self.checkpoints = db["checkpoints"]
        self.create_indexes()

    def create_indexes(self):
        for collection in (self.raw, self.processed):
            collection.create_index([("id", 1), ("channel_id", 1)], unique=True, name="message_channel_unique")

    def save_raw_messages(self, messages):
        now = datetime.utcnow()
        count = 0
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            text = msg["message"]
            digest = sha256(text.encode("utf-8")).hexdigest()
            result = self.raw.update_one(
                key,
                [{
                    "$set": {
                        "message": {"$literal": text},
                        "views": msg.get("views"),
                        "date": msg.get("date"),
                        "channel_username": {"$literal": msg.get("channel_username")},
                        "created_at": {"$ifNull": ["$created_at", now]},
                        "updated_at": now,
                        "is_processed": {
                            "$cond": [
                                {"$eq": ["$message", {"$literal": text}]},
                                {"$ifNull": ["$is_processed", False]},
                                False
                            ]
                        }
                    }
                }],
                upsert=True
            )
            count += int(result.upserted_id is not None)
            self.processed.update_one({**key, "source_hash": {"$ne": digest}}, {"$set": {"is_processed": False, "embedding_pending": True}})
        return count

    def save_processed_messages(self, messages):
        now = datetime.utcnow()
        for msg in messages:
            key = {"id": msg["id"], "channel_id": msg["channel_id"]}
            if self.raw.find_one({**key, "message": msg["message"]}, {"_id": 1}):
                fields = {name: msg.get(name) for name in ("date", "views", "channel_username", "cleaned_text")}
                digest = sha256(msg["message"].encode("utf-8")).hexdigest()
                fields.update(source_hash=digest, is_processed=True, processed_at=now)
                self.processed.update_one(key, {"$set": fields, "$unset": {"message": ""}}, upsert=True)
                self.raw.update_one({**key, "message": msg["message"]}, {"$set": {"is_processed": True}})
                fields.update(source_hash=digest, is_processed=True, processed_at=now, embedding_pending=True)

    def get_messages(self):
        return list(self.processed.find({}))

    def get_messages_by_keys(self, keys, *, raw=False):
        if not keys:
            return {}
        query = {"$or": [{"channel_id": channel_id, "id": message_id} for channel_id, message_id in keys]}
        collection = self.raw if raw else self.processed
        return {(msg["channel_id"], msg["id"]): msg for msg in collection.find(query)}

    def iter_index_messages(self, version, force=False):
        ids = {"$type": ["int", "long"]}
        query = {"id": ids, "channel_id": ids}
        if not force:
            query["$or"] = [
                {"embedding_pending": {"$ne": False}},
                {"index_version": {"$ne": version}}
            ]
        return self.processed.find(query)

    def mark_indexed(self, msg, version):
        query = {"_id": msg["_id"]}
        for field in ("source_hash", "is_processed", "cleaned_text", "date", "channel_username"):
            query[field] = msg.get(field)
        self.processed.update_one(
            query,
            {"$set": {
                "embedding_pending": False,
                "index_version": version,
                "indexed_at": datetime.utcnow()
            }}
        )

    def iter_raw_messages(self):
        return self.raw.find({"is_processed": {"$ne": True}})

    def get_event_messages(self, start, end):
        query = {"date": {"$gte": start, "$lt": end}, "is_processed": {"$ne": False}}
        return self.processed.find(query).sort([("date", 1), ("channel_id", 1), ("id", 1)])

    def get_checkpoint(self, source):
        checkpoint = self.checkpoints.find_one({"_id": source})
        return checkpoint["last_id"] if checkpoint else None


    def save_events(self, start, end, events):
        scope = {"window_start": start, "window_end": end}
        old_ids = {row["_id"] for row in self.clusters.find(scope, {"_id": 1})}
        ids = {event["_id"] for event in events}
        if events:
            self.clusters.bulk_write([ReplaceOne({"_id": event["_id"]}, event, upsert=True) for event in events])
        if stale := old_ids - ids:
            self.clusters.delete_many({**scope, "_id": {"$in": list(stale)}})

    def save_selection(self, start, end, events):
        self.selections.replace_one({"_id": start}, {"_id": start, "window_start": start, "window_end": end, "events": events}, upsert=True)

    def save_draft(self, start, end, events):
        self.drafts.replace_one({"_id": start}, {"_id": start, "window_start": start, "window_end": end, "events": events}, upsert=True)

    def save_checkpoint(self, source, last_id):
        self.checkpoints.update_one(
            {"_id": source},
            {
                "$max": {"last_id": last_id},
                "$set": {"updated_at": datetime.utcnow()}
            },
            upsert=True
        )

    def close(self):
        self.client.close()
