# Bookshelf — Low-Level Design (Phase 3)

> Status: **APPROVED by the owner (Phase 3 gate, 2026-11-30).**
> Inputs: `docs/01-requirements.md`, `docs/02-high-level-design.md` (both
> approved 2026-11-30). Companion plan: `prompts/tasks/1-build-app.plan.md`.
> **No source code before the Phase 3 gate.**

---

## Question batch 1 — detailed decisions

### Q3.1 — Code layout

How is the Django code split?

Options:
- **A — One project package + one app**: `bookshelf/` (settings, urls, wsgi,
  config loading) and `blog/`, which holds everything else in plain modules
  (`models.py`, `auth.py`, `guard.py`, `content.py`, `media.py`,
  `importer.py`, `search.py`, `views_public.py`, `views_admin.py`,
  `feeds.py`, `sitemaps.py`, `forms.py`, `templates/`, `static/`).
  Tradeoff: least ceremony, and everything is one `grep` away. `views_admin.py`
  will be the largest file (~400 lines; it can be split into a `views/`
  package if it grows).
- **B — One Django app per HLD component** (`accounts`, `blog`, `media`,
  `importer`, `adminui`). Tradeoff: clear boundaries, but five apps with
  their own `apps.py`/migrations for ~3k lines of code, plus cross-app
  imports everywhere.

Recommendation: **A**, because it matches "no abstractions for single-use
code". The HLD components become modules, not apps. (The owner decides.)

**Answer:** A

### Q3.2 — Slug rules for non-ASCII titles

NFR-12 says slugs from non-ASCII titles are transliterated. Django's
built-in `slugify` drops characters it can't decompose. I tested it on this
machine:

| Title | Django `slugify` |
|---|---|
| `Hà Nội` | `ha-noi` ✅ |
| `Đà Lạt mùa đông` | `a-lat-mua-ong` ❌ (drops `đ`/`Đ`) |
| `日本の旅` | `` (empty) ❌ |

Options:
- **A — Django `slugify` + a small replacement table** (`đ→d`, `Đ→D`,
  `ß→ss`, `æ→ae`, `ø→o`, …) applied first, with a fallback to `post-<id>` /
  `section-<id>` when the result is empty. Tradeoff: no new dependency, and
  it covers Latin scripts (including Vietnamese). CJK titles get the
  fallback, and you can always type a slug by hand.
- **B — `python-slugify` + `text-unidecode`** (a new dependency).
  Tradeoff: also transliterates CJK/Cyrillic roughly (`日本の旅` →
  `ri-ben-nolu`, not great), at the cost of two more packages to pin.
- **C — Unicode slugs** (`allow_unicode=True`, e.g. `/posts/đà-lạt-mùa-đông`).
  Tradeoff: readable in the address bar, but they are percent-encoded when
  shared (`%C4%91%C3%A0-…`), and this contradicts NFR-12.

Common rules in every option: lower-case `[a-z0-9-]`, max **80** characters
(cut at a hyphen), no leading or trailing hyphens. The slug can be edited,
and validation enforces the same pattern.

Recommendation: **A**. (The owner decides.)

**Answer:** A

### Q3.3 — Test tooling

Options:
- **A — `pytest` + `pytest-django`** for unit and integration tests,
  **`pytest-playwright`** (Chromium only in CI) for end-to-end tests, and a
  **unit test that computes WCAG contrast ratios** from the theme tokens in
  the CSS for both themes.
- **B — A + `axe-core`** injected into pages during e2e only (a dev-only JS
  file, MPL-2.0 — corrected from "MIT" during Phase 4), which fails on serious accessibility violations on the main
  pages in both themes. Tradeoff: catches missing labels, landmarks and
  contrast in the rendered page rather than only in tokens. One more dev
  dependency.
- **C — Django's built-in test runner** (`manage.py test`) + Playwright.
  Tradeoff: no pytest plugin, but more verbose tests and weaker
  parametrization (the FR-15 route table relies on it).

Recommendation: **B**, because NFR-5 (AA in both themes) is otherwise only
checked through tokens. (The owner decides.)

**Answer:** B

### Q3.4 — Lint / format / type-check

Options:
- **A — Python: `ruff` (lint + format) and `mypy --strict` with
  `django-stubs`** on our own code (migrations excluded). **Editor JS: plain
  ES modules, no linter**; esbuild only bundles. CSS has no linter.
  Tradeoff: the minimum toolchain, with the JS kept small (~150 lines).
- **B — A + Biome** (one tool for JS lint + format) on the editor source.
  Tradeoff: consistent JS style, and one more Node dev dependency and CI
  step.
- **C — A, but with `pyright`** instead of mypy. Tradeoff: faster, but
  Django typing support is weaker without the mypy plugin.

Recommendation: **A**. The template's full gate is
`uv run ruff check . && uv run ruff format --check . && uv run mypy && uv run pytest`.
(The owner decides.)

**Answer:** A

### Q3.5 — Commit and branching policy (Operating Rule 6)

How is the Phase 4 work committed? Pushing to GitHub always needs your
separate approval.

Options:
- **A — A feature branch `feat/build-app`, with one local commit per
  completed plan step**, each made after that step's verification passes
  (subject `[feat] Step N – <name>`). No push until you approve; then one PR
  into `master`. Tradeoff: a reviewable history and an easy rollback per
  step, with many commits.
- **B — The same branch, but one squashed commit at the end** (the house
  convention in the `/task` skill). Tradeoff: a clean history, but nothing
  to roll back to between steps of a long build.
- **C — I never commit; you commit.** Tradeoff: full control, but the work
  sits uncommitted for a long time.

Also: the working tree currently shows `prompts/tasks/9-litellm-provider*.md`
**staged as deleted**. That predates this task. I'll leave it alone and keep
it out of any commit unless you say otherwise.

Recommendation: **A**. (The owner decides.)

**Answer:** A

### Q3.6 — CI time budget and e2e target

Options:
- **A — PR/push pipeline ≤ 10 min**: one job for lint, format, types and
  unit/integration tests, and one job for e2e against `runserver` with the
  editor bundle built (cached Node/uv/Playwright), both in parallel, plus a
  single-arch (amd64) image build that is not pushed. The **release
  pipeline** (on `v*` tags) builds the multi-arch image with no fixed budget
  (arm64 is slow).
- **B — The same, but e2e runs against the built Docker image** (closer to
  production: Gunicorn, WhiteNoise, settings). Tradeoff: more realistic, and
  it adds ~2–3 min and runs after the image build instead of in parallel.
- **C — ≤ 15 min, both B's realism and full multi-arch builds on every
  PR.** Tradeoff: slow feedback for little gain.

Recommendation: **B**, staying within a **12 min** budget, because it tests
what you will actually run. (The owner decides.)

**Answer:** B

### Q3.7 — Editor UX details (FR-20)

How should composing feel? Each item is a small scope choice.

1. **Image insertion**: toolbar "Upload image" button only, or also
   **paste/drag-and-drop** an image into the editor (which uploads it)?
   Suggestion: both.
2. **Unsaved-changes warning** when leaving the editor: yes/no?
   Suggestion: yes (a `beforeunload` prompt).
3. **Autosave** of drafts: no (manual Save only) / every N seconds?
   Suggestion: **no**, since it adds conflict cases for little gain.
4. **Alt text**: required prompt on insert (the image can't be inserted
   without it, NFR-5) or optional? Suggestion: required, with a
   "decorative image" checkbox for `alt=""`.
5. **Preview**: "Preview" opens the post's public URL in a new tab (works
   for drafts thanks to FR-24). Suggestion: yes. There's no side-by-side
   preview, since WYSIWYG already is one.

Recommendation: **1 both, 2 yes, 3 no, 4 required with a decorative option,
5 yes.** (The owner decides.)

