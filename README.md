# News Publications Aggregator

An automated ML pipeline for collecting and analyzing Russian-language news publications. The system currently supports Telegram channels, groups semantically related posts into events, and uses a local LLM to generate daily news digests for manual review.

## Technologies

- Python and Telethon — extensible scraping interface and incremental Telegram data collection.
- Apache Airflow — scheduled orchestration of data collection, text preprocessing, and embedding indexing.
- Sentence Transformers and ru-en-RoSBERTa — batch text embeddings.
- FastAPI — standalone embedding service with a persistently loaded ML model.
- Qdrant — vector storage, cosine similarity search, and semantic clustering of related publications.
- llama.cpp and Qwen3 1.7B — local LLM inference, event ranking, and source-based summarization.
- MongoDB — storage of raw and processed publications, collection checkpoints, news clusters, and digest drafts.
- PostgreSQL — Airflow metadata storage.
- Docker Compose — containerized infrastructure and service management.

## Installation

```bash
git clone https://github.com/0xJakuzya/telegram-news-aggregator.git
cd telegram-news-aggregator
```

For local execution, install the Python dependencies:

```bash
python -m pip install -r requirements.txt
```

## Setup

### 1. Environment variables

Create a `.env` file in the project root:

```env
# Telegram API (get credentials at my.telegram.org)
TELEGRAM_API_ID=your_api_id
TELEGRAM_API_HASH=your_api_hash

# Telegram session
SESSION_NAME=session
SESSION_DIR=sessions

# MongoDB
MONGO_ADDRESS=mongodb://localhost:27017
MONGO_DATABASE_NAME=telegram_sentiment

# Qdrant
QDRANT_URL=http://localhost:6333
QDRANT_COLLECTION_NAME=news_messages

# Airflow
AIRFLOW_DB_PASSWORD=your_database_password
AIRFLOW_JWT_SECRET=your_jwt_secret
AIRFLOW_API_SECRET=your_api_secret

# Optional local LLM
# LLAMA_CPP_URL=http://127.0.0.1:8081
```

### 2. Telegram authorization

An authorized Telegram session is required for automated data collection.

For initial authorization, start the databases and run the local pipeline:

```bash
docker compose up -d mongodb qdrant
python main.py
```

Complete the Telegram QR authentication if requested. The session will be saved in the `sessions/` directory and reused by Airflow.

## Running

### Automated pipeline

Start the infrastructure:

```bash
docker compose up -d --build
```

Open the Airflow UI at `http://localhost:8080`, sign in as `admin`, and enable the `news_ingestion` DAG.


## Project structure

```text
telegram-news-aggregator/
├── config/
│   ├── channels.json
│   ├── pipeline.json
│   ├── preprocessing.json
│   ├── prompt.txt
│   └── summary_prompt.txt
├── dags/
│   └── dag.py              # Airflow ingestion DAG
├── src/
│   ├── api/
│   │   ├── __init__.py
│   │   └── embedding.py    # FastAPI embedding service
│   ├── scrapers/
│   │   ├── __init__.py
│   │   ├── base.py         # Abstract scraper interface
│   │   └── telegram.py     # Telegram scraper
│   ├── collector.py        # Incremental data collection
│   ├── preprocessing.py    # Text cleaning and processing
│   ├── mongodb.py          # Document storage
│   ├── embedder.py         # Embedding generation and indexing
│   ├── qdrantdb.py         # Vector storage
│   ├── semantic_search.py  # Semantic similarity search
│   ├── event_clusterer.py  # Event clustering
│   ├── event_ranker.py     # Event ranking
│   ├── summarizer.py       # News summarization
│   ├── llama.py            # llama.cpp client
│   └── utils.py            # Configuration loading
├── sessions/               # Local Telegram sessions
├── main.py                 # Manual pipeline entry point
├── requirements.txt
├── Dockerfile
└── docker-compose.yml
```
