FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONPATH=/app \
    PIP_NO_CACHE_DIR=1 \
    PIP_EXTRA_INDEX_URL=https://download.pytorch.org/whl/cpu

WORKDIR /app
# Dependencies first for layer caching; constraints.txt pins the verified versions.
# The CPU PyTorch index avoids multi-GB CUDA wheels in this local-first image.
COPY pyproject.toml constraints.txt ./
COPY app ./app
RUN pip install -c constraints.txt .

COPY migrations ./migrations
COPY scripts ./scripts
COPY alembic.ini ./

RUN useradd --create-home --uid 10001 roundzero \
    && mkdir -p /app/.models /app/.tmp \
    && chown -R roundzero:roundzero /app/.models /app/.tmp
USER roundzero

EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=5s --start-period=60s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/api/v1/health/live', timeout=4)"
CMD ["sh", "-c", "alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000"]
