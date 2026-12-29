from datetime import datetime, timezone
from hashlib import sha256
from uuid import NAMESPACE_URL, uuid5
from qdrant_client import models
from .utils import config
from huggingface_hub import snapshot_download
from huggingface_hub.errors import LocalEntryNotFoundError
from sentence_transformers import SentenceTransformer

def point_id(channel_id, message_id):
    return str(uuid5(NAMESPACE_URL, f"telegram:{channel_id}:{message_id}"))

def model_version():
    cfg = config.get("pipeline")
    return f"{cfg['embedding_model']}@{cfg['embedding_revision']}"

def embedding_payload(msg, version):
    text = msg.get("cleaned_text")
    date = msg.get("date")
    if not msg.get("is_processed", True) or not isinstance(text, str) or not text.strip() or not isinstance(date, datetime):
        return None
    date = date.replace(tzinfo=timezone.utc) if date.tzinfo is None else date.astimezone(timezone.utc)
    return {
        "channel_id": msg["channel_id"],
        "message_id": msg["id"],
        "channel_username": msg.get("channel_username"),
        "date": date.isoformat(timespec="milliseconds"),
        "embedding_model": version,
        "text_hash": sha256(text.strip().encode("utf-8")).hexdigest(),
    }

class Embedder:
    def __init__(self, mongo, qdrant):
        self.mongo = mongo
        self.qdrant = qdrant
        cfg = config.get("pipeline")
        files = {
            "repo_id": cfg["embedding_model"], 
            "revision": cfg["embedding_revision"], 
            "allow_patterns": ["*.json", "*.safetensors", "*.txt"]
        }
        try:
            path = snapshot_download(**files, local_files_only=True)
        except LocalEntryNotFoundError:
            path = snapshot_download(**files)
        self.model = SentenceTransformer(path, local_files_only=True)
        self.version = model_version()
        self.index_version = f"{self.qdrant.collection_name}:{self.version}"

    def process_messages(self, batch_size=32, force=False):
        self.qdrant.create_collection(self.model.get_embedding_dimension(), self.version)
        count = 0
        with self.mongo.iter_index_messages(self.index_version, force=force) as cursor:
            batch = []
            for msg in cursor:
                batch.append(msg)
                if len(batch) == batch_size:
                    count += self.embedded_batch(batch)
                    batch.clear()
            if batch:
                count += self.embedded_batch(batch)
        return count

    def embedded_batch(self, batch):
        ids = [point_id(msg["channel_id"], msg["id"]) for msg in batch]
        old = self.qdrant.get_points(ids)
        pending = []
        texts = []
        remove = []
        ready = []
        keys = []
        for pid, msg in zip(ids, batch):
            payload = embedding_payload(msg, self.version)
            previous = old.get(pid)
            key = (msg["channel_id"], msg["id"])
            if payload is None and previous is None:
                ready.append(msg)
                continue

            if payload is not None and previous and payload == previous.payload:
                ready.append(msg)
                continue

            keys.append(key)

            if payload:
                pending.append((key, pid, payload))
                texts.append(msg["cleaned_text"].strip())
            else:
                remove.append((key, pid))

        vectors = self.model.encode(texts, show_progress_bar=False) if texts else []
        latest = self.mongo.get_messages_by_keys(keys)
        points = []
        stale = []
        for (key, pid, payload), vector in zip(pending, vectors, strict=True):
            msg = latest.get(key, {})

            if embedding_payload(msg, self.version) == payload:
                points.append(models.PointStruct(id=pid, vector=list(vector), payload=payload))
                ready.append(msg)

        for key, pid in remove:
            msg = latest.get(key, {})

            if embedding_payload(msg, self.version) is None:
                stale.append(pid)

                if msg:
                    ready.append(msg)

        self.qdrant.upsert(points)
        self.qdrant.delete_points(stale)
        for msg in ready:
            self.mongo.mark_indexed(msg, self.index_version)

        return len(points)