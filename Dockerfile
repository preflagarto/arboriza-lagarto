FROM ghcr.io/astral-sh/uv:0.13.10 AS uv
FROM python:3.13-slim-bookworm AS base
COPY --from=uv /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    UV_PYTHON_DOWNLOADS=never \
    PATH="/opt/venv/bin:${PATH}"
WORKDIR /app
RUN groupadd --gid 10001 arboriza && useradd --uid 10001 --gid arboriza --create-home arboriza \
    && mkdir -p /app/staticfiles /dados/anexos && chown -R arboriza:arboriza /app /dados
COPY pyproject.toml uv.lock ./
RUN uv sync --locked --no-dev --no-install-project --no-cache
COPY --chown=arboriza:arboriza . .

FROM base AS development
RUN uv sync --locked --no-install-project --no-cache
USER arboriza
CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]

FROM base AS production
USER arboriza
CMD ["gunicorn", "--bind=0.0.0.0:8000", "--access-logfile=-", "config.wsgi:application"]
