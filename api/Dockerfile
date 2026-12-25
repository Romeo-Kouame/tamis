# À construire depuis la racine du dépôt : docker build -f api/Dockerfile .
FROM python:3.14-slim-trixie
COPY --from=ghcr.io/astral-sh/uv:0.11.32 /uv /bin/uv
WORKDIR /app
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
COPY engine/pyproject.toml engine/
COPY api/pyproject.toml api/
RUN uv sync --locked --no-dev --package tamis-api --no-install-workspace --no-cache
COPY engine/src engine/src
COPY api/src api/src
RUN uv sync --locked --no-dev --package tamis-api --no-editable --no-cache \
  && useradd --create-home tamis
USER tamis
ENV PATH="/app/.venv/bin:$PATH"
CMD ["sh", "-c", "exec uvicorn --factory tamis_api.main:create_app --host 0.0.0.0 --port ${PORT:-8080} --no-access-log --no-server-header --limit-concurrency 300 --timeout-graceful-shutdown 8"]
