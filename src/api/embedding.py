from contextlib import asynccontextmanager, closing
from threading import Lock

from fastapi import FastAPI, HTTPException
from ..mongodb import MongoDBClient
from ..qdrantdb import Qdrant
from ..embedder import Embedder

lock = Lock()

@asynccontextmanager
async def lifespan(app: FastAPI):
    with closing(MongoDBClient()) as mongo, closing(Qdrant()) as qdrant:
        app.state.embedder = Embedder(mongo, qdrant)
        yield

app = FastAPI(title="Embedding Service", lifespan=lifespan)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.post("/embeddings/index")
def index_embeddings():
    if not lock.acquire(blocking=False):
        raise HTTPException(status_code=409, detail="Indexing is already running")
    try:
        app.state.embedder.process_messages()
        return {"status": "success"}
    finally:
        lock.release()