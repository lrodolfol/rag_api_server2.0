# syntax=docker/dockerfile:1

# ---------- Stage 1: build the dependencies into an isolated virtualenv ----------
FROM python:3.11-slim AS builder

ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

COPY requirements.txt .
RUN pip install --upgrade pip && pip install -r requirements.txt


# ---------- Stage 2: minimal runtime image ----------
FROM python:3.11-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_HOST=0.0.0.0 \
    APP_PORT=8000 \
    ENVIRONMENT=prod \
    CONFIG_FILE=/app/config/env.json

RUN groupadd --system app && useradd --system --gid app --no-create-home app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --chown=app:app main.py .
COPY --chown=app:app app ./app

# env.json (non-secret, environment-specific config) is mounted at runtime:
#   -v ./env.json:/app/config/env.json:ro
# Secrets are injected as environment variables (e.g. --env-file .env).
RUN mkdir -p /app/config && chown app:app /app/config

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
    CMD python -c "import os, urllib.request; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"APP_PORT\", \"8000\")}/health', timeout=4)" || exit 1

CMD ["python", "main.py"]
