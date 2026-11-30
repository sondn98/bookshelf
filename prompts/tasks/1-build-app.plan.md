# Build the Bookshelf Personal Blog – Implementation Plan

<!--
Plan for prompts/tasks/1-build-app.md. Source of truth for the design:
docs/01-requirements.md (FR/NFR), docs/02-high-level-design.md (HLD),
docs/03-low-level-design.md (LLD; § numbers below refer to it).
No source files are touched while writing this plan.
-->

## Architecture Summary

1. `bookshelf/config.py` + `settings.py`: typed env config that fails fast
   at startup and lists every problem. Settings are built only from it
   (LLD §10).
2. `blog/models.py` + migrations: Section, Post, Tag, Media, LoginAttempt,
   the FTS5 `post_search` table, and the Uncategorized data migration.
   `Post.objects.published()` is the single visibility predicate (§2).
3. `blog/content.py`: Markdown→HTML, Pygments highlighting, the nh3
   allow-list sanitizer and HTML→text. Pure functions, and the only XSS
   choke point (§6).
4. `blog/auth.py` + `blog/middleware.py`: the auth seam (env credentials,
   PBKDF2, credential fingerprint, DB rate limit) and the default-deny
   `/admin/` guard (§4, §5).
5. `blog/posts.py`, `media.py`, `search.py`: post lifecycle services
   (shared by the admin views and the importer), image processing and
   cleanup, and the FTS index kept in the same transaction (§6–§8).
6. `blog/importer.py`: `.md` / `.zip` import with front matter, image
   rewriting and warnings, all in one transaction (§6).
7. `blog/views_public.py`, `feeds.py`, `sitemaps.py`, `context_processors.py`
   + templates + `static/blog/{css,js}`: the guest site, dynamic navigation
   and the dark/light theme (§3.1, §9).
8. `blog/views_admin.py` + `forms.py` + admin templates +
   `frontend/editor/`: custom admin UI and the TipTap editor bundle (§3.2,
   §9.4).
9. `Dockerfile`, `gunicorn.conf.py`, `deploy/`: multi-stage multi-arch
   image and the runtime kit (compose: app, Caddy, restic backup) with a
   runbook (§13).
10. Tests under `tests/{unit,integration,e2e}/`. Settings env is set in
    `tests/conftest.py` with a temporary data/media dir per session, and
    e2e runs against the compose stack. CI is in `.github/workflows/`
    (§12, §13).

---

## Directory Structure

The full tree is in LLD §1. In short:

```text
bookshelf/   config.py settings.py logs.py urls.py wsgi.py
blog/        models.py slugs.py content.py media.py posts.py search.py importer.py
             auth.py middleware.py context_processors.py forms.py
             views_public.py views_admin.py feeds.py sitemaps.py urls.py
             management/commands/prune_media.py migrations/ templates/blog/ static/blog/
frontend/editor/  package.json package-lock.json src/{editor.js,cell-align.js}
tests/       conftest.py unit/ integration/ e2e/ fixtures/
deploy/      docker-compose.yml compose.e2e.yml Caddyfile .env.example backup/ RUNBOOK.md
.github/workflows/  ci.yml release.yml
Dockerfile .dockerignore gunicorn.conf.py manage.py pyproject.toml uv.lock .env.example
```

---

## Planning Questions

> Every question must be answered by the owner before execution begins.

The planning decisions were raised and answered in the design phases. See
the Q&A logs in `docs/01-requirements.md` §11 (Q1.1–Q1.21),
`docs/02-high-level-design.md` §14 (Q2.1–Q2.13) and
`docs/03-low-level-design.md` §14 (Q3.1–Q3.7). The plan-specific ones are
repeated here so this file stands on its own.

### [Question 1]

How is Phase 4 work committed?

## [Answer 1]

Q3.5 A: branch `feat/build-app`, one local commit per completed step after
its verification passes (`[feat] Step N – <name>`). No push or PR without
separate approval.

### [Question 2]

What does CI run against for e2e, and within what budget?

## [Answer 2]

Q3.6 B: e2e against the built image via `deploy/docker-compose.yml` +
`compose.e2e.yml`, with a PR pipeline of ≤ 12 min. Release (multi-arch)
runs only on `v*` tags.

### [Question 3]

Which test and quality tools?

## [Answer 3]

Q3.3 B + Q3.4 A: pytest, pytest-django, pytest-playwright, axe-core
(test-only); ruff, mypy `--strict` + django-stubs; no JS linter.

---

## Implementation Steps

> Each step leaves the app runnable and the gate green. Once its
> verification passes: tick the box, add a note if reality differed, and
> commit (Answer 1). Pinned versions are the ones in LLD/HLD §8, resolved
> into `uv.lock` / `package-lock.json`.

