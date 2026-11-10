# Production image for Cloud Run: multi-stage build, non-root user, gunicorn on port 8080 (slice A2).
# Base images are pinned by digest (python 3.13-slim-trixie, uv 0.11.21); bump them in one reviewed change.
# Python comes from Google's Docker Hub mirror: public.ecr.aws answered 429 "Data limit exceeded" to GitHub's shared runners (2026-10-16). The digest is the same image.
ARG PYTHON_IMAGE=mirror.gcr.io/library/python:3.13-slim-trixie@sha256:70729b46c69b4f1e97c4822c1af3df53a1476cf5ddc6c087c0c10bc3a5678c2f

FROM ${PYTHON_IMAGE} AS build
COPY --from=ghcr.io/astral-sh/uv:0.11.21@sha256:ff07b86af50d4d9391d9daf4ff89ce427bc544f9aae87057e69a1cc0aa369946 /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=0 \
    UV_LINK_MODE=copy \
    UV_COMPILE_BYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/app/.venv \
    PATH="/app/.venv/bin:$PATH"
WORKDIR /app
COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked
COPY manage.py ./
COPY config/ config/
COPY apps/ apps/
COPY static/ static/
COPY data/ data/
COPY scripts/i18n.py scripts/i18n_forms.py scripts/
# Translation catalogues (.mo files are not committed) and hashed static files.
RUN python scripts/i18n.py compile \
 && DJANGO_SETTINGS_MODULE=config.settings.prod \
    DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(50))')" \
    DATABASE_URL=sqlite:////tmp/build-only.sqlite3 \
    python manage.py collectstatic --noinput
# Drop the development tools (polib, pytest, ruff) from the environment that ships.
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev

FROM ${PYTHON_IMAGE} AS runtime
RUN groupadd --gid 10001 app \
 && useradd --system --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin app
WORKDIR /app
# Root-owned and read-only to the app user: a compromised process cannot rewrite its own code.
COPY --from=build /app/.venv /app/.venv
COPY --from=build /app/manage.py /app/manage.py
COPY --from=build /app/config /app/config
COPY --from=build /app/apps /app/apps
COPY --from=build /app/data /app/data
COPY --from=build /app/staticfiles /app/staticfiles
ENV PATH="/app/.venv/bin:$PATH" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    DJANGO_SETTINGS_MODULE=config.settings.prod
USER 10001:10001
EXPOSE 8080
# Cloud Run sends SIGTERM; gunicorn is PID 1 in exec form and drains for 30 seconds.
CMD ["gunicorn", "config.wsgi:application", "--bind", "0.0.0.0:8080", "--workers", "1", "--threads", "4", "--worker-tmp-dir", "/dev/shm", "--timeout", "60", "--graceful-timeout", "30", "--access-logfile", "-"]
