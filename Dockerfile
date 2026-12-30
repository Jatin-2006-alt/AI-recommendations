FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml README.md ./
COPY src ./src
COPY app ./app
COPY scripts ./scripts
COPY data ./data

RUN pip install --no-cache-dir -e .

ENV PYTHONUNBUFFERED=1
ENV DATABASE_PATH=/app/data/catalog.db
ENV CACHE_DB_PATH=/app/data/llm_cache.db
ENV API_HOST=0.0.0.0

EXPOSE 8000 8501

CMD ["python", "scripts/run_api.py"]