- [x] **Step 0 – Branch**: `git switch -c feat/build-app`. The pre-existing
  staged deletions of `prompts/tasks/9-litellm-provider*.md` are never
  committed by me: every commit uses an explicit pathspec
  (`git commit -- <paths>`), so they stay staged and untouched. *(done: `feat/build-app`; the 9-litellm deletions stay staged and uncommitted)*
- [x] **Step 1 – Skeleton & tooling**: `pyproject.toml` (runtime deps:
  django 6.1.3, nh3, markdown-it-py, mdit-py-plugins, pygments, pillow,
  gunicorn, whitenoise, pyyaml; dev deps: ruff, mypy, django-stubs, pytest,
  pytest-django, pytest-playwright; ruff/mypy/pytest config), `uv.lock`,
  `manage.py`, `bookshelf/{__init__,settings,urls,wsgi}.py` (minimal),
  `blog/{__init__,apps}.py`, `tests/conftest.py`, `.env.example`,
  `.gitignore` additions. *Serves:* NFR-10. *Verify:* full gate green with
  `tests/unit/test_smoke.py::test_django_check` (`manage.py check` passes). *(done together with steps 2–12, 14, 15 in one commit, because a slow network delayed the first run until all of it was written; see the commit body. Changes from plan: added `tests/settings.py` (pytest-django loads settings before conftest, so the test env is set there); dropped `mdit-py-plugins` (tables and strikethrough are built into markdown-it-py); added `.python-version` = 3.14; pinned `types-pyyaml`.)*
- [x] **Step 2 – Config & logging**: `bookshelf/config.py`
  (`load_config`, `ConfigError`), `settings.py` wired to it (sessions,
  CSRF-in-session, SQLite PRAGMAs, WhiteNoise, CSP, security settings per
  §5/§10/§11.1), `bookshelf/logs.py` (JSON formatter, redaction). *Serves:*
  NFR-4, NFR-2. *Verify:* `tests/unit/test_config.py`,
  `tests/unit/test_logging.py`. *(done; `check --deploy` is clean, with W005/W008/W021 silenced and the reasons noted in settings)*
- [x] **Step 3 – Data model & slugs**: `blog/models.py`, `blog/slugs.py`,
  migrations `0001_initial`, `0002_post_search_fts`, `0003_uncategorized`.
  *Serves:* FR-16/19 (constraints, system section), FR-6 (table), NFR-12.
  *Verify:* `tests/unit/test_slugs.py` (Vietnamese, CJK fallback, 80-char
  cut), `tests/integration/test_models.py` (constraints, single system
  section, FTS5 present). *(done; also added `blog/netutil.py` (client IP) so that middleware and auth share it)*
- [x] **Step 4 – Content pipeline**: `blog/content.py` (+ XSS corpus and
  editor round-trip fixtures in `tests/fixtures/`). *Serves:* FR-26, FR-20
  (server side), FR-28 (conversion). *Verify:* `tests/unit/test_content.py`. *(done; editor fixture is hand-written for now and gets replaced with real output in step 13)*
- [x] **Step 5 – Layout, theme, health & errors**: `templates/blog/base.html`,
  `errors/*.html`, `static/blog/css/site.css` (tokens §9.3), `static/blog/js/theme.js`,
  `views_public.healthz`, handler404/403/500/CSRF-failure view,
  `blog/urls.py`, `bookshelf/urls.py`, `RequestLogMiddleware`. *Serves:*
  FR-10, FR-33, FR-34, NFR-5/6. *Verify:* `tests/unit/test_contrast.py`,
  `tests/integration/test_health.py`, `test_public.py::test_themed_404_500_no_traceback`. *(done; `theme.js` is a blocking external script in `<head>` (CSP-safe), so there is **no** theme flash and FA-L6 no longer applies)*
- [x] **Step 6 – Guest reading**: `PostQuerySet.published()`,
  `context_processors.nav`, `views_public` home/post/section/tag with
  pagination, `_post_list.html`, `_pagination.html`, post/section/tag
  templates with SEO/OG meta. *Serves:* FR-1–5, FR-9. *Verify:*
  `tests/integration/test_public.py`, `test_sections.py::test_uncategorized_hidden_when_empty`. *(done)*
- [x] **Step 7 – Feed, sitemap, robots**: `blog/feeds.py`, `blog/sitemaps.py`,
  robots view. *Serves:* FR-7, FR-8. *Verify:* `tests/integration/test_feeds.py`. *(done; feed and sitemap wrapped in `require_safe` after the authz table test caught POST returning 200)*
- [x] **Step 8 – Search**: `blog/search.py` (index/unindex/search, query
  neutralization), `views_public.search`, `search.html`. *Serves:* FR-6.
  *Verify:* `tests/integration/test_search.py`. *(done)*
