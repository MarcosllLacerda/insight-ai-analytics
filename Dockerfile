FROM node:22-bookworm-slim AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN --mount=type=secret,id=insight_ca \
    if [ -r /run/secrets/insight_ca ]; then export NODE_EXTRA_CA_CERTS=/run/secrets/insight_ca; fi; \
    npm ci
COPY frontend ./
RUN npm run build

FROM python:3.12-slim
COPY --from=ghcr.io/astral-sh/uv:0.11.0 /uv /usr/local/bin/uv
WORKDIR /app
ENV PYTHONPATH=/app/backend INSIGHT_DATA_DIR=/app/data PYTHONUNBUFFERED=1
COPY pyproject.toml uv.lock ./
RUN --mount=type=secret,id=insight_ca \
    if [ -r /run/secrets/insight_ca ]; then export SSL_CERT_FILE=/run/secrets/insight_ca; fi; \
    uv sync --locked --no-dev && useradd --system --uid 10001 insight && install -o insight -d /app/data
COPY --chown=insight:insight backend/insight ./backend/insight
COPY --from=web --chown=insight:insight /web/dist ./frontend/dist
USER insight
EXPOSE 3000
HEALTHCHECK --interval=20s --timeout=4s CMD ["/app/.venv/bin/python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:3000/api/health', timeout=3).read()"]
CMD ["/app/.venv/bin/uvicorn", "insight.api:app", "--host", "0.0.0.0", "--port", "3000"]
