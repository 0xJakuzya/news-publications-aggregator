FROM python:3.11-slim AS app
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.6"
RUN pip install --no-cache-dir -r requirements.txt
COPY main.py .
COPY src/ src/
COPY config/ config/
CMD ["python", "main.py"]

FROM apache/airflow:3.1.7 AS airflow
RUN pip install --no-cache-dir \
    apache-airflow==${AIRFLOW_VERSION} \
    telethon \
    pymongo \
    python-dotenv \
    qrcode