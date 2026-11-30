# syntax=docker/dockerfile:1.7
# Bookshelf image (LLD §13): Node is used only to build the editor bundle.

FROM node:26-slim AS editor
WORKDIR /src/frontend/editor
COPY frontend/editor/package.json frontend/editor/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/editor/src ./src
RUN mkdir -p /src/blog/static/blog/editor && npm run build

FROM python:3.14-slim AS runtime
COPY --from=ghcr.io/astral-sh/uv:0.11 /uv /usr/local/bin/uv
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv \
    PATH="/opt/venv/bin:$PATH"
WORKDIR /app

COPY pyproject.toml uv.lock .python-version ./
RUN --mount=type=cache,target=/root/.cache/uv uv sync --locked --no-dev --no-install-project

COPY manage.py gunicorn.conf.py ./
COPY bookshelf ./bookshelf
COPY blog ./blog
COPY --from=editor /src/blog/static/blog/editor ./blog/static/blog/editor

# Throwaway values only for collectstatic; never persisted in the image.
RUN DJANGO_SECRET_KEY=build-only-not-a-secret-0000000000000000000000000000000000 \
    BOOKSHELF_SITE_URL=http://build.invalid ADMIN_USERNAME=build ADMIN_PASSWORD=build-only-password \
    BOOKSHELF_DATA_DIR=/tmp/build BOOKSHELF_MEDIA_DIR=/tmp/build/media \
    python manage.py collectstatic --noinput -v 0 && rm -rf /tmp/build

RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app \
    && mkdir -p /data /media && chown app:app /data /media
ENV BOOKSHELF_DATA_DIR=/data BOOKSHELF_MEDIA_DIR=/media
VOLUME ["/data", "/media"]
USER app
EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request,sys; sys.exit(0 if urllib.request.urlopen('http://localhost:8000/healthz', timeout=4).status == 200 else 1)"]

CMD ["gunicorn", "-c", "gunicorn.conf.py", "bookshelf.wsgi"]