**Answer:** Follow your recommendation

---

## What batch 1 implies

Every answer matched the recommendation: one project package plus one
`blog` app (Q3.1 A); Django `slugify` with a replacement table and an ID
fallback (Q3.2 A); pytest + pytest-django + pytest-playwright + axe-core
(Q3.3 B); ruff + `mypy --strict` + django-stubs, no JS linter (Q3.4 A);
branch `feat/build-app` with one local commit per step and no push without
approval (Q3.5 A); e2e against the built image in ≤ 12 min (Q3.6 B);
paste/drop + button upload, unsaved-changes warning, no autosave, required
alt text with a "decorative" option, and Preview in a new tab (Q3.7).

---

## 1. Repository / directory structure

```text
.
├── pyproject.toml              # deps (pinned), ruff/mypy/pytest config
├── uv.lock
├── manage.py
├── gunicorn.conf.py
├── Dockerfile                  # stages: editor (node) → runtime (python)
├── .dockerignore
├── .env.example                # local-dev placeholders
├── README.md
├── bookshelf/                  # Django project package
│   ├── __init__.py
│   ├── config.py               # typed env loading, fail fast (ConfigError)
│   ├── settings.py             # built from config.load_config()
│   ├── logs.py                 # JSON formatter + redaction filter
│   ├── urls.py
│   └── wsgi.py
├── blog/                       # the single Django app
│   ├── __init__.py
│   ├── apps.py
│   ├── models.py               # Section, Post, Tag, Media, LoginAttempt
│   ├── slugs.py                # make_slug(), SLUG_RE
│   ├── content.py              # markdown_to_html, highlight, sanitize, html_to_text
│   ├── media.py                # process_upload(), sync_post_media(), delete_orphans()
│   ├── posts.py                # save_post(), publish(), unpublish(), delete_post(), parse_tags()
│   ├── search.py               # index_post(), unindex_post(), search()
│   ├── importer.py             # import_upload() → ImportResult
│   ├── auth.py                 # THE auth seam: check_password_login(), login(), logout(), is_admin()
│   ├── middleware.py           # AdminGuardMiddleware, RequestLogMiddleware
│   ├── context_processors.py   # nav sections, site settings
│   ├── forms.py
│   ├── views_public.py         # home, post, section, tag, search, robots, healthz, errors
│   ├── views_admin.py          # login/logout, posts, sections, media upload, import
│   ├── feeds.py                # Atom feed
│   ├── sitemaps.py
│   ├── urls.py
│   ├── management/commands/prune_media.py
│   ├── migrations/
│   │   ├── 0001_initial.py
│   │   ├── 0002_post_search_fts.py      # RunSQL: FTS5 virtual table
│   │   └── 0003_uncategorized.py        # data: system section
│   ├── templates/blog/...      # see §9 page inventory
│   └── static/blog/
│       ├── css/site.css        # theme tokens + layout + code token colours
│       ├── js/theme.js         # light/dark switch
│       └── editor/             # editor.js built here (git-ignored)
├── frontend/editor/            # TipTap source (Node, build-time only)
│   ├── package.json            # exact versions
│   ├── package-lock.json
│   └── src/
│       ├── editor.js           # toolbar, upload, alt dialog, form sync
│       └── cell-align.js       # class-based table-cell alignment extension
├── tests/
│   ├── conftest.py             # settings env, factories, admin_client fixture
│   ├── unit/                   # pure functions, no HTTP
│   ├── integration/            # Django test client + DB
│   ├── e2e/                    # Playwright against compose stack
│   │   ├── conftest.py
│   │   └── vendor/axe.min.js   # axe-core 4.14.1 (MPL-2.0, unmodified + license file), test-only
│   └── fixtures/               # sample .md, small JPEG/PNG built in conftest
├── deploy/
│   ├── docker-compose.yml      # app, caddy, backup
│   ├── compose.e2e.yml         # override: http-only Caddy, test env
│   ├── Caddyfile
│   ├── .env.example            # production placeholders
│   ├── backup/
│   │   ├── Dockerfile          # restic/restic:0.20.0 + sqlite
│   │   ├── backup.sh
│   │   └── restore.sh
│   └── RUNBOOK.md              # install, upgrade, rollback, backup/restore
├── .github/workflows/
│   ├── ci.yml                  # push + PR (also called by release)
│   └── release.yml             # v* tags → Docker Hub multi-arch
└── docs/01…04-*.md
```

`.gitignore` additions: `var/`, `frontend/editor/node_modules/`,
`blog/static/blog/editor/`, `staticfiles/`, `deploy/.env`.

---

## 2. Data model

```mermaid
erDiagram
    SECTION ||--o{ POST : contains
    POST }o--o{ TAG : "post_tags"
    POST }o--o{ MEDIA : "post_media (body refs + cover)"
    POST }o--o| MEDIA : cover
    SECTION {
        int id PK
        varchar name "≤100, unique (case-insensitive)"
        varchar slug "≤80, unique"
        text description "blank ok"
        int position "display order"
        bool is_system "true only for Uncategorized"
        datetime created_at
        datetime updated_at
    }
    POST {
        int id PK
        varchar title "≤200, required"
        varchar slug "≤80, unique"
        int section_id FK "PROTECT"
        varchar summary "≤300, blank ok"
        int cover_id FK "nullable, SET_NULL"
        text body_html "sanitized"
        varchar status "draft|published"
        datetime created_at
        datetime updated_at
        datetime published_at "nullable"
    }
    TAG {
        int id PK
        varchar name "≤50"
        varchar slug "≤60, unique"
    }
    MEDIA {
        int id PK
        varchar file_name "unique, <32 hex>.jpg|png"
        varchar content_type "image/jpeg|image/png"
        int width
        int height
        int size_bytes
        datetime created_at
    }
    LOGIN_ATTEMPT {
        int id PK
        varchar ip "GenericIPAddress"
        datetime attempted_at
    }
```

**Constraints and indexes**

| Table | Constraint / index |
|---|---|
| `Section` | `UniqueConstraint(Lower("name"))`; `slug` unique; `UniqueConstraint(fields=["is_system"], condition=Q(is_system=True))` (at most one system section); `CheckConstraint(slug matches ^[a-z0-9]+(-[a-z0-9]+)*$)` |
| `Post` | `slug` unique + same slug check; `CheckConstraint(status in {draft, published})`; `CheckConstraint(status='draft' OR published_at IS NOT NULL)`; index `(status, -published_at)`; index `(section, status, -published_at)` |
| `Tag` | `slug` unique; `UniqueConstraint(Lower("name"))` |
| `Post.tags` | Django M2M (`blog_post_tags`), unique pair |
| `Post.media` | Django M2M (`blog_post_media`): every media item the post references (body + cover), used for cleanup |
| `LoginAttempt` | index `(ip, attempted_at)` |
| sessions | `django.contrib.sessions` table |

**Search table** (migration 0002, `RunSQL`, reversible):

```sql
CREATE VIRTUAL TABLE post_search USING fts5(
    title, summary, body, tags,
    tokenize = 'unicode61 remove_diacritics 2'
);  -- rowid = blog_post.id; only published posts are present
```

`remove_diacritics 2` makes `ha noi` match `Hà Nội`. If the SQLite build
lacks FTS5, the migration fails loudly (R-7).

**Migrations**: Django migrations only. `0003_uncategorized` inserts
`Section(name="Uncategorized", slug="uncategorized", is_system=True,
position=0)`. Production runs `manage.py migrate` explicitly (runbook).
Rule for later changes: migrations stay additive within a minor version,
so rolling back to the previous image is safe. Anything destructive gets
a major version bump and a backup step in its release notes.

