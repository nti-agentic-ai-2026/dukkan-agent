# Session 4: the Dukkan support API in a container.
#
#   docker compose up --build api                 # API + Qdrant (recommended; see docs/deploy_dry_run.md)
#   docker build -t dukkan .                      # image only
#   docker run --env-file .env -e USE_QDRANT_MEMORY=true -e MCP_TRANSPORT=stdio -p 8080:8080 dukkan
#
# Keys are never baked into the image: they come in at run time from .env.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    HF_HOME=/app/.cache/huggingface

WORKDIR /app

# CPU-only PyTorch first: sentence-transformers needs torch, and the default wheel
# pulls in several GB of GPU libraries that a laptop container never uses.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2,<3"

# Dependencies before code, so editing code doesn't reinstall everything.
COPY requirements.txt pyproject.toml ./
RUN grep -v '^-e ' requirements.txt > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt

COPY . .
RUN pip install --no-deps -e . \
    && useradd --create-home --uid 1000 app \
    && mkdir -p data/tickets data/returns data/vouchers data/charts state .cache/huggingface \
    && chown -R app:app /app

USER app

# Download the embedding model at build time, so the first request isn't a 0.5 GB wait.
# docker build --build-arg PRELOAD_MODEL=0 skips it (the model then downloads on first use).
ARG PRELOAD_MODEL=1
ARG EMBEDDING_MODEL=intfloat/multilingual-e5-small
RUN if [ "$PRELOAD_MODEL" = "1" ]; then \
      python -c "from sentence_transformers import SentenceTransformer; SentenceTransformer('${EMBEDDING_MODEL}')"; \
    fi

# Container defaults. The MCP server runs inside the container (stdio), and the policy
# collection is built on first start if it doesn't exist. docker run -e ... overrides these.
ENV MCP_TRANSPORT=stdio \
    AUTO_INGEST=true \
    PORT=8080

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
  CMD python -c "import urllib.request,os; urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8080\")}/health', timeout=4)"

CMD ["sh", "-c", "uvicorn api.main:app --host 0.0.0.0 --port ${PORT}"]
