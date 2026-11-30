# Bookshelf — High-Level Design (Phase 2)

> Status: **APPROVED by the owner (Phase 2 gate, 2026-11-30).**
> Input: `docs/01-requirements.md` (approved 2026-11-30).
> All question batches answered.

---

## 1. What shapes the architecture

These come from the approved requirements and limit what makes sense:

- **One admin, < 1,000 visitors/day, < 1,000 posts, one small VPS**
  (Q1.7, FA-3, NFR-8). Nothing needs horizontal scaling, queues or caches.
- **Guest pages must be SEO-friendly, light and free of third-party
  resources** (FR-8, FR-9, NFR-1, NFR-3, NFR-9). That favours HTML rendered
  on the server, not a client-rendered app.
- **Content changes show up immediately, with no rebuild** (FR-5, FR-21).
- **Rich editing in the browser** (FR-20) needs a JS editor component on
  the **admin side only**.
- **Security is built in**: server-side sessions, CSRF, sanitize on save,
  strict CSP (NFR-2, NFR-3).
- **Python ≥ 3.13 is binding** (Q1.1 A).
- **Repo facts**: GitHub remote (`origin` → `github.com/sondn98/bookshelf`),
  Apache-2.0 `LICENSE`, `uv` available locally, **no Node.js installed**
  locally, Docker available.

---

## 2. Candidate architectures

### Candidate 1 — Server-rendered monolith (recommended)

One Python web app renders every page as HTML from templates. The same app
serves the admin pages, with one JS "island" for the WYSIWYG editor and a
few lines of JS for the theme switch. It uses SQLite (with FTS5 for search)
and a media directory on disk, runs as one container behind Caddy, and
needs no separate frontend build for guest pages.

| Aspect | Assessment |
|---|---|
| Complexity | **Lowest.** One codebase, one process, one deployable. |
| Hosting cost | One small VPS, $4–6/month (NFR-8). |
| Operational burden | One container + Caddy. Backups = 1 DB file + 1 dir. |
| Fit | All FRs fit naturally. SEO, feed, sitemap and no-JS reading (FR-10) are free. Content shows up immediately (FR-5). Strict CSP is easy. |
| OIDC later | Add one login route + callback that creates the same session as password login. The session-based guard doesn't change. |
| Weak spots | The editor island still needs a vendored JS bundle. Admin interactions are full-page form posts, which is fine for one admin. |

### Candidate 2 — SPA + JSON API

A Python JSON API (FastAPI) plus a separate SPA (React/Svelte) for both
reader and admin.

| Aspect | Assessment |
|---|---|
| Complexity | **High.** Two codebases, a Node build toolchain, an API contract, client routing. |
| Hosting cost | The same VPS, plus static asset hosting. |
| Operational burden | Two artifacts to build and version together. |
| Fit | **Poor for guest pages.** SEO/OG (FR-9) and no-JS reading need SSR or prerendering, which adds a Node runtime on the server. CSRF/session handling for an SPA is more delicate. |
| OIDC later | Fine (standard SPA + API OIDC flow), but token handling adds surface. |
| Weak spots | Much more code for the same features. Goes against "simplicity first". |

### Candidate 3 — Static site generator + small admin app

A small Python admin app writes to SQLite. On every save, a generator
re-renders the whole public site to static HTML, which Caddy serves.

| Aspect | Assessment |
|---|---|
| Complexity | **Medium.** Two rendering paths: the admin app and the generator. Rebuild triggering and atomic swaps. |
| Hosting cost | The same VPS. Guest pages could even go on a free static host, but then admin and storage live elsewhere. |
| Operational burden | Rebuild failures must be detected. Static output and DB can drift apart. |
| Fit | Guest pages are very fast. **Search (FR-6) needs either an API on the server anyway or a client-side JS index** (an extra JS dependency, and NFR-1 asks for minimal JS). Draft preview (FR-24) needs the dynamic path. "Immediate" turns into "after the rebuild". |
| OIDC later | Only the admin app is affected. Fine. |
| Weak spots | Two ways of rendering the same post. Search and preview pull most of a dynamic app back in. At this scale, Candidate 1 is already fast enough (NFR-1). |

**Recommendation: Candidate 1.** It is the simplest option that meets every
FR, and at this traffic level, server rendering is well within the NFR-1
latency target. (The owner decides in Q2.1.)

---

## 3. Question batch 1 — core stack

### Q2.1 — Architecture style

Which candidate from §2?

Options:
- **A — Server-rendered monolith** (Candidate 1). Tradeoff: least code and
  ops. The admin UI is classic forms plus one editor island.
- **B — SPA + JSON API** (Candidate 2). Tradeoff: an app-like admin, but two
  codebases, a Node toolchain and SSR needed for SEO.
- **C — Static generator + admin app** (Candidate 3). Tradeoff: the fastest
  guest pages, but search and preview pull a dynamic server back in anyway.

Recommendation: **A**, because it meets every FR with the fewest moving
parts. (The owner decides.)

**Answer:** A

### Q2.2 — Web framework (assuming Q2.1 A)

Options:
- **A — Django** (current LTS, pinned in the LLD). It includes server-side
  sessions, CSRF middleware, an ORM with migrations, forms with validation,
  templates, security headers, and the **sitemap and syndication (Atom)
  frameworks** that FR-7 and FR-8 need. Tradeoff: heavier and opinionated,
  and its user model must be adapted to env-var credentials (a small custom
  auth backend, which is also the OIDC seam).
- **B — FastAPI + Jinja2 + SQLAlchemy/Alembic.** Tradeoff: light and
  explicit, but sessions, CSRF, form validation, feed and sitemap are each
  added or written by hand. That means more security-critical code that is
  ours to get right.
- **C — Flask + extensions** (Flask-WTF for CSRF, Flask-SQLAlchemy,
  Flask-Migrate). Tradeoff: in the middle; several third-party extensions to
  pin and keep compatible.

Recommendation: **A**, because most of the security-critical plumbing
(sessions, CSRF, escaping, migrations) is built in and well-tested, rather
than something we assemble ourselves. (The owner decides.)

**Answer:** A

### Q2.3 — Admin UI approach (assuming Django)

The brief says the app "ships with an admin UI".

Options:
- **A — Custom admin pages** (our own templates and views under `/admin/`,
  in the same dark/light theme). Tradeoff: exactly the screens FR-16–FR-32
  need, styled to match, and full control of the editor and import flows.
  More templates to write.