**Published predicate.** `PostQuerySet.published()` returns
`filter(status="published")`. It is the **only** visibility filter, used by
home, section, tag, feed, sitemap, nav counts and search indexing
(HLD §10, scheduled-publishing seam).

---

## 3. Routes / API contract

All HTML pages use trailing slashes (Django `APPEND_SLASH`), so
`/posts/<slug>` 301-redirects to `/posts/<slug>/` (FA-L1). `page` is a
positive int. A bad or out-of-range page returns 404, except that page 1
of an empty list is 200.

### 3.1 Public

| Method | Path | Auth | Request | Response | Codes |
|---|---|---|---|---|---|
| GET | `/` | none | `?page` | home list (10) | 200, 404 |
| GET | `/posts/<slug>/` | none (admin sees drafts) | — | post page | 200, 404 |
| GET | `/sections/<slug>/` | none | `?page` | section list | 200, 404 |
| GET | `/tags/<slug>/` | none | `?page` | tag list (404 if no published posts) | 200, 404 |
| GET | `/search/` | none | `?q` (≤ 100 chars), `?page` | search page/results | 200, 404 |
| GET | `/feed.xml` | none | — | Atom 1.0, 20 latest | 200 |
| GET | `/sitemap.xml` | none | — | sitemap XML | 200 |
| GET | `/robots.txt` | none | — | text/plain | 200 |
| GET | `/healthz` | none | — | `ok` / `unavailable` text | 200, 503 |
| GET | `/media/<name>` | none | — | image (Caddy in prod; Django in DEBUG) | 200, 404 |
| GET | `/static/…` | none | — | WhiteNoise | 200, 404 |

### 3.2 Admin

Everything under `/admin/` is behind `AdminGuardMiddleware` (§4). Every POST
needs a CSRF token. Form errors re-render the form with **200** and
field errors. Success uses **302** (POST/redirect/GET) plus a flash
message.

| Method | Path | Request | Success | Errors |
|---|---|---|---|---|
| GET | `/admin/login/` | `?next` | login form | — |
| POST | `/admin/login/` | `username`, `password`, `next` | 302 → `next` (if same-host) or `/admin/` | 200 generic error; 429 locked; 403 CSRF |
| POST | `/admin/logout/` | — | 302 → `/` | 403 CSRF |
| GET | `/admin/` | `?status=draft|published`, `?page` | post list | 404 bad page |
| GET/POST | `/admin/posts/new/` | `PostForm` (multipart) | 302 → edit page | 200 + errors |
| GET/POST | `/admin/posts/<id>/edit/` | `PostForm` (multipart) | 302 → edit page | 200 + errors; 404 |
| POST | `/admin/posts/<id>/publish/` | — | 302 → edit page | 404 |
| POST | `/admin/posts/<id>/unpublish/` | — | 302 → edit page | 404 |
| GET/POST | `/admin/posts/<id>/delete/` | confirm | 302 → `/admin/` | 404 |
| GET | `/admin/sections/` | — | list with up/down/edit/delete | — |
| GET/POST | `/admin/sections/new/` | `SectionForm` | 302 → list | 200 + errors |
| GET/POST | `/admin/sections/<id>/edit/` | `SectionForm` | 302 → list | 200 + errors; 404 |
| POST | `/admin/sections/<id>/move/` | `direction=up|down` | 302 → list | 400 bad direction; 404 |
| GET/POST | `/admin/sections/<id>/delete/` | confirm (shows post count) | 302 → list | **403 if system**; 404 |
| POST | `/admin/media/` | multipart `file`, header `X-CSRFToken` | **201** JSON `{"url": "/media/<name>", "width": n, "height": n}` | **400** JSON `{"error": "<reason>"}`; 403 |
| GET/POST | `/admin/import/` | multipart `file` (.md / .zip) | 302 → edit page of new post, warnings as flash messages | 200 + error (nothing created) |

**PostForm fields**: `title` (required, ≤ 200), `slug` (optional; derived
from the title when blank; must match the slug pattern; unique), `section`
(select, default Uncategorized), `summary` (≤ 300), `tags` (text,
comma-separated, ≤ 10 tags, each ≤ 50 chars), `cover` (optional file),
`remove_cover` (checkbox), `body` (hidden textarea that the editor fills
in). Save buttons: **Save draft** / **Save & publish** (`action=draft|publish`)
on new posts, and **Save** on existing ones (status changes through the
publish/unpublish buttons).

**SectionForm fields**: `name` (required, ≤ 100, case-insensitively
unique), `slug` (optional → slugified name), `description` (≤ 500). For
the system section, `name` and `slug` are read-only and ignored on the
server.

---

## 4. Authorization

- **Single enforcement point:** `blog.middleware.AdminGuardMiddleware`,
  placed after `SessionMiddleware`.

  ```python
  ADMIN_PREFIX = "/admin/"
  PUBLIC_ADMIN_PATHS = frozenset({"/admin/login/"})

  if path.startswith(ADMIN_PREFIX) and path not in PUBLIC_ADMIN_PATHS and not auth.is_admin(request):
      if request.method in ("GET", "HEAD"):
          return redirect(f"/admin/login/?next={quote(path)}")
      raise PermissionDenied  # 403, themed page
  ```

- Views never check roles themselves. The only other call to
  `auth.is_admin()` is in `views_public.post_detail`, which shows drafts to
  the admin (FR-24). That is a read-only widening, not a protection.
- **Default-deny test** (`tests/integration/test_authz_table.py`): it walks
  `get_resolver().url_patterns`, builds a concrete URL for every pattern
  under `/admin/` (dummy IDs), and asserts that an anonymous GET gives a
  302 to login and an anonymous POST gives 403, for every route except
  `/admin/login/`. A new admin route is covered without editing the test.
- Mutating endpoints outside `/admin/`: **none**. This is asserted by a
  test that POSTs to every public route and expects 405 (or 403 from
  CSRF), never 2xx.

---

## 5. Auth details

