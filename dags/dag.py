import asyncio
from contextlib import closing
from datetime import timedelta
import pendulum
from airflow.sdk import dag, task

@dag(
    dag_id="news_ingestion",
    schedule="*/15 * * * *",
    start_date=pendulum.datetime(2026, 12, 29, tz="Europe/Moscow"),
    catchup=False,
    max_active_runs=1,
    tags=["telegram", "ingestion"]
)
def news_ingestion():
    @task(retries=2, retry_delay=timedelta(minutes=2), execution_timeout=timedelta(minutes=10))
    def collect_messages():
        from src.collector import MessageCollector

        with closing(MessageCollector()) as collector:
            count = asyncio.run(collector.run(interactive=False))
            print(f"New messages: {count}")

        return count

    @task(retries=2, retry_delay=timedelta(minutes=2), execution_timeout=timedelta(minutes=10))
    def preprocess_messages():
        from src.mongodb import MongoDBClient
        from src.preprocessing import MessageProcessor

        with closing(MongoDBClient()) as mongo:
            count = MessageProcessor(mongo).run()
            print(f"Processed messages: {count}")

        return count

    @task(retries=2, retry_delay=timedelta(minutes=2), execution_timeout=timedelta(minutes=15))
    def generate_embeddings():
        import os
        import json
        from urllib.request import Request, urlopen

        url = os.environ["EMBEDDING_SERVICE_URL"]
        req = Request(f"{url}/embeddings/index", method="POST")
        with urlopen(req, timeout=600) as response:
            result = json.load(response)

        return result
    
    collect_messages() >> preprocess_messages() >> generate_embeddings()

news_ingestion()