- **B — Django's built-in admin, customized** (editor widget, import action,
  delete-section override). Tradeoff: less to write for the plain lists, but
  FR-19 (move to Uncategorized), import with a warnings screen, and draft
  preview all mean fighting its conventions. Its look doesn't match the
  theme, and it brings Django's user/permission tables, which we don't use.

Recommendation: **A**. The admin needs few screens but specific flows, and
the built-in admin's conveniences don't cover them. (The owner decides.)

**Answer:** A

### Q2.4 — WYSIWYG editor component

The editor must do basic tables, code blocks with language, images with alt
text and links (FR-20). It must also be **self-hosted** (no third-party
origins, NFR-3/NFR-9), and its license must fit this **Apache-2.0** repo.

Options:
- **A — TipTap (ProseMirror), MIT.** It has table, code-block, image and
  link extensions. Tradeoff: the best fit and editing experience, and the
  output is easy to pin to our allow-list. **It needs a Node build step**
  (npm + esbuild) to produce one vendored bundle. Node isn't installed
  locally, so we'd add it to the dev toolchain and CI (not to the runtime
  image).
- **B — Quill 2, BSD-3.** Ships a prebuilt single file, so no build step.
  Tradeoff: no Node needed, but the built-in table support is limited
  (third-party table modules vary in quality), and the code-block language
  picker needs custom work.
- **C — TinyMCE (self-hosted), GPLv2+** (or a paid commercial license).
  Prebuilt, with excellent built-in `table` and `codesample` plugins.
  Tradeoff: the most complete without a build step, but **vendoring GPL code
  into an Apache-2.0 repo is a license conflict** unless you change the
  repo's license or buy a commercial one.

Recommendation: **A**. Node is only a dev/CI dependency that produces one
committed or built JS file, and it is the only option that is both capable
and cleanly licensed. **B** is the fallback if you want no Node at all.
(The owner decides.)

**Answer:** A

### Q2.5 — Content pipeline libraries

Three library choices that go together. Each is named so you can veto it.

1. **HTML sanitizer** (FR-26):
   - **A — `nh3`** (Python bindings to the Rust `ammonia` sanitizer;
     maintained and fast).
   - **B — `bleach`** (deprecated since 2023, so not suggested).
2. **Markdown → HTML for import** (FR-28):
   - **A — `markdown-it-py`** + its GFM table/strikethrough plugins
     (CommonMark-compliant).
   - **B — `Python-Markdown`** (older, extension-based, not strictly
     CommonMark).
3. **Syntax highlighting** (FR-20 code blocks):
   - **A — server-side with Pygments, at save time.** It stores highlighted
     HTML (`<span class>` tokens, allow-listed). Tradeoff: **zero JS on guest
     pages** and CSP-friendly, but re-highlighting after a theme/style change
     means re-saving. Colours come from CSS classes, so a theme change needs
     only CSS.
   - **B — client-side with highlight.js.** Tradeoff: simpler storage, but it
     adds JS to every guest page with code.

Recommendation: **1A, 2A, 3A**, because they are maintained, standards-based
and keep guest pages free of JS. (The owner decides.)

**Answer:** Follow your recommendation

### Q2.6 — Frontend styling & interactivity (guest + admin pages)

Options:
- **A — Hand-written CSS** (one stylesheet, CSS custom properties for the two
  themes) **+ a little vanilla JS** (theme switch, editor bootstrap,
  confirmation dialogs). Tradeoff: tiny and dependency-free, and the theme
  tokens map 1:1 to the LLD. Every style is written by us.
- **B — A + HTMX** for admin interactions (e.g. inline tag entry, live slug
  preview) without full reloads. Tradeoff: nicer admin UX, one more vendored
  library and a few more patterns to test.
- **C — A utility CSS framework (Tailwind)**. Tradeoff: fast styling, but it
  adds a CSS build step and long class lists. That's overkill for a
  content-first, mostly typographic site.

Recommendation: **A**, because a typographic blog needs a few hundred lines
of CSS, and one admin can live with full-page form posts. (The owner
decides.)

**Answer:** Follow your recommendation

### Q2.7 — Deployment model and CI platform

Options:
- **A — Docker image built in GitHub Actions, pushed to GitHub Container
  Registry (GHCR); the VPS runs `docker compose` (app + Caddy).** CD logs in
  over SSH, pulls the new image tag, runs migrations and restarts.
  Tradeoff: repeatable deploys, rollback = previous image tag, free for a
  personal repo. Needs an SSH deploy key stored as a GitHub secret.
- **B — Same image and CI, but deploys are manual** (you run one documented
  `make deploy` / script on the VPS). Tradeoff: no deploy credentials in
  GitHub, and you deploy by hand.
- **C — No containers: `uv` + systemd + Caddy on the host**, deployed with
  `git pull`. Tradeoff: no Docker on the VPS, but the environment is less
  reproducible and rollback is harder.

Recommendation: **A**, because CI is already on GitHub and image tags give a
clean rollback. **B** is fine if you'd rather not give GitHub SSH access to
the VPS. (The owner decides.)

**Answer:** A - just build the image and publish to dockerhub. No deploy

---

### What batch 1 implies

- **A server-rendered Django monolith** with **custom admin pages** under
  `/admin/`. Django's built-in admin app is not installed.
- **TipTap editor**: Node.js becomes a **build-time-only** dependency for
  one admin JS bundle. It is not in the runtime image, and guest pages
  don't load it.
- **`nh3` sanitizer, `markdown-it-py` for import, Pygments server-side
  highlighting at save time.** Guest pages ship **no JS** except the theme
  switch.
- **Hand-written CSS + vanilla JS**, no HTMX, no CSS framework.
- **CI builds a Docker image and publishes it to Docker Hub. No automated
  deploy** (Q2.7). The "CD" in Phase 6 is therefore limited to publishing
  the image. How the image reaches the VPS is asked in Q2.8.

---

## 4. Question batch 2 — operations

### Q2.8 — Running the published image (follow-up to Q2.7)

CI stops at Docker Hub. What does the repo provide for actually running
it on the VPS?

Options:
- **A — A runtime kit, run by you**: a `deploy/` folder with
  `docker-compose.yml` (app + Caddy for HTTPS, Q1.20 A), a `Caddyfile`, an
  `.env.example`, and a runbook (first install, upgrade = pull the new tag +
  migrate + restart, rollback = previous tag, backup/restore). Nothing in
  GitHub can reach your server. Tradeoff: repeatable manual deploys, about a
  page of docs and two config files.
