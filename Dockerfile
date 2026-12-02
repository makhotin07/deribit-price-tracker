FROM ghcr.io/astral-sh/uv:0.13.1 AS uv
FROM python:3.13-slim-bookworm

COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev && useradd --system --create-home app
ENV PATH="/app/.venv/bin:$PATH"

COPY price_tracker ./price_tracker
COPY start.sh ./
USER app
CMD ["bash", "./start.sh"]