- [x] **Step 9 – Auth & guard**: `blog/auth.py`, `blog/middleware.py`
  (`AdminGuardMiddleware`), `views_admin` login/logout + a minimal
  `/admin/` placeholder page, `admin/base.html`, `admin/login.html`,
  `errors/429.html`. *Serves:* FR-11–15. *Verify:*
  `tests/integration/test_auth.py`, `tests/integration/test_authz_table.py`. *(done; admin routes are in `blog/urls_admin.py`)*
- [x] **Step 10 – Admin sections**: `forms.SectionForm`, section
  list/new/edit/move/delete views and templates. *Serves:* FR-16–19, FR-5.
  *Verify:* `tests/integration/test_sections.py`; authz table auto-covers
  the new routes. *(done)*
- [x] **Step 11 – Admin posts (server side)**: `blog/posts.py`
  (`save_post`, `publish`, `unpublish`, `delete_post`, `parse_tags`, tag
  pruning, search sync), `forms.PostForm`, post list/new/edit/publish/
  unpublish/delete views, templates (body as a plain textarea until step
  13), draft preview in `post_detail`. *Serves:* FR-20–25, FR-2 (preview).
  *Verify:* `tests/integration/test_posts.py`, `tests/unit/test_tags.py`. *(done; editing also deletes media that was removed from the body and is no longer referenced)*
- [x] **Step 12 – Media**: `blog/media.py`, `POST /admin/media/`, cover
  upload/remove on `PostForm`, `sync_post_media`, cleanup on delete +
  opportunistic orphan prune, `management/commands/prune_media.py`, DEBUG
  media serving. *Serves:* FR-27, FR-23. *Verify:*
  `tests/unit/test_media.py`, `tests/integration/test_media_upload.py`,
  `test_posts.py::test_delete_removes_post_tags_and_unshared_media`. *(done)*
- [x] **Step 13 – TipTap editor**: `frontend/editor/{package.json,
  package-lock.json,src/editor.js,src/cell-align.js}` (TipTap 3.35.1,
  esbuild 0.28.2), `admin/post_form.html` integration (CSRF meta, hidden
  body, toolbar, alt dialog, beforeunload, Preview). Needs Node locally
  for this step (or `docker build --target editor`). *Serves:* FR-20.
  *Verify:* `npm run build` succeeds; `test_content.py::test_editor_roundtrip_fixtures`
  updated with real editor output captured from the bundle; manual review
  in the browser (e2e comes in step 17).
- [x] **Step 14 – Markdown import**: `blog/importer.py`
  (`import_upload`, `ImportResult`, `ImportRejected`), import view +
  `admin/import_form.html`. *Serves:* FR-28–32. *Verify:*
  `tests/unit/test_importer.py`, `tests/integration/test_import.py`. *(done)*
- [x] **Step 15 – Hardening pass**: security headers test, cookie
  attributes (no guest cookie, no `csrftoken` cookie), trusted-proxy IP
  handling, `|safe`-only-once template test, request-size limits, and a
  review of all logging calls for redaction. *Serves:* NFR-2/3/4/9.
  *Verify:* `tests/integration/test_security_headers.py`,
  `tests/unit/test_templates.py`; full gate. *(done; includes the no-inline-script/style/handler test)* *(done; the bundle is built with Node 26 in Docker (`npm ci && npm run build`, 446 KB) and the lockfile was generated in a container, since there's no Node on the host. Real editor output is captured in `tests/fixtures/editor/tiptap-all-elements.{html,expected}` and every supported element survives sanitizing (R-1). Two bugs found by e2e and fixed: toolbar labels now equal their accessible names (axe label-in-name), and toolbar mousedown no longer steals editor focus. TipTap's `style`/`colgroup` on tables is stripped server-side as designed; in the editor the CSP blocks those inline column widths, which is cosmetic only.)*