| Item | Design |
|---|---|
| Credentials | `ADMIN_USERNAME`, `ADMIN_PASSWORD` from env. `ADMIN_PASSWORD` must be ≥ 12 chars and not equal to a placeholder (`change-me…`). |
| Check | At import time, `auth.py` computes `_HASH = make_password(ADMIN_PASSWORD)` (Django PBKDF2-SHA256, Django's default iteration count). Login runs `check_password(submitted, _HASH)` **always**, even for a wrong username (no timing difference), then `hmac.compare_digest(username, ADMIN_USERNAME)`. It succeeds only if both pass. `django.contrib.auth` is **not** in `INSTALLED_APPS`; only its `hashers` module is used. |
| Session content | `session["identity"] = "admin"`, `session["cred_fp"] = hmac_sha256(SECRET_KEY, f"{username}\0{password}")`. `is_admin()` returns true only if both match the current env values. A credential change plus restart therefore invalidates all sessions (FR-14). |
| Session cookie | Name `bookshelf_session`, `HttpOnly`, `Secure` (unless `BOOKSHELF_COOKIE_SECURE=false` for local/e2e http), `SameSite=Lax`, `SESSION_COOKIE_AGE=604800` (7 d), `SESSION_SAVE_EVERY_REQUEST=True` (sliding), DB engine. `request.session.cycle_key()` on login, `flush()` on logout. |
| CSRF | `CsrfViewMiddleware` with **`CSRF_USE_SESSIONS=True`**, so the token lives in the session and there is no extra cookie (NFR-9). Forms use `{% csrf_token %}`. The editor reads the token from `<meta name="csrf-token">` and sends `X-CSRFToken`. `CSRF_TRUSTED_ORIGINS = [SITE_URL]`. Failures render the themed 403 page. |
| Rate limiting | Inside `check_password_login(request, u, p)`: (1) delete `LoginAttempt` rows older than 15 min; (2) if the client IP has ≥ 5 rows, raise `LoginLocked` → 429, **before** checking credentials; (3) on failure, insert a row; (4) on success, delete that IP's rows (FA-L2). |
| Client IP | When `BOOKSHELF_TRUST_PROXY=true` (compose), the **right-most** `X-Forwarded-For` entry (Caddy overwrites the header with the real peer address). Otherwise `REMOTE_ADDR`. |
| Logout | POST only, so a link from another site can't log you out. |
| Bootstrap | None needed: set `ADMIN_USERNAME`/`ADMIN_PASSWORD` in `deploy/.env` (mode 600) and start. |
| OIDC seam | A future `views_admin.oidc_callback` validates the IdP response and calls the same `auth.login(request)`. `is_admin()` would then check `identity` plus a provider-specific fingerprint. Nothing outside `auth.py` changes. |

---

## 6. Content pipeline

```
editor HTML ─┐
             ├─► highlight_code_blocks() ─► sanitize() ─► Post.body_html ─► template |safe
import .md ──► markdown_to_html() ─┘
                                            └─► html_to_text() ─► FTS5 "body" column
```

All functions live in `blog/content.py`. They are pure and have no DB
access.

- **`markdown_to_html(md: str) -> str`**: `MarkdownIt("commonmark",
  {"html": False}).enable(["table", "strikethrough"])`. Raw HTML inside
  Markdown is **escaped, not passed through** (FA-L3). Fenced code
  becomes `<pre><code class="language-x">`.
- **`highlight_code_blocks(html: str) -> str`**: a regex over
  `<pre><code(?: class="language-([\w+#-]{1,30})")?>(.*?)</code></pre>`
  (DOTALL). It unescapes the inner text, strips any existing tags (from an
  earlier highlight), runs Pygments `HtmlFormatter(nowrap=True)` with the
  lexer for that language, and falls back to escaped plain text when the
  language is unknown. The result is
  `<pre class="code"><code class="language-x">…<span class="k">…</span></code></pre>`.
  It is idempotent, so saving the same post again gives the same output.
  `sanitize()` runs **after** it, so a crafted input can't sneak markup
  through.
- **`sanitize(html: str) -> str`**: `nh3.clean()` with:

  | Element | Allowed attributes |
  |---|---|
  | `p`, `h2`, `h3`, `h4` | `class` ∈ {`align-left`,`align-center`,`align-right`} |
  | `strong`, `em`, `s`, `code`, `br`, `hr`, `blockquote`, `ul`, `ol`, `li` | — (`code`: `class` = `language-[\w+#-]+`) |
  | `pre` | `class` = `code` |
  | `span` | `class` matching `^[a-z0-9]{1,4}( [a-z0-9]{1,4})*$` (Pygments short token classes) |
  | `a` | `href`, `title` |
  | `img` | `src`, `alt`, `width`, `height` |
  | `table`, `thead`, `tbody`, `tr` | — |
  | `th`, `td` | `class` ∈ align classes |

  `url_schemes = {"http", "https", "mailto"}`. `link_rel = "noopener
  noreferrer"` on every link (FA-L4). An `attribute_filter` enforces the
  class rules above and allows `img src` only when it starts with
  `/media/` or `https://`, so `img` loses its `src` otherwise. `h1` is not
  allowed, because the post title is the page's only `h1`. Everything else
  (`script`, `style`, `iframe`, `on*`, `style=`, `colspan`, `rowspan`, …)
  is removed. Comments are stripped.
- **`html_to_text(html) -> str`**: `nh3.clean(html, tags=set())`, then
  unescape and collapse whitespace. Used for the FTS body.
- **Templates**: `body_html` is output with `|safe` **only** in
  `post_detail.html`. Everything else is auto-escaped. A unit test greps
  the templates to check that `|safe` appears in that one place.

**Front-matter mapping (import)**

| Key | Type accepted | Maps to | Invalid → |
|---|---|---|---|
| `title` | str ≤ 200 | `title` | error |
| `slug` | str | `slug` (normalized with `make_slug`; warning if changed) | — |
| `section` | str (name or slug, case-insensitive) | `section` | unknown → Uncategorized + warning (FR-32) |
| `summary` | str ≤ 300 | `summary` | error |
| `tags` | list[str] or comma-separated str | tags (same rules as the form) | error |
| `date` | YAML date/datetime or ISO-8601 str | `published_at` (naive → `TIME_ZONE`) | error |
| `status` | `draft` \| `published` | `status` (default `draft`) | error |
| `cover` | str (path inside zip) | `cover` | missing → warning |
| other keys | any | ignored | warning |

Front matter is detected only when the file starts with `---\n` and has a
closing `\n---\n`. It is parsed with `yaml.safe_load` and must be a mapping
(error otherwise). With no `title`, the first line matching `^# (.+)$` is
used and removed from the body, or else the file stem.

**Import errors (`ImportRejected`, nothing created)**: wrong extension;
not UTF-8 (a BOM is stripped); empty file; YAML error (line number
included); field type error; zip with 0 or ≥ 2 `.md` files; zip with > 100
entries, > 100 MB uncompressed, an absolute path, a `..` segment, or a
symlink entry; upload > 50 MB. **Warnings** (post created): unknown
section, slug suffixed, slug normalized, missing image paths, image
rejected by the media service, cover missing, unknown front-matter keys.

**Image references on import**: after `markdown_to_html`, each
`<img src="X">` with a relative `X` (no scheme, not starting with `/` or
`//`) is resolved with `posixpath.normpath` relative to the `.md` file's
directory inside the zip. A match goes through `media.process_upload` and
`src` is rewritten. A miss leaves the image (alt kept, `src` dropped by
the sanitizer) and adds a warning. A `.md` uploaded alone treats every
relative image as missing.

---

## 7. Media handling

`blog/media.py`, constants: `MAX_UPLOAD_BYTES = 10 * 1024 * 1024`,
`MAX_EDGE = 1600`, `Image.MAX_IMAGE_PIXELS = 40_000_000`.

1. **Size**: reject if `upload.size > MAX_UPLOAD_BYTES` (`MediaRejected("too large")`).
   Caddy also caps request bodies at 60 MB, and Django's
   `DATA_UPLOAD_MAX_MEMORY_SIZE` stays at its default for non-file fields.
2. **Type sniffing**: `Image.open()`, then `img.format in {"JPEG", "PNG"}`
   (the extension and the client's content type are ignored).
   `DecompressionBombError`, `UnidentifiedImageError` and any other format
   give `MediaRejected`.
3. **Normalize**: `ImageOps.exif_transpose()` (so the orientation stays
   right once EXIF is dropped), then `img.thumbnail((1600, 1600))`, which
   never upscales.
4. **Re-encode**: JPEG → `RGB`, `quality=85, optimize=True, progressive=True`.
   PNG → `optimize=True`. No `exif=`/`pnginfo=` is passed, so all metadata
   is dropped.
5. **Name & store**: `secrets.token_hex(16) + (".jpg" | ".png")` in
   `MEDIA_ROOT` (flat). It is written to a temp file and then
   `os.replace`d. A `Media` row records the type, size and dimensions.
6. **Serve**: production uses Caddy `handle /media/*` → `file_server` from
   the read-only volume, with `header X-Content-Type-Options nosniff` and
   `Cache-Control "public, max-age=31536000, immutable"`; names are never
   reused. DEBUG uses `django.views.static.serve`.
7. **References**: `sync_post_media(post)` runs after every save. It
   collects `/media/(<32 hex>\.(jpg|png))` from `body_html` plus the cover
   and sets `post.media`.
8. **Cleanup**: on `delete_post`, the post's media IDs are collected; after
   the delete, any `Media` row with no posts left is deleted, and its file
   is unlinked in `transaction.on_commit`. Uploads that were never saved
   into a post (an editor tab abandoned) are removed **opportunistically**:
   every `save_post` and `delete_post` also deletes `Media` rows (and
   files) that have no posts and are older than 24 h. `manage.py
   prune_media` does the same on demand (FA-L5).

---

## 8. Section lifecycle

| Operation | Behaviour |
|---|---|
| Create | `position = max(position) + 1`; slug = `make_slug(name)` if blank; uniqueness errors on the form |
| Rename / edit | name, slug, description editable (except the system section's name/slug). The section URL changes with the slug; post URLs never change |
| Reorder | `move up/down` swaps `position` with the neighbour in one transaction (no JS) |
| Delete | GET: confirm page showing "N posts will be moved to Uncategorized". POST: in one transaction, `Post.objects.filter(section=s).update(section=uncategorized)`, then `s.delete()`. The system section gives 403 |
| Navigation | the `context_processors.nav` query: `Section.objects.annotate(n=Count("posts", filter=Q(posts__status="published"))).order_by("position", "name")`, dropping the system section when `n == 0`. It runs on every request (no cache), so changes show up straight away (FR-5) |

**Slugs (`blog/slugs.py`)**: `make_slug(text, fallback)` applies the
replacement table (`đ→d, Đ→D, ß→ss, æ→ae, Æ→AE, ø→o, Ø→O, ł→l, Ł→L, þ→th,
œ→oe`), then `django.utils.text.slugify`. It cuts at the last hyphen
within 80 chars, and returns `fallback` (`post-<id>` / `section-<id>`,
assigned after insert) when the result is empty. `SLUG_RE =
^[a-z0-9]+(?:-[a-z0-9]+)*$`. Editor clashes give a form error (FA-13).
Import clashes get `-2`, `-3`, … (FR-30).

**Tags (`posts.parse_tags`)**: split on commas, trim, collapse internal
whitespace, drop empty values, de-duplicate case-insensitively, at most 10
tags and 50 chars each (form error otherwise). Each tag is matched by
`make_slug(name)` or created. After every post save or delete, tags with
no posts are deleted (FR-25).

---

## 9. UI

### 9.1 Page inventory (`blog/templates/blog/`)

| Template | Page |
|---|---|
| `base.html` | skeleton: `<html data-theme="dark" lang="en">`, header (site title, nav, search link, theme button), main, footer (feed link) |
| `_post_list.html` / `_pagination.html` | shared list item + "Newer / Older" |
| `home.html`, `section_detail.html`, `tag_detail.html`, `search.html` | lists |
| `post_detail.html` | article (+ "Draft" banner for the admin) |
| `errors/400.html`, `403.html`, `404.html`, `429.html`, `500.html` | themed errors; `500.html` uses no template context that could fail |
| `admin/base.html` | admin chrome: links to Posts · Sections · Import · New post · Log out |
| `admin/login.html` | login form |
| `admin/post_list.html`, `post_form.html`, `post_confirm_delete.html` | posts |
| `admin/section_list.html`, `section_form.html`, `section_confirm_delete.html` | sections |
| `admin/import_form.html` | import |

### 9.2 Wireframes

```
Guest — home (desktop, content column max 42rem, centered)
┌──────────────────────────────────────────────────────────────┐
│ Bookshelf          Tech · Economics · Travel     Search  ☾/☀ │
├──────────────────────────────────────────────────────────────┤
│  ┌────────┐  Post title (link)                               │
│  │ cover  │  12 Nov 2026 · Tech · #python #django            │
│  └────────┘  Summary text, two or three lines…               │
│  ────────────────────────────────────────────────────────    │
│  ┌────────┐  Another post …                                  │
│  └────────┘                                                  │
│                         ← Newer   Older →                    │
├──────────────────────────────────────────────────────────────┤
│  RSS feed                                                    │
└──────────────────────────────────────────────────────────────┘

Guest — post                         Mobile (360 px)
┌─────────────────────────────┐      ┌──────────────────┐
│ header…                     │      │ Bookshelf    ☾/☀ │
│ # Post title                │      │ Tech · Econ · …  │ (wraps)
│ 12 Nov 2026 · Tech · #tags  │      ├──────────────────┤
│ [ cover image ]             │      │ [cover, 100%]    │
│ Body text … link …          │      │ Post title       │
│ ┌──────┬──────┐ (scrolls    │      │ meta             │
│ │ th   │ th   │  inside box │      │ summary          │
│ ├──────┼──────┤  if wide)   │      │ ──────────       │
│ │ td   │ td   │             │      │ …                │
│ └──────┴──────┘             │      └──────────────────┘
│ ┌ code block (surface bg) ┐ │
│ └─────────────────────────┘ │
└─────────────────────────────┘

Admin — post editor
┌──────────────────────────────────────────────────────────────┐
│ Posts · Sections · Import · + New post              Log out  │
├──────────────────────────────────────────────────────────────┤
│ Title [________________________]  Slug [_____________]       │
│ Section [Uncategorized ▾]  Tags [python, django______]       │
│ Summary [___________________________________________]        │
│ Cover [Choose file] □ remove cover                           │
│ ┌ B I S <> │ H2 H3 H4 │ • 1. ❝ ― │ 🔗 │ {} lang▾ │ ⊞ ▾ │ 🖼 │ ↶ ↷ ┐ │
│ │                                                        │   │
│ │  WYSIWYG area (paste / drop images here)               │   │
│ └────────────────────────────────────────────────────────┘   │
│ [Save draft] [Save & publish]  Preview ↗      Status: Draft  │
│                                    [Publish] [Delete]        │
└──────────────────────────────────────────────────────────────┘
```

### 9.3 Theme tokens

CSS custom properties: `:root, [data-theme="dark"]` hold the dark values
(also the no-JS default), and `[data-theme="light"]` overrides them. Body
text is a system font stack at 1.125 rem with 1.7 line-height, and the
content column has `max-width: 42rem`. Contrast was computed with the
WCAG 2.x formula. `tests/unit/test_contrast.py` re-computes every pair
from `site.css`.

| Token | Dark | vs bg | vs surface | Light | vs bg | vs surface | Target |
|---|---|---|---|---|---|---|---|
| `--bg` | `#111418` | — | — | `#fbfbf9` | — | — | — |
| `--surface` (code/table header) | `#1c2128` | — | — | `#eef0f2` | — | — | — |
| `--text` | `#e6e6e6` | 14.80 | 12.97 | `#1d1f23` | 15.93 | 14.45 | 4.5 |
| `--muted` | `#a8b0ba` | 8.43 | 7.39 | `#545b64` | 6.63 | 6.01 | 4.5 |
| `--link` | `#8cc4ff` | 10.07 | 8.83 | `#0b57a4` | 6.96 | 6.31 | 4.5 |
| `--accent` (focus ring, buttons) | `#f0b35a` | 9.94 | 8.71 | `#8a4b00` | 6.57 | 5.95 | 3.0 (UI) |
| `--danger` | `#ff8a80` | 8.09 | 7.09 | `#b3261e` | 6.31 | 5.72 | 4.5 |
| `--control-border` (inputs) | `#7d8590` | 4.95 | 4.34 | `#767d86` | 4.02 | 3.64 | 3.0 (UI) |
| `--rule` (decorative dividers) | `#3d444d` | 1.88 | — | `#d0d4da` | — | — | none (decorative) |
| button text on `--accent` | `--bg` | 9.94 | — | `--bg` | 6.57 | — | 4.5 |
| code `--tk-keyword` | `#ff9ac1` | — | 8.20 | `#a3195b` | — | 6.46 | 4.5 |
| code `--tk-string` | `#a5d6a7` | — | 9.85 | `#1b6b20` | — | 5.80 | 4.5 |
| code `--tk-comment` | `#9aa4ae` | — | 6.39 | `#5b636c` | — | 5.33 | 4.5 |
| code `--tk-number` | `#ffcc80` | — | 10.94 | `#8a4b00` | — | 5.95 | 4.5 |
| code `--tk-function` | `#90caf9` | — | 9.25 | `#0b57a4` | — | 6.31 | 4.5 |
| code `--tk-type` | `#ce93d8` | — | 6.77 | `#6a1b9a` | — | 8.22 | 4.5 |

Pygments token classes map to these six tokens in `site.css` (keywords →
`k*`, strings → `s*`, comments → `c*`, numbers → `m*`, functions/classes →
`nf`/`nc`, builtins/types → `nb`/`kt`). Everything else uses `--text`.
Focus: a 3 px `--accent` outline on every interactive element.

**Theme switch (`theme.js`, loaded with `<script src defer>` in `<head>`)**:
on load it applies `localStorage.theme` if it is `light`/`dark`, and
reveals the `hidden` toggle button. A click flips `data-theme` and saves
the choice. With no JS, the page stays dark and the button stays hidden.
A light-mode visitor may see a brief dark flash on load, because the
strict CSP rules out an inline script (FA-L6).

### 9.4 Editor (`frontend/editor/src/editor.js`)

TipTap 3.35.1: `StarterKit` (heading levels 2–4, the built-in `codeBlock`
disabled, Link with `protocols: http, https, mailto`, `openOnClick: false`)
+ `CodeBlock` (`languageClassPrefix: "language-"`, language `<select>`:
plain, bash, css, go, html, java, javascript, json, python, rust, sql,
typescript, yaml) + `Image` + `TableKit` (`resizable: false`, no
merge/split commands exposed) + `cell-align.js` (an `align` attribute on
cells/paragraphs rendered as `class="align-*"`, never `style`). Behaviour:
the toolbar as in the §9.2 wireframe; image via button, **paste or drop**,
each `POST /admin/media/` with `X-CSRFToken`; an **alt-text dialog**
(required unless "Decorative image" is ticked, which gives `alt=""`); on
submit `body.value = editor.getHTML()`; a **`beforeunload` warning** while
dirty; no autosave; "Preview ↗" opens `/posts/<slug>/` in a new tab (saved
version). Built by `esbuild src/editor.js --bundle --minify --format=esm
--outfile=../../blog/static/blog/editor/editor.js`.

---

## 10. Configuration

Loaded once by `bookshelf/config.py::load_config(os.environ) -> Config` (a
frozen dataclass). It collects **all** problems, then raises `ConfigError`
listing them, so the process exits before serving anything. For local
dev, run `uv run --env-file .env manage.py runserver`; uv reads the file,
so no dotenv package is needed.

| Env var | Default | Secret | Rules |
|---|---|---|---|
| `DJANGO_SECRET_KEY` | — **required** | ✅ | ≥ 50 chars; not `change-me*` |
| `DJANGO_DEBUG` | `false` | | bool |
| `BOOKSHELF_SITE_URL` | `http://localhost:8000` if DEBUG, else **required** | | absolute http(s) URL; host → `ALLOWED_HOSTS` (+ `localhost` for health checks), origin → `CSRF_TRUSTED_ORIGINS` |
| `ADMIN_USERNAME` | — **required** | | 1–150 chars |
| `ADMIN_PASSWORD` | — **required** | ✅ | ≥ 12 chars; not `change-me*` |
| `BOOKSHELF_DATA_DIR` | `./var` | | DB at `<dir>/db.sqlite3`; created if missing |
| `BOOKSHELF_MEDIA_DIR` | `./var/media` | | created if missing |
| `BOOKSHELF_SITE_TITLE` | `Bookshelf` | | header, `<title>`, feed |
| `BOOKSHELF_SITE_DESCRIPTION` | `Notes and stories on what I've learned along the way` | | home meta description, feed subtitle |
| `BOOKSHELF_TIME_ZONE` | `UTC` | | valid IANA zone |
| `BOOKSHELF_TRUST_PROXY` | `false` | | `true` → `SECURE_PROXY_SSL_HEADER` + XFF client IP |
| `BOOKSHELF_COOKIE_SECURE` | `true` (`false` if DEBUG) | | bool |
| `BOOKSHELF_LOG_LEVEL` | `INFO` | | DEBUG/INFO/WARNING/ERROR |
| `GUNICORN_WORKERS` | `3` | | int 1–16 (read by `gunicorn.conf.py`) |
| *deploy only:* `BOOKSHELF_IMAGE` | `docker.io/<user>/bookshelf:latest` | | image ref used by compose |
| *deploy only:* `BOOKSHELF_SITE_ADDRESS` | — | | Caddy site address (`blog.example.com`; `:80` in e2e) |
| *backup:* `RESTIC_PASSWORD` | — **required** | ✅ | stored in your password manager too |
| *backup:* `RESTIC_R2_REPOSITORY` | — **required** | | `s3:https://<account>.r2.cloudflarestorage.com/<bucket>` |
| *backup:* `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` | — **required** | ✅ | R2 API token (bucket-scoped) |
| *backup:* `BACKUP_SCHEDULE` | `0 3 * * *` | | cron |
| *CI:* `DOCKERHUB_USERNAME` / `DOCKERHUB_TOKEN` | GitHub secrets | ✅ | release workflow only |

Fixed settings (not configurable): sessions/CSRF as in §5; security headers
as in §11.1; `SQLITE` options `init_command="PRAGMA journal_mode=WAL;
PRAGMA synchronous=NORMAL; PRAGMA busy_timeout=5000; PRAGMA
foreign_keys=ON"` and `transaction_mode="IMMEDIATE"`; `STORAGES`
static backend = WhiteNoise `CompressedManifestStaticFilesStorage` (plain
storage under tests).

---

## 11. Error handling and logging

### 11.1 Security headers (Django settings plus built-in middleware)

`SecurityMiddleware`: `SECURE_HSTS_SECONDS=31536000` (off if DEBUG),
`SECURE_CONTENT_TYPE_NOSNIFF`, `SECURE_REFERRER_POLICY="same-origin"`,
`SECURE_CROSS_ORIGIN_OPENER_POLICY="same-origin"`. `X_FRAME_OPTIONS="DENY"`.
CSP uses **Django's built-in `ContentSecurityPolicyMiddleware`** (Django
≥ 6.0) with `SECURE_CSP = {default-src 'self'; script-src 'self';
style-src 'self'; img-src 'self' https:; object-src 'none'; base-uri
'none'; form-action 'self'; frame-ancestors 'none'}` (HLD allowed `data:`
in `img-src`; it's dropped because nothing needs it). No custom CSP code.

### 11.2 Error types

| Exception (in `blog/…`) | Raised by | User-facing result |
|---|---|---|
| `ConfigError` (`bookshelf.config`) | startup | process exits non-zero; message lists every bad/missing var (names only, never values) |
| `LoginLocked` (`auth`) | login | 429 page "Too many attempts, try again in 15 minutes" |
| `MediaRejected(reason)` (`media`) | upload, import | JSON 400 `{"error": reason}` / form error / import warning |
| `ImportRejected(reason)` (`importer`) | import | form re-rendered with the reason; nothing created |
| `Http404`, `PermissionDenied`, CSRF failure | Django | themed 404 / 403 |
| anything else | — | themed 500, logged at ERROR with traceback |

### 11.3 Logging (`bookshelf/logs.py`)

There is one handler, stdout, with a JSON-lines formatter:
`{"ts","level","logger","msg", …extra}`. `RequestLogMiddleware` logs one
line per request at **INFO**: `method, path, status, duration_ms, ip`. The
query string is left out so that `?q=` searches aren't recorded (FA-L7).

| Level | Events |
|---|---|
| ERROR | unhandled exceptions (traceback), health check failing, backup script failure (in the backup container's own log) |
| WARNING | login failure (`ip` only; **the username is not logged**, because people sometimes type their password into the username field), login lockout, upload rejected (reason), import rejected (reason), CSRF failure |
| INFO | requests, login success, logout, post created/published/unpublished/deleted (id, slug), section created/renamed/deleted (id, moved-post count), import succeeded (post id, warning count) |
| DEBUG | sanitizer removals count, search query timing |

A redaction filter masks any `extra` key matching
`password|secret|token|cookie|session|csrf|authorization` as `***`.
Request bodies and headers are never logged. Gunicorn's access log is off,
since the middleware already logs requests.

---

## 12. Test plan

| Layer | Tool | Scope | Location |
|---|---|---|---|
| Unit | pytest | pure functions: config, slugs, content pipeline (incl. XSS corpus), media processing, importer parsing, tag parsing, contrast, logging redaction | `tests/unit/` |
| Integration | pytest + pytest-django (test client, real SQLite with FTS5) | every route: status codes, auth, CSRF (`Client(enforce_csrf_checks=True)`), DB effects, headers, feed/sitemap XML | `tests/integration/` |
| E2E | pytest-playwright (Chromium) + axe-core 4.14.1 | against `deploy/docker-compose.yml` + `compose.e2e.yml` (real image, Gunicorn, Caddy serving media) | `tests/e2e/` |

Settings for tests come from `tests/conftest.py` (env set before Django
loads: a test secret, an admin password, a tmp data/media dir).
Factories are plain helper functions, not a factory library.

**FR → test mapping** (file › test names)

| FR | Tests |
|---|---|
| FR-1 | `integration/test_public.py` › `test_home_lists_latest_published_10`, `test_home_pagination_and_404`, `test_home_excludes_drafts` |
| FR-2 | `test_public.py` › `test_post_page_renders_fields`, `test_draft_404_for_guest`, `test_unknown_post_404` |
| FR-3 | `test_public.py` › `test_section_page_lists_published`, `test_unknown_section_404` |
| FR-4 | `test_public.py` › `test_tag_page`, `test_tag_without_published_posts_404` |
| FR-5 | `integration/test_sections.py` › `test_nav_reflects_add_rename_reorder_delete`, `test_uncategorized_hidden_when_empty` |
| FR-6 | `integration/test_search.py` › `test_search_finds_published_by_title_body_tag`, `test_search_excludes_drafts`, `test_search_reflects_edit_unpublish_delete`, `test_search_diacritics_insensitive`, `test_search_empty_and_no_results`, `test_search_query_syntax_is_neutralized` |
| FR-7 | `integration/test_feeds.py` › `test_atom_feed_valid_20_latest_no_drafts` |
| FR-8 | `test_feeds.py` › `test_sitemap_contents`, `test_robots_txt` |
| FR-9 | `test_public.py` › `test_post_meta_og_tags`, `test_list_meta_canonical` |
| FR-10 | `e2e/test_guest.py` › `test_theme_toggle_persists`; `unit/test_contrast.py` |
| FR-11 | `integration/test_auth.py` › `test_login_success`, `test_login_wrong_password`, `test_login_unknown_user_same_message` |
| FR-12 | `test_auth.py` › `test_rate_limit_429_after_5_failures_even_with_correct_password`, `test_rate_limit_window_expires`, `test_rate_limit_uses_forwarded_ip_only_when_trusted` |
| FR-13 | `test_auth.py` › `test_session_sliding_expiry`, `test_session_expired_requires_login`, `test_logout_invalidates_session`, `test_logout_requires_post` |
| FR-14 | `test_auth.py` › `test_credential_change_invalidates_sessions` |
| FR-15 | `integration/test_authz_table.py` › `test_every_admin_route_denies_anonymous_get`, `test_every_admin_route_denies_anonymous_post`, `test_public_routes_reject_mutations`; `test_auth.py` › `test_csrf_rejected_on_every_admin_post` |
| FR-16 | `test_sections.py` › `test_create_section`, `test_create_duplicate_rejected` |
| FR-17 | `test_sections.py` › `test_rename_changes_slug_old_404_posts_unaffected` |
| FR-18 | `test_sections.py` › `test_move_up_down` |
| FR-19 | `test_sections.py` › `test_delete_moves_posts_to_uncategorized`, `test_confirm_shows_count`, `test_system_section_cannot_be_deleted_or_renamed` |
| FR-20 | `integration/test_posts.py` › `test_create_draft_defaults`, `test_slug_clash_form_error`; `unit/test_content.py` › `test_editor_roundtrip_fixtures` (R-1); `e2e/test_admin.py` › `test_compose_table_code_image_publish_guest_sees` |
| FR-21 | `test_posts.py` › `test_edit_updates_fields_and_updated_at` |
| FR-22 | `test_posts.py` › `test_publish_sets_published_at_once`, `test_unpublish_hides_and_keeps_date` |
| FR-23 | `test_posts.py` › `test_delete_removes_post_tags_and_unshared_media` |
| FR-24 | `test_posts.py` › `test_admin_list_shows_all_statuses`, `test_admin_can_preview_draft` |
| FR-25 | `unit/test_tags.py` › `test_parse_tags_rules`; `test_posts.py` › `test_tags_reused_case_insensitive_and_pruned` |
| FR-26 | `unit/test_content.py` › `test_xss_corpus_neutralized` (script, `on*`, `javascript:`/`data:` URLs, svg/iframe/style, nested/malformed tags, attribute breakouts), `test_allowlist_preserves_supported_elements`, `test_links_get_rel`, `test_img_src_restricted`, `test_highlight_idempotent`; `unit/test_templates.py` › `test_safe_filter_only_in_post_body` |
| FR-27 | `unit/test_media.py` › `test_rejects_non_jpeg_png_by_signature`, `test_rejects_oversize`, `test_rejects_decompression_bomb`, `test_downscales_to_1600_no_upscale`, `test_strips_exif_and_respects_orientation`; `integration/test_media_upload.py` › `test_upload_201_json`, `test_upload_400_json`; `e2e/test_admin.py` (Caddy serves `/media` with nosniff) |
| FR-28 | `unit/test_importer.py` › `test_front_matter_mapping`, `test_title_from_h1_or_filename`, `test_raw_html_in_markdown_escaped`; `integration/test_import.py` › `test_import_md_creates_draft`; `e2e/test_admin.py` › `test_import_markdown_post` |
| FR-29 | `test_importer.py` › `test_zip_rewrites_image_refs`, `test_zip_missing_image_warning`, `test_zip_limits_and_traversal_rejected` |
| FR-30 | `test_import.py` › `test_slug_clash_suffix` |
| FR-31 | `test_importer.py` › `test_malformed_inputs_rejected` (parametrized: ext, encoding, YAML, types, empty); `test_import.py` › `test_rejected_import_creates_nothing` |
| FR-32 | `test_import.py` › `test_unknown_section_falls_back_with_warning` |
| FR-33 | `integration/test_health.py` › `test_healthz_ok`, `test_healthz_503_when_db_or_media_unavailable` |
| FR-34 | `test_public.py` › `test_themed_404_500_no_traceback` |
| FR-35 | `e2e/test_backup.py` › `test_backup_then_restore_roundtrip` (backup container against a **local** restic repo; R2 upload verified manually after you approve) |

**Non-FR checks**: `integration/test_security_headers.py` (CSP, HSTS,
nosniff, frame, cookie attributes, no `csrftoken` cookie, no cookie for
guests); `unit/test_config.py` (fail fast, collects every error, no
values in messages); `unit/test_logging.py` (redaction, no username on
failure); `e2e/test_a11y.py` (axe on home, post, search, login, editor ×
both themes: no `serious`/`critical` violations); `e2e/test_guest.py` ›
`test_mobile_360_no_horizontal_scroll`.

---

## 13. CI/CD design

**`ci.yml`** (triggers: `push` to any branch, `pull_request`,
`workflow_call`). Budget: **≤ 12 min** wall-clock.

| Job | Runs on | Steps | Typical |
|---|---|---|---|
| `checks` | ubuntu-24.04 | checkout → `astral-sh/setup-uv` (cache on `uv.lock`) → `uv sync --locked` → `ruff check .` → `ruff format --check .` → `mypy` → `pytest tests/unit tests/integration` | ~3 min |
| `e2e` | ubuntu-24.04 (parallel with `checks`) | checkout → buildx `docker build` amd64 (GHA layer cache) → `docker compose -f deploy/docker-compose.yml -f deploy/compose.e2e.yml up -d` → wait for `/healthz` → `uv sync` → `playwright install --with-deps chromium` (cached) → `pytest tests/e2e` → on failure, upload Playwright traces + compose logs as artifacts → `compose down -v` | ~7–8 min |

The job fails fast: `checks` steps stop at the first failure, and there is
a job-level `timeout-minutes: 15`. No secrets are used, and fork PRs are
safe.

**`release.yml`** (trigger: push of tag `v*`):
1. `uses: ./.github/workflows/ci.yml` (the full CI must pass).
2. `publish`: `docker/setup-qemu-action`, `docker/setup-buildx-action`,
   `docker/login-action` with `secrets.DOCKERHUB_USERNAME`/`DOCKERHUB_TOKEN`,
   `docker/metadata-action` (tags `X.Y.Z`, `X.Y`, `latest`), and
   `docker/build-push-action` with `platforms: linux/amd64,linux/arm64`,
   GHA cache, and OCI labels (source, revision, version). No time budget.

**Dockerfile**:
- Stage `editor`: `node:26-slim`, `npm ci`, `npm run build`.
- Stage `runtime`: `python:3.14-slim` with the `uv` binary copied from
  `ghcr.io/astral-sh/uv:0.11`. Runs `uv sync --locked --no-dev`, copies
  the app and the `editor.js` built in the previous stage, and runs
  `collectstatic` with throwaway build-only env values that are not
  persisted.
- Runs as non-root `app` (uid 10001), with `VOLUME /data /media` and
  `EXPOSE 8000`.
- `HEALTHCHECK` calls `/healthz` via a `python -c urllib` one-liner.
- `CMD ["gunicorn", "-c", "gunicorn.conf.py", "bookshelf.wsgi"]`.

**Deploy kit** (`deploy/`):
- **Compose services**:
  - `app`: image `${BOOKSHELF_IMAGE}`, `env_file .env`, volumes `data:/data` and `media:/media`, `restart: unless-stopped`, health check.
  - `caddy`: `caddy:2.11`, ports 80/443, `Caddyfile`, `caddy_data` volume, `media:/srv/media:ro`, depends on a healthy `app`.
  - `backup`: built from `deploy/backup/`, `data:/source/data` (**read-write**, see CR-1), `media:/source/media:ro`, a local `backups:/backups` volume, busybox `crond` on `BACKUP_SCHEDULE`. Mounted under `/source` (a path absent from the backup image) so this container can never seed the shared volumes with its own files or ownership. It starts after `app` is healthy.
- **`backup.sh`** runs these steps, logging each one and exiting non-zero on any failure:
  1. As uid 10001 (`su app`): `sqlite3 /source/data/db.sqlite3 ".backup /tmp/snap/db.sqlite3"` (online backup API), then `PRAGMA integrity_check` on the copy.
  2. `restic backup /tmp/snap /media` to `/backups/restic` (local) and to `$RESTIC_R2_REPOSITORY`.
  3. `restic forget --keep-daily 14 --prune` on both.
- **`restore.sh`** restores a snapshot ID (default `latest`) into the volumes while the app is stopped.

**Rollback**: in `deploy/.env`, set `BOOKSHELF_IMAGE` to the previous tag,
then `docker compose up -d`. Migrations are additive within a minor
version (§2), so the old code still works. If a release notes a
destructive migration, restore the pre-upgrade backup instead (the runbook
says to run `backup.sh` by hand before every upgrade).

**Secrets**: GitHub (`DOCKERHUB_*`) and `deploy/.env` on the VPS (mode 600).
None are in the repo. `.env.example` files hold placeholders only.

---

## 13a. Change log (Phase 4)

**CR-1, approved by the owner 2026-11-30 ("follow your recommendations").**
*Problem:* the e2e backup test failed with `unable to open database file`.
A WAL-mode SQLite database can't be read through a read-only mount,
because the reader must create the `-shm` file next to it.
*Change:* the backup container mounts `data` read-write and runs `sqlite3`
as uid 10001 (the app's user), so any `-shm`/`-wal` it creates stay usable
by the app. Media stays read-only. *Rejected:* an app-side scheduled
snapshot (adds a scheduler to the app), and dropping WAL (reverses ADR-7).
*Accepted risk:* the backup container could in principle write the DB;
its script only reads through the SQLite backup API.

**CI triggers (owner-approved, same date).** `ci.yml` runs on branch
pushes and pull requests only. A `v*` tag runs CI once, through
`release.yml` (`workflow_call`).

## 14. Q&A log

| Q | Topic | Answer |
|---|---|---|
| Q3.1 | Code layout | **A** — `bookshelf/` project + single `blog/` app with modules |
| Q3.2 | Slugs | **A** — Django `slugify` + replacement table + ID fallback |
| Q3.3 | Test tooling | **B** — pytest, pytest-django, pytest-playwright, axe-core |
| Q3.4 | Lint/format/types | **A** — ruff + mypy strict + django-stubs; no JS linter |
| Q3.5 | Commits | **A** — `feat/build-app`, one local commit per plan step, no push without approval |
| Q3.6 | CI budget / e2e | **B** — e2e against the built image (compose), ≤ 12 min |
| Q3.7 | Editor UX | Recommendation — paste/drop + button, unsaved warning, no autosave, required alt (+decorative), Preview in new tab |

## 15. Flagged assumptions

- **FA-L1**: Trailing-slash URLs (`/posts/<slug>/`). The forms without a
  slash 301-redirect.
- **FA-L2**: A successful login clears that IP's failed-attempt counter.
- **FA-L3**: Raw HTML inside imported Markdown is escaped (shown as text),
  not passed through the sanitizer.
- **FA-L4**: `rel="noopener noreferrer"` is added to **all** links, not
  only external ones. It is harmless for internal links and simpler.
- **FA-L5**: Orphaned uploads (images uploaded in the editor but never
  saved into a post) are pruned opportunistically on every post save or
  delete once they are older than 24 h, with no scheduler.
  `manage.py prune_media` runs the same cleanup by hand.
- **FA-L6**: A brief dark flash on first paint for light-mode visitors,
  accepted to keep the CSP free of inline scripts.
- **FA-L7**: Request logs leave out query strings (search terms stay
  private).
- **FA-L8**: `restic` is 0.20.0 (the HLD table said 0.18.x; 0.20.0 is the
  current release) and Node is 26 LTS. These are version-only updates to
  the HLD stack.
- **FA-L9**: The HLD's PBKDF2 "hash at startup" is kept, with
  `django.contrib.auth.hashers` used **without** installing
  `django.contrib.auth`.
- **FA-L10**: Admin pages need JavaScript (the editor). A `<noscript>`
  notice says so. Guest pages don't need it.
