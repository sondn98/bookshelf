# bookshelf
My digital bookshelf — notes and stories on what I've learned along the way

Bookshelf is a small personal blog. Guests read published posts by section,
by tag, through search and through an Atom feed, with a dark theme by default
and a light one to switch to. One admin writes posts in a WYSIWYG editor
(tables, highlighted code, images), manages sections, and imports Markdown
files. It is a single Django app on SQLite, behind Caddy, on one VPS.

Design docs: [`docs/01-requirements.md`](docs/01-requirements.md),
[`docs/02-high-level-design.md`](docs/02-high-level-design.md),
[`docs/03-low-level-design.md`](docs/03-low-level-design.md),
test report [`docs/04-test-report.md`](docs/04-test-report.md).

## Local setup

Requirements: [uv](https://docs.astral.sh/uv/) (Python 3.14 is fetched by uv
if missing). Docker is needed for the editor bundle and the e2e tests.

```bash
uv sync
cp .env.example .env            # then replace every change-me value
uv run --env-file .env python manage.py migrate
uv run --env-file .env python manage.py runserver
```

Open http://localhost:8000/ and log in at http://localhost:8000/admin/.

**Editor bundle.** The admin editor is built from `frontend/editor/` with
Node. Without it, the post form falls back to a raw HTML textarea. To build
it into `blog/static/blog/editor/editor.js`:

```bash
cd frontend/editor && npm ci && npm run build          # with Node 26 installed, or:
docker run --rm -v "$PWD":/w -w /w node:26-slim sh -c "npm ci && npm run build"
```

## Configuration

Everything is configured with environment variables. The app refuses to
start if any required one is missing or invalid, and it lists all problems at
once. The full table is in `docs/03-low-level-design.md` §10.

| Variable | Required | Notes |
|---|---|---|
| `DJANGO_SECRET_KEY` | yes | ≥ 50 random characters |
| `BOOKSHELF_SITE_URL` | yes (prod) | e.g. `https://blog.example.com` |
| `ADMIN_USERNAME` / `ADMIN_PASSWORD` | yes | the single admin account; password ≥ 12 chars |
| `DJANGO_DEBUG` | no | `true` only for local development |
| `BOOKSHELF_DATA_DIR` / `BOOKSHELF_MEDIA_DIR` | no | SQLite file and uploaded images (default `./var`) |
| `BOOKSHELF_SITE_TITLE`, `BOOKSHELF_SITE_DESCRIPTION`, `BOOKSHELF_TIME_ZONE` | no | display settings |
| `BOOKSHELF_TRUST_PROXY` | no | `true` behind Caddy (set by the compose file) |

## The admin account

There is no sign-up and no user table. The admin is whoever knows
`ADMIN_USERNAME` / `ADMIN_PASSWORD`. To change the password, edit the
environment and restart; every existing session is then logged out.

## Tests

```bash
uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest
```

End-to-end tests (Playwright + axe-core) run against the real image with the
compose stack. Caddy listens on `127.0.0.1:8080`; if that port is taken, set
`E2E_HTTP_PORT` (e.g. `export E2E_HTTP_PORT=18080`) for both commands:

```bash
(cd deploy && docker compose --env-file .env.e2e -f docker-compose.yml -f compose.e2e.yml up -d --build --wait \
  && docker compose --env-file .env.e2e -f docker-compose.yml -f compose.e2e.yml exec -T app python manage.py migrate)
uv run playwright install chromium
uv run pytest tests/e2e
(cd deploy && docker compose --env-file .env.e2e -f docker-compose.yml -f compose.e2e.yml down -v)
```

## Building and publishing

CI (`.github/workflows/ci.yml`) runs on every push and pull request. Pushing
a tag `vX.Y.Z` runs CI and then publishes `docker.io/<DOCKERHUB_USERNAME>/bookshelf`
(`X.Y.Z`, `X.Y`, `latest`) for `linux/amd64` and `linux/arm64`. This needs the
repository secrets `DOCKERHUB_USERNAME` and `DOCKERHUB_TOKEN` (a Docker Hub
access token with write scope).

## Deploying, backup and restore

CI doesn't deploy. Follow [`deploy/RUNBOOK.md`](deploy/RUNBOOK.md) for the
first install on a VPS, upgrades, rollback, nightly backups (restic to a local
repo plus Cloudflare R2) and restore.

## License

Apache-2.0, see [LICENSE](LICENSE). The test-only `tests/e2e/vendor/axe.min.js`
is axe-core under MPL-2.0 (license file alongside).