- [x] **Step 16 – Container image**: `Dockerfile` (editor + runtime stages,
  non-root, healthcheck), `.dockerignore`, `gunicorn.conf.py`. *Serves:*
  NFR-7/10, FR-33. *Verify:* `docker build .` succeeds;
  `docker run` with test env → `/healthz` 200; image runs as uid 10001. *(done; image builds, reports healthy standalone, runs as uid 10001, serves hashed static files, logs JSON. Gunicorn 27's control socket is disabled because it tried to write to read-only `$HOME`.)*
- [x] **Step 17 – Runtime kit & e2e**: `deploy/docker-compose.yml`,
  `compose.e2e.yml`, `Caddyfile`, `deploy/.env.example`,
  `deploy/backup/{Dockerfile,backup.sh,restore.sh}`, `deploy/RUNBOOK.md`;
  `tests/e2e/{conftest.py,test_guest.py,test_admin.py,test_a11y.py,
  test_backup.py}`, `tests/e2e/vendor/axe.min.js`. *Serves:* FR-35, FR-10,
  FR-20, FR-27, FR-28 (e2e), NFR-5/6. *Verify:* `docker compose -f
  deploy/docker-compose.yml -f deploy/compose.e2e.yml up -d` then
  `uv run pytest tests/e2e` green (backup test against a **local** restic
  repo only; no R2).
- [x] **Step 18 – CI workflow**: `.github/workflows/ci.yml` (`checks` +
  `e2e` jobs, caches, artifacts, timeouts). *Serves:* Phase 6 CI.
  *Verify:* manual review + `docker run rhysd/actionlint` locally. A real
  run happens on the first push, which **needs your approval**. *(done; actionlint is clean. e2e jobs bring up the compose stack, then run `migrate`, then pytest. It has **not run on GitHub yet**, since that needs your approval to push.)*
- [x] **Step 19 – Release workflow**: `.github/workflows/release.yml`
  (reuses CI, QEMU + buildx, Docker Hub login from secrets, metadata
  tags). *Serves:* Phase 6 CD (publish only). *Verify:* actionlint +
  `docker buildx build --platform linux/amd64,linux/arm64 .` locally
  (no push). A real run on the first `v*` tag needs your approval and your
  `DOCKERHUB_*` secrets. *(done; actionlint is clean, and a local `docker buildx build --platform linux/amd64,linux/arm64` succeeds with nothing pushed. A real run needs your approval plus the `DOCKERHUB_*` secrets and a `v*` tag.)* *(done; 11/11 e2e pass against the compose stack. Changes found along the way: **CR-1** (owner-approved) gives the backup container a read-write data mount and runs `sqlite3` as uid 10001, because WAL needs `-shm`; the backup container mounts under `/source` and starts after `app`, so it can't seed volume ownership; the slug CHECK regex dropped `(?:…)` (migration 0004) because the sqlite3 CLI's regexp can't parse it and `integrity_check` evaluates CHECKs; Caddy strips `Server`; the e2e port is configurable (`E2E_HTTP_PORT`). axe runs with `bypass_csp` in the test browser only.)*
- [x] **Step 20 – Docs**: `README.md` (what it is, local setup, config,
  admin credentials, tests, building/publishing, deploying via the runbook,
  backup/restore); ensure `deploy/RUNBOOK.md` is complete. *Verify:*
  manual review; follow the README from a fresh `git clone` into a temp
  dir → app runs and tests pass. *(done; I followed the README in a fresh clone: `uv sync`, `.env` from the example, `migrate`, `runserver`; pages respond and the full gate passes there. Added a note on the e2e port.)*
- [x] **Step 21 – Test report (Phase 5)**: `docs/04-test-report.md`:
  commands run, results, the FR → test traceability matrix with pass/fail,
  known gaps (e.g. R2 upload and real CI runs pending approval). *Verify:*
  every FR-1…FR-35 row has ≥ 1 passing test, or is listed as a gap with a
  reason. *(done; `docs/04-test-report.md`, built from JUnit results: 290/290 pass, all FR-1…35 covered, 8 known gaps listed. While writing it I found the a11y test silently skipped the post page on a fresh stack; fixed, so it now publishes and checks a post.)*
- [x] **Step 22 – Verify**: full gate — `uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest tests/unit tests/integration`, plus `uv run pytest tests/e2e` against the compose stack. *(done; ruff, format and mypy clean; 279 unit/integration and 11 e2e pass locally; GitHub CI green on `c1938a7` (checks 0:35, e2e 1:50).)*

No step is blocked: every planning question is answered.

---

## Verification

- Per step: the tests named in the step, run before ticking it, plus
  `uv run ruff check . && uv run mypy` on the changed code.
- Steps verified partly by manual review: 13 (editor UX in the browser),
  18 and 19 (workflows can only really run on GitHub after an approved
  push/tag), 20 (docs). The report says which.
- Before reporting done: the full gate in Step 22, run for real, with the
  results reported as they are (failures with output).

---

## Out of scope / deferred

- Everything in `docs/01-requirements.md` §9 (the non-goals).
- **Real deployment, R2 bucket creation, Docker Hub push, any `git push`**:
  each needs your explicit approval at the time (Operating Rule 6). The
  plan produces everything needed and stops there.
- Automated deployment to the VPS (Q2.7).

---

## Notes / flagged assumptions (reversible)

- Step order follows the task's suggested slices, except that the
  **content pipeline (step 4) comes before the guest pages**: guest pages
  render stored sanitized HTML, so fixtures need the sanitizer.
- If any step shows the LLD is wrong, I stop and raise a change request
  before touching code (Operating Rule 5).
- FA-L1…FA-L10 in LLD §15 apply.