- **B — The image only**, plus a short README section on the env vars and
  volumes it needs. You assemble the server setup yourself. Tradeoff: least
  for me to build, but HTTPS, backups (FR-35) and the health check aren't
  set up or tested as a whole.

Also: is the **VPS provider** already chosen? Should it be named in the docs
(e.g. Hetzner, DigitalOcean, Vultr), or left generic ("any Linux VPS with
Docker")?

Recommendation: **A**, with docs that don't depend on a provider, because
FR-35 and Q1.20 A (Caddy + backups) still need to be delivered and
verifiable somewhere. (The owner decides.)

**Answer:** A

### Q2.9 — Docker Hub publishing details

Options for **when** CI publishes:
- **A — Every push to `master`** → tags `latest` and `sha-<short>`, and git
  tags `v*` → also `X.Y.Z`. Tradeoff: always current, with a lot of tags.
- **B — Only on git tags `v*`** → `X.Y.Z` + `latest`. Pushes and PRs still
  build the image (and fail on errors) but don't push it. Tradeoff: an
  explicit release step, and a clean tag list.

Also please confirm:
1. **Image name**, e.g. `<your-dockerhub-user>/bookshelf`.
2. **Visibility**: public or private (a free Docker Hub account gets one
   private repository).
3. **Architectures**: `linux/amd64` only, or also `linux/arm64` (e.g. for an
   ARM VPS or a Mac). arm64 roughly doubles build time.
4. **Credentials**: CI uses `DOCKERHUB_USERNAME` + `DOCKERHUB_TOKEN` (a
   Docker Hub access token with write scope only) stored as **GitHub
   repository secrets**, which you create. I never handle the token.

Recommendation: **B**, public, amd64 only (add arm64 if your VPS is ARM).
(The owner decides.)

**Answer:** B - both arm64 and amd64 is supported

### Q2.10 — Off-site backups: provider and tool (FR-35, Q1.20 Y)

Options:
- **A — `restic` to Backblaze B2.** Encrypted, deduplicated snapshots with
  retention built in (`forget --keep-daily 14`), and restore is one command.
  B2 is about $6/TB/month, so cents for a blog. Tradeoff: one more tool and
  a repository password to keep safe, but encryption and retention come
  without any custom code.
- **B — `restic` to Cloudflare R2.** The same tool. R2 has no egress fees
  and a free tier of 10 GB. Tradeoff: about the same as A, and you need a
  Cloudflare account.
- **C — A plain script** (`sqlite3 .backup` + `tar` + `rclone copy`) to any
  S3-compatible store. Tradeoff: no new backup format, but no encryption
  unless added, and retention is pruned by our own code.

In every option the backup runs as a **separate container/cron job in the
runtime kit** (if Q2.8 A), not inside the web app. The provider account,
bucket and keys are created by **you**. I document the steps; nothing is
created without your approval (Operating Rule 6).

Recommendation: **A or B**, whichever account you'd rather have. I lean
**B** for the free tier. (The owner decides.)

**Answer:** Follow your recommendation

### Q2.11 — Observability level

Options:
- **A — Structured logs only**: JSON lines to stdout (request line, status,
  duration, errors with stack traces, auth events such as failed logins and
  lockouts), with Docker's log rotation. Plus `/healthz` (FR-33).
  Tradeoff: enough to debug a one-person site, and no extra services.
- **B — A + a Prometheus `/metrics` endpoint** (request counts, latency).
  Tradeoff: needs a Prometheus server you don't have, and adds a dependency
  and an endpoint to protect.
- **C — A + an external uptime check** (a free service pings `/healthz` and
  emails you). Tradeoff: you hear about outages; it is a third-party account
  you set up, with no code from us.

Recommendation: **A**, with C as an optional runbook note. (The owner
decides.)

**Answer:** A

### Q2.12 — Process model, state and file serving

With SQLite and a single container, where do sessions and rate-limit
counters live, and who serves static and media files?

Options:
- **A — Self-contained app**: Gunicorn with a few sync workers; SQLite in WAL
  mode; **sessions in the DB** (Django's DB session backend); **login
  rate-limit counters in the DB** (correct across workers and restarts);
  static files served by **WhiteNoise** from inside the app; **media served
  by Caddy** directly from the shared volume with `nosniff` and long cache
  headers. Tradeoff: no extra services, and state survives restarts. Media
  needs Caddy (it's in the runtime kit).
- **B — A, but the app also serves media** (a Django view streaming the
  files). Tradeoff: the image works with no reverse proxy at all, but each
  image request ties up a Python worker.
- **C — In-memory rate limiting / sessions.** Tradeoff: simpler, but
  **wrong with several workers** (each has its own counters, so the limit
  becomes 5 × workers) and resets on restart. Not suggested.

Recommendation: **A**. If you choose Q2.8 B (image only), I'd switch to
**B** so the image stands alone. (The owner decides.)

**Answer:** A

### Q2.13 — Editor bundle build and image processing

1. **Where the TipTap bundle is built** (Node is build-time only):
   - **A — In a multi-stage Dockerfile and in CI.** A `node` stage runs
     `npm ci && esbuild`, and only the output `.js` file is copied into the
     Python image. For local dev, you install Node (or run the build in
     Docker). Tradeoff: nothing generated is committed, and the build is
     reproducible from `package-lock.json`.
   - **B — Built locally and committed** (`static/admin/editor.js`).
     Tradeoff: no Node in CI or Docker, but a generated, minified file goes
     into git and can drift from its sources.
2. **Image processing library** for FR-27 (downscale, re-encode, strip
   EXIF): **Pillow**, the standard choice (any objection?).

Recommendation: **1A**, and Pillow. (The owner decides.)

**Answer:** Follow your recommendation

---
### What batch 2 implies

- **A runtime kit in `deploy/`** (Q2.8 A): `docker-compose.yml` (app,
  Caddy, backup job), `Caddyfile`, `.env.example` and a runbook. You run it
  by hand. The docs work for any Linux VPS with Docker (FA-H1).
- **Docker Hub on release tags only** (Q2.9 B): a `v*` git tag publishes
  `X.Y.Z` + `latest`. Pushes and PRs build without publishing. The image is
  multi-arch: **`linux/amd64` + `linux/arm64`**. Image name and visibility
  were not given; see FA-H2.
- **Off-site backups with `restic` to Cloudflare R2** (Q2.10, my
  recommendation, leaning B). You create the R2 bucket and keys.
- **Observability = structured JSON logs + `/healthz`** (Q2.11 A).
- **Self-contained app state** (Q2.12 A): Gunicorn sync workers, SQLite WAL,
  DB-backed sessions and login-attempt counters, WhiteNoise for static,
  **Caddy for media**.
- **The TipTap bundle is built in a Node stage of the multi-stage
  Dockerfile and in CI. Pillow does the image processing** (Q2.13).

---

## 5. Context diagram

```mermaid
flowchart LR
    guest([Guest reader<br/>browser / feed reader])
    admin([Admin<br/>browser])
    crawler([Search engines &<br/>link-preview bots])
    owner([Owner, operator<br/>SSH to VPS])
    subgraph vps[Linux VPS]
        bs[Bookshelf<br/>Caddy + Django app]
    end
    r2[(Cloudflare R2<br/>off-site backups)]
    le[Let's Encrypt]
    gh[GitHub<br/>repo + Actions]
    dh[(Docker Hub<br/>image registry)]

    guest -- HTTPS pages, feed, search --> bs
    crawler -- HTTPS sitemap, OG meta --> bs
    admin -- HTTPS login, compose, import --> bs
    bs -- ACME certs --> le
    bs -- nightly encrypted snapshots --> r2
    gh -- on v* tag: build & push multi-arch image --> dh
    owner -- docker compose pull/up --> bs
    bs -. pulls image .-> dh
```

Nothing in GitHub or Docker Hub reaches into the VPS. Deploying is always a
pull that the owner starts (Q2.7).

---

## 6. Component diagram & responsibilities

```mermaid
flowchart TB
    subgraph compose[docker compose on VPS]
        caddy[Caddy<br/>TLS, reverse proxy,<br/>serves /media]
        subgraph app[app container: Gunicorn + Django]
            mw[Security middleware<br/>CSP, HSTS, CSRF, sessions]
            guard[Admin guard<br/>default-deny /admin/*]
            auth[Auth seam<br/>env-credential backend,<br/>login rate limiter]
            pub[Public site<br/>home, post, section, tag,<br/>search, feed, sitemap, robots]
            adm[Admin UI<br/>sections, posts, editor,<br/>uploads, import]
            content[Content pipeline<br/>Markdown→HTML, highlight,<br/>sanitize]
            media[Media service<br/>validate, downscale,<br/>strip EXIF, store, cleanup]
            search[Search index<br/>SQLite FTS5]
            static[WhiteNoise<br/>static assets incl.<br/>editor bundle, theme CSS/JS]
        end
        backup[Backup job<br/>SQLite online backup<br/>+ restic]
        db[(SQLite DB<br/>volume: data)]
        files[(Media files<br/>volume: media)]
    end
    caddy --> mw
    mw --> guard --> adm
    mw --> pub
    guard --> auth
    adm --> content
    adm --> media
    adm --> search
    pub --> search
    pub --> db
    adm --> db
    auth --> db
    media --> files
    caddy -- read-only --> files
    backup -- read-only --> db
    backup -- read-only --> files
```

**Caddy (reverse proxy).** Terminates TLS with automatically renewed Let's
Encrypt certificates and redirects HTTP to HTTPS. It serves `/media/*`
straight from the media volume (read-only) with `nosniff` and long-lived
cache headers. Everything else goes to the app. It is the only container
with published ports (80/443).

**Security middleware (Django).** Runs on every request. It handles DB
session loading, CSRF verification on every unsafe method, and the
security headers: strict CSP, HSTS, `X-Content-Type-Options`,
`frame-ancestors 'none'` and `Referrer-Policy`. It is mostly Django's
built-in middleware, plus a small CSP header setter. Satisfies NFR-2 and
NFR-3.

**Admin guard.** A single middleware that **denies by default** every path
under `/admin/` unless the session holds the Admin identity. The only
exceptions are an explicit allow-list (the login page). Unauthenticated
page requests are redirected to login, and mutating requests get 403. Route
handlers never perform their own role checks, so adding a route can't
forget one (FR-15).

**Auth seam.** The **only** code that knows how an admin is identified. A
Django authentication backend compares the submitted username and password
with `ADMIN_USERNAME`/`ADMIN_PASSWORD`. At startup the password is hashed
in memory, and the comparison is constant-time. On success it stores a
session identity (`admin`) and a **credential fingerprint** (an HMAC of the
env credentials). Any session whose fingerprint no longer matches is
rejected, which gives FR-14. Login attempts are counted per IP in a DB
table, giving FR-12. OIDC would add a second entry point here that
produces the same session identity. Satisfies FR-11 to FR-14.

**Public site.** Server-rendered guest pages built on one **"published"
query predicate** (status = published), which every guest listing, the
post page, the feed, the sitemap and search all use. Navigation is built
from the `Section` table on every request (FR-5). It uses Django's
syndication framework for the Atom feed and its sitemap framework for
`sitemap.xml`. Satisfies FR-1 to FR-10 and FR-34.

**Admin UI.** Custom server-rendered views and forms under `/admin/`: the
dashboard, the section list/form/delete-confirm, the post list/editor and
the import form with its results. The editor page hosts the TipTap bundle,
which posts the HTML body back in a normal form submit with the CSRF token.
Satisfies FR-16 to FR-25.

**Content pipeline.** Pure functions with no request or DB access:
`markdown_to_html` (markdown-it-py + GFM tables/strikethrough),
`highlight_code_blocks` (Pygments, by the block's declared language, CSS
classes only), and `sanitize` (nh3 with the allow-list). Every body, from
the editor or from import, goes through `highlight → sanitize` **before it
is saved**. Rendering then outputs the stored HTML as is. Satisfies FR-26
and FR-28.

**Media service.** Validates uploads by file signature (JPEG/PNG only) and
size (≤ 10 MB), guards against decompression bombs (pixel limit), and
downscales to ≤ 1600 px on the long edge. It re-encodes the image (which
drops EXIF/metadata), stores it under a random generated name in the media
volume, and records it in a `Media` table. Deleting a post removes media
that no other post references. Satisfies FR-27 and part of FR-23.

**Importer.** Orchestrates FR-28 to FR-32. It validates the upload type,
reads a `.md` or a hardened `.zip` (entry count, total and uncompressed
size limits, no absolute or `..` paths), parses YAML front matter with a
safe loader, maps the fields, sends images through the media service,
rewrites the image references, calls the content pipeline, resolves slug
clashes and section fallback, and returns warnings. It runs in **one DB
transaction**, so a failure creates nothing.

**Search index.** An SQLite FTS5 table over title, summary, body text
(HTML stripped) and tag names, keyed by post ID. It is updated in the same
transaction as every post save or delete, and only published posts are
indexed. Exposed as one `search(query, page)` function. Satisfies FR-6.

**WhiteNoise (static).** Serves the theme CSS, `theme.js` (the
light/dark switch, FR-10), the Pygments CSS and the built editor bundle,
with hashed filenames and far-future caching.

**Backup job.** A separate compose service on a schedule (nightly). It
takes a consistent snapshot with the **SQLite online-backup API**, then
uses `restic` to snapshot that file plus the media directory into a local
repository and into R2, and prunes with `--keep-daily 14`. Restore steps
are in the runbook. Satisfies FR-35.

**Health check.** `/healthz` runs `SELECT 1` and a write probe on the media
directory, and returns 200 or 503 with no details. Docker's `HEALTHCHECK`
and the compose `depends_on` use it. Satisfies FR-33.

---

## 7. Key flows

### 7.1 Guest reads a post

```mermaid
sequenceDiagram
    actor G as Guest
    participant C as Caddy
    participant D as Django (public site)
    participant DB as SQLite
    G->>C: GET /posts/my-trip
    C->>D: proxy
    D->>DB: SELECT post WHERE slug=? AND status='published'
    alt found
        DB-->>D: post (+ section, tags)
        D->>DB: SELECT sections ORDER BY position (nav)
        D-->>C: 200 HTML (stored sanitized body, OG meta)
    else draft or missing (and not an admin session)
        D-->>C: 404 themed page
    end
    C-->>G: response
    G->>C: GET /media/ab12….jpg
    C-->>G: file from media volume (nosniff, cached)
```

### 7.2 Admin logs in

```mermaid
sequenceDiagram
    actor A as Admin
    participant D as Django
    participant AS as Auth seam
    participant DB as SQLite
    A->>D: GET /admin/login
    D-->>A: form + CSRF token
    A->>D: POST /admin/login (username, password, csrf)
    D->>D: verify CSRF
    D->>AS: authenticate(ip, username, password)
    AS->>DB: count failed attempts for ip in last 15 min
    alt ≥ 5 failures
        AS-->>D: locked
        D-->>A: 429 "Too many attempts"
    else
        AS->>AS: constant-time compare vs env credentials
        alt valid
            AS->>DB: create session (identity=admin, cred fingerprint), rotate session id
            D-->>A: 302 /admin/ + Set-Cookie (HttpOnly, Secure, SameSite=Lax)
        else invalid
            AS->>DB: record failed attempt (ip, time)
            D-->>A: 200 form, "Invalid username or password"
        end
    end
```

### 7.3 Admin composes and publishes a post

```mermaid
sequenceDiagram
    actor A as Admin
    participant E as TipTap (browser)
    participant D as Django (admin UI)
    participant M as Media service
    participant P as Content pipeline
    participant DB as SQLite (+FTS5)
    A->>D: GET /admin/posts/new
    D-->>A: editor page (guard passed)
    A->>E: write text, insert table, insert image
    E->>D: POST /admin/media (file, csrf)
    D->>M: validate signature/size → downscale → strip EXIF → store
    M->>DB: INSERT media
    D-->>E: {url: /media/<name>}
    A->>D: POST /admin/posts (title, section, tags, body html, csrf) [Save draft]
    D->>P: highlight → sanitize(body)
    D->>DB: INSERT post (draft), tags, media links (one transaction)
    D-->>A: 302 editor (saved)
    A->>D: POST /admin/posts/<id>/publish (csrf)
    D->>DB: UPDATE status=published, published_at (if first), index in FTS5
    D-->>A: 302 post list
    Note over DB: Guest pages, feed, sitemap and search now include it (one shared predicate)
```

### 7.4 Admin imports Markdown

```mermaid
sequenceDiagram
    actor A as Admin
    participant D as Django (admin UI)
    participant I as Importer
    participant M as Media service
    participant P as Content pipeline
    participant DB as SQLite
    A->>D: POST /admin/import (file .md or .zip, csrf)
    D->>I: import(file)
    I->>I: check type, zip limits, paths; split front matter; YAML safe_load; validate fields
    alt malformed
        I-->>D: ImportError(reason)
        D-->>A: form with error (nothing created)
    else ok
        I->>DB: BEGIN
        loop each relative image ref found in zip
            I->>M: process image → /media/<name>
        end
        I->>P: markdown_to_html → highlight → sanitize
        I->>DB: resolve section (unknown → Uncategorized + warning), slug clash → suffix + warning
        I->>DB: INSERT post (status from front matter, default draft), tags; COMMIT
        I-->>D: post id + warnings (missing images, section fallback, slug changed)
        D-->>A: 302 editor with warnings banner
    end
```

### 7.5 Admin removes a section

```mermaid
sequenceDiagram
    actor A as Admin
    participant D as Django (admin UI)
    participant DB as SQLite
    A->>D: GET /admin/sections/<id>/delete
    alt section is Uncategorized
        D-->>A: 403 / not offered
    else
        D->>DB: COUNT posts in section
        D-->>A: confirm page "N posts will be moved to Uncategorized"
        A->>D: POST /admin/sections/<id>/delete (csrf)
        D->>DB: BEGIN; UPDATE posts SET section=Uncategorized; DELETE section; COMMIT
        D-->>A: 302 section list
    end
    Note over D: Next page load builds nav from the Section table, so the section is gone (FR-5)
```

---

## 8. Tech stack

Versions are the latest releases as of 2026-11-30 (checked on PyPI/npm).
The LLD pins exact versions in `uv.lock` / `package-lock.json`.

| Concern | Choice | Version | Why | Alternative rejected |
|---|---|---|---|---|
| Language/runtime | Python | 3.14 in image & CI; `requires-python >=3.13` (FA-H3) | Binding (Q1.1); matches local env | — |
| Package manager | uv | 0.11.x | Already used; lockfile | pip/poetry |
| Web framework | Django | 6.1.x (→ 6.2 LTS when released, FA-H4) | Sessions, CSRF, ORM+migrations, forms, feeds, sitemaps built in (Q2.2) | FastAPI, Flask |
| Templates | Django templates | (Django) | Auto-escaping by default | Jinja2 |
| DB | SQLite (WAL) + FTS5 | bundled with Python | Single box, < 1k posts (Q1.7) | Postgres |
| Migrations | Django migrations | (Django) | Built in; FTS5 table via `RunSQL` | Alembic |
| HTML sanitizer | nh3 | 0.3.x | Maintained Rust ammonia bindings (Q2.5) | bleach (deprecated) |
| Markdown import | markdown-it-py + mdit-py-plugins | 4.x / 0.7.x | CommonMark + GFM tables (Q2.5) | Python-Markdown |
| Front matter | PyYAML (`safe_load`) | 6.0.x | Splitting front matter by hand is ~10 lines, so no extra wrapper package | python-frontmatter |
| Highlighting | Pygments (server-side, at save) | 2.21.x | No JS on guest pages (Q2.5) | highlight.js |
| Images | Pillow | 13.x | Downscale, re-encode, strip EXIF (Q2.13) | — |
| WSGI server | Gunicorn (sync workers) | 27.x | Simple, robust (Q2.12) | uvicorn/ASGI (not needed) |
| Static files | WhiteNoise | 6.12.x | Static assets served from the image (Q2.12) | Caddy for static |
| Editor | TipTap (ProseMirror) + esbuild | 3.x | MIT, tables/code/images (Q2.4) | Quill, TinyMCE (GPL) |
| Styling | Hand-written CSS + vanilla JS | — | Typographic site (Q2.6) | Tailwind, HTMX |
| Reverse proxy/TLS | Caddy | 2.x | Automatic Let's Encrypt (Q1.20 A) | nginx + certbot |
| Backups | restic → Cloudflare R2 | 0.18.x | Encrypted, dedup, retention (Q2.10) | rclone script |
| Container | Docker multi-stage, multi-arch (amd64+arm64) | — | Node stage for editor, slim runtime (Q2.9, Q2.13) | — |
| CI | GitHub Actions | — | Remote is on GitHub (Q2.7) | — |
| Registry | Docker Hub | — | Owner's choice (Q2.7) | GHCR |
| Lint/format/type/test | ruff, mypy + django-stubs, pytest + pytest-django, Playwright | chosen in LLD | Standard Python toolchain | — |

---

## 9. Security model

| Area | Design |
|---|---|
| **Authentication** | Username/password from env only (Q1.4 C, Q1.8 B). The password is hashed in memory at startup (Django's PBKDF2 hasher) and checked with a constant-time compare. Unknown user and wrong password take the same code path and give the same message. All of it lives in **one auth seam** (§6), which is where OIDC plugs in later. |
| **Authorization enforcement point** | **One default-deny middleware** for `/admin/*`, with an explicit allow-list of the login page only. The only other privileged code paths are the draft preview on `/posts/<slug>` (the same "is admin" helper from the auth seam) and the media upload, which also lives under `/admin/`. A parametrized test enumerates **every** URL pattern and fails for any `/admin` route reachable without a session (FR-15). |
| **Password storage** | No password DB. The plaintext lives in the env file on the host (accepted risk, NFR-4). The runbook requires `chmod 600`, and the password is never logged or echoed. |
| **Sessions** | Django DB sessions. Cookie `HttpOnly`, `Secure`, `SameSite=Lax`, 7-day sliding expiry (`SESSION_SAVE_EVERY_REQUEST`). The session ID is rotated at login and flushed at logout. The credential fingerprint invalidates sessions when credentials change (FR-14). |
| **CSRF** | Django CSRF middleware on every unsafe method, including the editor's media upload (token in a header). The CSRF cookie is `Secure`. |
| **XSS (authored content)** | The body is **sanitized on save** with an nh3 allow-list (elements for FR-20, plus `span class` from Pygments and `img src/alt/width/height`, with `src` limited to `/media/` or `https:`). `rel="noopener noreferrer"` is added to links. Only `http`, `https` and `mailto` URL schemes are allowed. Title, summary and tags are auto-escaped by templates. A strict **CSP** (`default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' https: data:`; `object-src 'none'`; `frame-ancestors 'none'`) blocks any script that gets past the sanitizer. The site has no inline scripts. |
| **Upload validation** | Type by file signature (Pillow identifies the format, JPEG/PNG only), ≤ 10 MB, a pixel limit against decompression bombs, re-encoding (which drops anything embedded) and random file names (the client name is never used as a path). Caddy serves media with `nosniff` and the right `Content-Type`. |
| **Import hardening** | Zip: ≤ 50 MB upload, ≤ 100 entries, ≤ 100 MB uncompressed, and entry paths are normalized (no absolute paths, no `..`, no symlinks). Nothing is extracted to disk except validated images through the media service. YAML uses `safe_load` only. Everything runs in one transaction (FR-29, FR-31). |
| **Login rate limiting** | DB table of failed attempts by IP. More than 5 in 15 min gives 429 (FR-12). The client IP comes from `X-Forwarded-For` **set by Caddy only**, and the app trusts that header only from the proxy. |
| **Secrets handling** | `DJANGO_SECRET_KEY`, `ADMIN_USERNAME`, `ADMIN_PASSWORD`, and the restic/R2 credentials live in env files on the VPS (`deploy/.env`, mode 600), never in the repo. CI secrets (`DOCKERHUB_USERNAME`, `DOCKERHUB_TOKEN`) are GitHub repository secrets the owner creates. Startup fails fast if a required secret is missing or a placeholder. Logs redact passwords, cookies and tokens. |
| **Transport** | HTTPS only (Caddy redirect, HSTS). `SECURE_PROXY_SSL_HEADER` trusts Caddy. `ALLOWED_HOSTS` and `CSRF_TRUSTED_ORIGINS` come from config. |

---

## 10. Deployment topology & environments

```mermaid
flowchart LR
    subgraph gh[GitHub]
        push[push / PR] --> ci[Actions CI:<br/>lint, format, types,<br/>tests, e2e, build image]
        tag[git tag v*] --> rel[Actions release:<br/>buildx amd64+arm64<br/>push X.Y.Z + latest]
    end
    rel --> hub[(Docker Hub)]
    subgraph vps[VPS: docker compose]
        caddy[caddy :80/:443]
        app[app :8000<br/>gunicorn]
        bk[backup<br/>nightly]
        v1[(data vol)]
        v2[(media vol)]
        v3[(caddy_data vol)]
        caddy --> app
        app --- v1
        app --- v2
        caddy -. ro .- v2
        caddy --- v3
        bk -. ro .- v1
        bk -. ro .- v2
    end
    hub -- owner runs: pull, migrate, up -d --> app
    bk --> r2[(R2 bucket)]
```

| Environment | What it is |
|---|---|
| **Local dev** | `uv run manage.py runserver`, DEBUG on, SQLite file in `./var/`, media served by Django (DEBUG only). Node is used only to build the editor bundle. |
| **CI** | GitHub Actions on push/PR: install → lint → format check → type check → unit/integration → e2e (Playwright against `runserver` or the built image) → image build (not pushed). On `v*` tags, the multi-arch image is also pushed to Docker Hub. |
| **Production** | One Linux VPS running `docker compose` with `caddy`, `app` and `backup`. Upgrade: set the new tag in `.env`, `docker compose pull && docker compose run --rm app migrate && docker compose up -d`. Rollback: put the previous tag back (migrations are kept backward-compatible within a minor version, or the runbook says to restore the backup). Brief downtime on restart (FA-7). |

There is no staging environment (FA-H5).

---

## 11. Architecture Decision Records

**ADR-1 — Server-rendered monolith.** *Context:* one admin, low traffic,
SEO/OG, guest pages without JS, immediate updates. *Decision:* a single
Django app renders all pages, and the admin editor is the only JS island
(Q2.1 A). *Consequences:* one deployable and the least code. The admin UX
is form-based. A future SPA would need an API added.

**ADR-2 — Django as the framework.** *Context:* we need security-critical
plumbing (sessions, CSRF, escaping, migrations, feeds, sitemaps).
*Decision:* Django 6.1, moving to 6.2 LTS when it ships (Q2.2 A).
*Consequences:* well-tested defaults and less custom security code. We
use only a small part of Django (no `contrib.admin`, no `auth.User`
table for identity).

**ADR-3 — Custom admin UI.** *Context:* specific flows (move to
Uncategorized, import warnings, draft preview, editor). *Decision:* our
own views and templates under `/admin/` (Q2.3 A). *Consequences:* more
templates, but full control and one theme.

**ADR-4 — Sanitized HTML is canonical, sanitized on save.** *Context:*
WYSIWYG authoring (Q1.2 B). *Decision:* store HTML that has already been
through `highlight → sanitize`, and render it as stored. *Consequences:*
fast rendering and one choke point for XSS. Tightening the allow-list
later needs a re-sanitize migration. Markdown export would be lossy (a
non-goal).

**ADR-5 — TipTap, with Node at build time only.** *Context:* tables, code
blocks and images; self-hosted; licence compatible with Apache-2.0.
*Decision:* TipTap bundled with esbuild in a Node Docker stage and in CI
(Q2.4 A, Q2.13 1A). *Consequences:* Node joins the dev/CI toolchain, the
runtime image has no Node, and nothing generated is committed.

**ADR-6 — Server-side syntax highlighting at save.** *Context:* no JS on
guest pages, strict CSP. *Decision:* Pygments turns code blocks into
class-based spans before sanitizing (Q2.5). *Consequences:* the colour
scheme lives in CSS (one per theme). Changing the highlighter means
re-saving posts.

**ADR-7 — SQLite (WAL) with FTS5 search.** *Context:* a single box with
< 1k posts. *Decision:* SQLite for everything, with an FTS5 table kept in
sync in the same transaction (Q1.7 A, Q1.17 D). *Consequences:* no DB
server and backup is one file. Moving to Postgres later means rewriting
the search function only.

**ADR-8 — Env-var credentials behind one auth seam.** *Context:* one admin,
credentials from env, OIDC later. *Decision:* a custom auth backend plus a
session identity plus a credential fingerprint. Route protection goes
through one default-deny middleware (Q1.4 C, Q1.8 B). *Consequences:*
password changes need a restart, and OIDC can be added as a second login
path into the same session.

**ADR-9 — DB-backed sessions and rate limits.** *Context:* multiple
Gunicorn workers, restarts. *Decision:* Django DB sessions and a
failed-login table (Q2.12 A). *Consequences:* the state is correct across
workers and restarts, and there is no Redis.

**ADR-10 — Image on Docker Hub; deploys are manual pulls from a runtime
kit.** *Context:* the owner wants no automated deploy (Q2.7, Q2.8 A,
Q2.9 B). *Decision:* CI publishes a multi-arch image on `v*` tags, and
`deploy/` contains compose, Caddyfile, env example and runbook.
*Consequences:* GitHub has no access to the VPS. Deploys and rollbacks are
documented manual steps.

**ADR-11 — Media on a volume, processed by Pillow, served by Caddy.**
*Context:* local disk (Q1.6 A), downscaling (Q1.15 B). *Decision:*
re-encode to ≤ 1600 px, random names, a `Media` table for cleanup, and
Caddy serves `/media` read-only (Q2.12 A). *Consequences:* fast media
serving and no originals kept. Local dev serves media through Django.

**ADR-12 — restic to R2 for backups.** *Context:* a single VPS is a single
point of failure (Q1.20 Y). *Decision:* a nightly SQLite online backup
plus a restic snapshot of DB and media to a local repo and to R2, keeping
14 daily snapshots (Q2.10). *Consequences:* encrypted off-site copies for
cents. The restic password must be stored somewhere safe by the owner (if
it is lost, the backups can't be read).

**ADR-13 — Logs only.** *Context:* personal site (Q2.11 A). *Decision:*
structured JSON logs to stdout, Docker log rotation, `/healthz`.
*Consequences:* no metrics, and debugging is done from the logs.

---

## 12. Requirements coverage

| Req | Component(s) |
|---|---|
| FR-1 Home | Public site |
| FR-2 Post page | Public site, Auth seam (draft preview) |
| FR-3 Section page | Public site |
| FR-4 Tag page | Public site |
| FR-5 Dynamic nav | Public site (nav from DB per request) |
| FR-6 Search | Search index, Public site |
| FR-7 Feed | Public site (syndication) |
| FR-8 Sitemap/robots | Public site (sitemaps) |
| FR-9 SEO/OG | Public site (templates) |
| FR-10 Theme switch | WhiteNoise static (`theme.js`, CSS tokens) |
| FR-11 Login | Auth seam, Admin UI |
| FR-12 Rate limit | Auth seam (DB attempts table) |
| FR-13 Session / logout | Security middleware (DB sessions), Auth seam |
| FR-14 Credential change | Auth seam (fingerprint) |
| FR-15 Route protection / CSRF | Admin guard, Security middleware |
| FR-16–19 Sections | Admin UI, Public site (nav) |
| FR-20 Compose | Admin UI (TipTap), Content pipeline |
| FR-21–22 Edit / publish | Admin UI, Search index |
| FR-23 Delete post | Admin UI, Media service, Search index |
| FR-24 Post list / preview | Admin UI, Public site + Auth seam |
| FR-25 Tags | Admin UI, Public site |
| FR-26 Sanitization | Content pipeline |
| FR-27 Image upload | Media service, Caddy |
| FR-28–32 Import | Importer, Content pipeline, Media service |
| FR-33 Health | App `/healthz`, Docker healthcheck |
| FR-34 Error pages | Public site (templates) |
| FR-35 Backups | Backup job, runbook |
| NFR-1 Performance | Monolith, SQLite, no guest JS, Caddy for media |
| NFR-2/3 Security | Security middleware, Admin guard, Auth seam, Content pipeline, Media service, Importer, Caddy |
| NFR-4 Secrets | Config (fail fast), env files, GitHub secrets, log redaction |
| NFR-5/6 A11y / responsive | Templates + CSS tokens |
| NFR-7 Availability / durability | Compose `restart: unless-stopped`, healthcheck, Backup job |
| NFR-8 Cost | One VPS + R2 |
| NFR-9 Privacy | No third-party assets, `localStorage` theme, logs only |
| NFR-10 Maintainability | uv lock, CI gates |
| NFR-11 Browsers | CSS/JS kept to widely supported features |
| NFR-12 Language | UTF-8 throughout, slug transliteration |

---

## 13. Risks

- **R-1 — Editor output vs. sanitizer allow-list drift.** TipTap may emit
  markup (attributes, wrappers) that the allow-list strips, silently losing
  formatting. *Mitigation:* round-trip tests (editor HTML fixtures →
  sanitize → same HTML), and the TipTap extensions are restricted to the
  FR-20 set.
- **R-2 — Plaintext admin password in env** (accepted, NFR-4). Mitigated
  by mode 600, no logging, and the credential fingerprint.
- **R-3 — Single VPS.** Hardware or provider loss means downtime until a
  restore (RTO ≤ 4 h). Mitigated by off-site restic backups and a tested
  restore procedure.
- **R-4 — Losing the restic repository password** makes the backups
  unreadable. The runbook says to store it in a password manager, separate
  from the VPS.
- **R-5 — Django 6.1 support window** ends before 6.2 LTS gets old.
  Planned upgrade to 6.2 LTS (expected Apr 2027) (FA-H4).
- **R-6 — Multi-arch build time.** arm64 under QEMU emulation is slow.
  *Mitigation:* GitHub's native arm64 runners if available to the repo,
  otherwise accept slower release builds (releases are rare).
- **R-7 — FTS5 availability.** It depends on the SQLite build inside the
  Python image (the official `python:*-slim` images include FTS5). A
  startup/CI check makes sure it's present.
- **R-8 — Node toolchain for contributors.** Editing the editor bundle
  locally needs Node. The rest of development doesn't (a prebuilt bundle is
  not required to run tests other than e2e).

---

## 14. Q&A log

| Q | Topic | Answer |
|---|---|---|
| Q2.1 | Architecture style | **A** — server-rendered monolith |
| Q2.2 | Web framework | **A** — Django |
| Q2.3 | Admin UI | **A** — custom admin pages (no `django.contrib.admin`) |
| Q2.4 | WYSIWYG editor | **A** — TipTap (MIT; Node build-time only) |
| Q2.5 | Content libraries | Recommendation: `nh3`, `markdown-it-py` (+GFM plugins), Pygments at save time |
| Q2.6 | Styling / JS | Recommendation: hand-written CSS + vanilla JS |
| Q2.7 | Deploy / CI | **A, modified** — CI builds and publishes the image to **Docker Hub**; **no automated deploy** |
| Q2.8 | Runtime kit | **A** — `deploy/` compose + Caddyfile + env example + runbook, run by the owner (provider sub-question unanswered → FA-H1) |
| Q2.9 | Docker Hub publishing | **B** — publish on `v*` tags only; **amd64 + arm64** (name/visibility unanswered → FA-H2) |
| Q2.10 | Off-site backups | Recommendation — **restic → Cloudflare R2** |
| Q2.11 | Observability | **A** — structured logs + `/healthz` |
| Q2.12 | Process model / state | **A** — Gunicorn, SQLite WAL, DB sessions & rate limits, WhiteNoise static, Caddy media |
| Q2.13 | Editor build / images | Recommendation — multi-stage Docker + CI Node build; Pillow |

## 15. Flagged assumptions

- **FA-H1**: The runbook does not depend on a VPS provider ("any Linux VPS
  with Docker Engine + compose plugin, ≥ 1 vCPU / 1 GB RAM").
- **FA-H2**: The image is `${DOCKERHUB_USERNAME}/bookshelf`, with the name
  taken from the `DOCKERHUB_USERNAME` secret. Public or private is set by
  you in Docker Hub; the pipeline doesn't care.
- **FA-H3**: The runtime image and CI use **Python 3.14** (matching your
  local 3.14.4). `requires-python` stays `>=3.13`.
- **FA-H4**: Django **6.1.x** now, with an upgrade to **6.2 LTS** when it is
  released. Alternative: start on 5.2 LTS, which is older but supported
  until Apr 2028.
- **FA-H5**: No staging environment. The e2e tests in CI and a local
  `docker compose up` stand in for it.
- **FA-H6**: Gunicorn workers = 3 (`2 × vCPU + 1` on 1 vCPU), configurable
  by env.
- **FA-H7**: Draft preview is on the same `/posts/<slug>` URL for an admin
  session (FR-24), so guest pages read the session cookie. There is no
  page cache, so this costs nothing.
- **FA-H8**: The backup schedule is 03:00 server time, configurable in the
  runbook.
