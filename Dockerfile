# syntax=docker/dockerfile:1.7

FROM python:3.13-slim-bookworm AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app/src \
    PATH="/app/.venv/bin:${PATH}" \
    HF_HOME=/opt/huggingface \
    OCR__MODEL_DIR=/opt/models/SenOCR-Vi \
    SERVER__ENV=prod \
    SERVER__DEBUG=false

WORKDIR /app

# libgomp is required by the CPU PyTorch runtime used by OCR and embeddings.
RUN apt-get update \
    && apt-get install --no-install-recommends -y ca-certificates libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home --uid 10001 --shell /usr/sbin/nologin app \
    && mkdir -p /opt/huggingface /opt/models/SenOCR-Vi /app/.logs \
    && chown -R app:app /opt/huggingface /opt/models /app/.logs

COPY --from=ghcr.io/astral-sh/uv:0.13.10 /uv /uvx /usr/local/bin/

COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --locked --no-dev --extra ocr --no-install-project

# Cache BGE-M3 in the image so production tasks do not need model-hub access at startup.
RUN --mount=type=cache,target=/root/.cache/uv \
    uv run --no-sync python -c "from huggingface_hub import snapshot_download; snapshot_download('BAAI/bge-m3')"

COPY alembic.ini ./alembic.ini
COPY migrations ./migrations
COPY scripts ./scripts
COPY src ./src

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=120s --retries=3 \
    CMD ["python", "-c", "import json, os, urllib.request; url='http://127.0.0.1:'+os.getenv('SERVER__PORT','8000')+'/api/v1/health/'; response=json.load(urllib.request.urlopen(url, timeout=4)); raise SystemExit(0 if response.get('data', {}).get('healthy') else 1)"]

CMD ["python", "src/main.py"]
