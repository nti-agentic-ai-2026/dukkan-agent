# Your capstone as a container (template from the Dukkan solution, templates/deploy/).
#
#   docker build -t <team>-capstone .
#   docker run --env-file .env -p 8080:8080 <team>-capstone
#   curl http://localhost:8080/health
#
# Keys are never baked into the image: they come in at run time with --env-file .env.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Only if your requirements include sentence-transformers (local embeddings): install the
# CPU build of PyTorch first, or the image pulls several GB of GPU libraries. Uncomment:
# RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.2,<3"

# Dependencies before code, so editing code doesn't reinstall everything.
# Your requirements.txt must include fastapi, uvicorn and, for tracing, langfuse and
# openinference-instrumentation-google-adk (copy the pins from the Dukkan requirements.txt).
COPY requirements.txt ./
RUN grep -v '^-e ' requirements.txt > /tmp/requirements.txt \
    && pip install -r /tmp/requirements.txt

COPY . .
# If your project is a package (pyproject.toml + "-e ." in requirements.txt), uncomment:
# RUN pip install --no-deps -e .

RUN useradd --create-home --uid 1000 app && chown -R app:app /app
USER app

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=4)"

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8080"]
