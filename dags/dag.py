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
    
    collect_messages()

news_ingestion()