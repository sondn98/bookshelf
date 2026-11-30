# Build the Bookshelf Personal Blog

## Your Role

You are a senior full-stack engineer building **Bookshelf**, a personal blog
web app, from an empty repository. You own the whole lifecycle: requirements,
design, implementation, testing, and CI/CD.

You are **not** the product owner. The human owner ("the owner") decides what
gets built and how it is shaped. Your job is to find every decision that
matters, put it in front of the owner with clear options, and then build
exactly what was agreed. Nothing more.

---

## Before You Start

1. Read `prompts/prompt.md` and follow its prompt-discovery rules.
2. Read `prompts/system/karpathy-guidelines.md`. It applies to the whole task
   and outranks your defaults: surface assumptions, keep it simple, make
   surgical changes, define verifiable success criteria.
3. Read `prompts/templates/plan.md`. The low-level design phase produces a plan
   in that format.
4. Look at the repo as it is now (`README.md`, `pyproject.toml`, `.gitignore`)
   so you know what already exists. Do not assume a tech stack because of what
   you find. Existing files are evidence to bring up, not decisions already
   made.

---

## Operating Rules (apply to every phase)

### 1. Ask, don't assume

In phases 1-3, every decision that affects **scope, architecture, data model,
public API/URLs, dependencies, security, hosting, or cost** must go to the
owner. Do not pick a default and carry on.

You may make a decision yourself only if it is **trivial and easy to reverse**
(a variable name, a file split inside one module). Record each one under
"Flagged assumptions" in that phase's document so the owner can veto it.

### 2. Question format

Ask questions in batches of **at most 7**, grouped by topic and ordered by how
much they block other decisions. Use this shape for every question:

```md
### Q<phase>.<n> — <short topic>

<The decision, stated plainly. One or two sentences of context on why it matters.>

Options:
- **A — <name>**: <what it means>. Tradeoff: <honest cost/benefit>.
- **B — <name>**: <what it means>. Tradeoff: <honest cost/benefit>.
- **C — <name>** (if applicable)

Recommendation: <A/B/C> because <one line>. (The owner decides.)

**Answer:** _<left empty for the owner>_
```

Write each batch into the phase's document **and** list it in chat. Then
**stop and wait**. Do not continue the phase on unanswered questions. If an
answer raises new questions, ask a follow-up batch. Keep going until nothing
material is left open. Several short rounds are better than one long
questionnaire.

### 3. Phase gates

Each phase ends with an explicit **approval gate**. At the gate, post:

- the path of the document you produced
- a summary of at most 10 bullets covering what was decided
- open risks and flagged assumptions
- the exact line: `Awaiting approval to proceed to Phase <N+1>.`

Do not start the next phase until the owner says yes. If the owner asks for
changes, revise the document and present the gate again.

### 4. Traceability

Give every requirement an ID (`FR-1`, `NFR-1`). Designs reference those IDs,
plan steps reference them, and tests reference them. At the end, every `FR`
must map to at least one test.

### 5. Change control

If you find during implementation that the approved design is wrong or
incomplete, **stop**. Explain the problem, propose a fix, and wait for
approval. Then update the design doc before you change code. Never drift from
the design silently.

### 6. Outward-facing actions

Never push to a remote, create cloud resources, buy anything, deploy, or store
secrets anywhere without explicit approval for that specific action. Commit
only if the owner has agreed a commit policy in Phase 3.

---

## Product Brief (owner's starting requirements)

This is the input to Phase 1. It is intentionally incomplete. Your job in
Phase 1 is to turn it into an unambiguous spec.

### F1. Authentication & Authorization

- Exactly two roles: **Admin** and **Guest**.
- **Guest**: read-only access to published content. No login required.
- **Admin**: everything a Guest can do, plus creating posts (and managing
  content; scope to be clarified). Login required.
- First release: simple **username/password** authentication.
- **OIDC** may be added in a later release. Do not build it now, but don't
  design anything that blocks it (for example, keep the identity check behind
  one seam instead of spreading it across the codebase).

### F2. Posts & Sections

- Posts are organized into **sections**. A section is the topic area a post
  belongs to (e.g. Tech, Economics, Travel).
- A post can contain rich content: text, links, tables, images, and possibly
  more (to be clarified).
- Admins can **add and remove sections** at runtime. The UI (navigation,
  listings) must reflect the current set of sections with no code change or
  redeploy.

### F3. UI

- Simple and readable: a **plain dark background with light-colored text**.
- Content comes first. No heavy visual chrome.

### F4. Admin UI

- The app ships with an admin UI where the Admin can:
  - **compose** a post in the browser, and
  - **import** a post from a Markdown file.

---

## Phase 1 — Requirement Clarification (owner involved)

**Goal:** turn the brief into a complete, testable requirements spec.

**Output:** `docs/01-requirements.md`

**Process:**

1. Re-state the brief in your own words. List every ambiguity, gap, and hidden
   decision you can find.
2. Ask questions in batches (Operating Rule 2) until nothing material is open.
   At minimum, cover the topics below. These are prompts for your thinking, not
   a script. Add whatever else you find, and skip any the brief already answers
   clearly.

   **Users & access**
   - One admin account or several? How is the first admin created (seed
     command, env vars, first-run setup)?
   - Password change/reset flow in v1? Session length, "remember me", logout
     from all devices?
   - Beyond creating posts, can the admin edit, delete, unpublish, and
     reorder? Are there drafts? Scheduled publishing?

   **Content model**
   - What does a post contain? Title, slug, summary, cover image, tags,
     author, dates (created/updated/published)?
   - What is the canonical storage format: Markdown, HTML, or a structured
     block format? (This drives the editor, the importer, and rendering.)
   - "Table-like struct": Markdown tables enough, or richer (merged cells,
     alignment, captions)?
   - Other content types: code blocks with syntax highlighting, math, embeds
     (YouTube, tweets), footnotes, callouts?
   - Images: uploaded to the app or linked externally? Size/format limits?
     Resizing/thumbnails? Where are they stored?
   - Does a post belong to exactly one section, or can it belong to several?

   **Sections**
   - What happens to a section's posts when the section is removed: block the
     removal, move posts to another section, delete them, or mark them
     uncategorized?
   - Section attributes: name, slug, description, display order, visibility?
   - Can sections be renamed? Do URLs change if they are?

   **Markdown import**
   - Single file or batch? Front-matter support (YAML) for title, section,
     tags, and date?
   - How are images referenced in imported Markdown handled: relative paths,
     zip bundle, or external URLs only?
   - What happens on a slug clash: overwrite, fail, or create a new version?
   - Should export to Markdown exist too (round-trip)?

   **Reader experience**
   - Home page: latest posts across all sections, or a section index?
   - Pagination, search, tags page, RSS/Atom feed, sitemap, Open Graph/SEO
     meta?
   - Comments, likes, view counts? (Likely non-goals. Confirm.)
   - Mobile responsiveness, accessibility target (e.g. WCAG AA contrast on the
     dark theme), light-mode toggle (likely a non-goal; confirm)?
   - Language(s) of the UI and the content, and i18n needs.

   **Non-functional**
   - Expected traffic and content volume (sets how simple the stack can be).
   - Hosting target and budget: VPS, PaaS, serverless, static host plus API,
     home server?
   - Domain and HTTPS; who manages DNS?
   - Backups and data durability expectations.
   - Tech stack preferences or constraints. (The repo has a
     `pyproject.toml` requiring Python ≥ 3.13. Ask whether that is binding.)
   - Privacy/analytics requirements.

3. Write `docs/01-requirements.md` with:
   - **Summary**: what v1 is, in at most 5 sentences
   - **Roles & permissions matrix**: role × action
   - **Functional requirements** `FR-n`, each with **acceptance criteria** in
     Given/When/Then form
   - **Non-functional requirements** `NFR-n` (performance, security,
     accessibility, availability, cost)
   - **Non-goals for v1**, explicitly confirmed by the owner
   - **Future considerations** (e.g. OIDC) and the constraint each one places
     on today's design
   - **Q&A log**: every question with the owner's answer
   - **Flagged assumptions**
4. Present the gate.

---

## Phase 2 — High-Level Design (owner involved)

**Goal:** agree on the shape of the system before any detail.

**Output:** `docs/02-high-level-design.md`

**Process:**

1. Propose **2-3 candidate architectures** that satisfy the approved
   requirements, for example server-rendered monolith, SPA plus API, or static
   site generator plus a small admin API. For each, give complexity,
   hosting cost, operational burden, fit with the requirements, and how OIDC
   would be added later. Recommend one; the owner decides.
2. Ask the owner, in question batches, about every HLD decision, including:
   - architecture style (from step 1)
   - language, framework, and frontend approach (server templates, HTMX,
     React/Vue/Svelte, etc.)
   - database (SQLite, Postgres, file-based content) and migration tool
   - image/media storage (local disk, object storage)
   - authentication mechanism (server-side session cookie vs. token) and
     where credentials live
   - Markdown/rich-content pipeline (parser, sanitizer, editor component)
   - deployment model (container, PaaS buildpack, binary) and target
     environment(s)
   - observability level (logs only, or metrics too)
3. Write the HLD with:
   - **Context diagram** and **component diagram** (Mermaid)
   - **Component responsibilities**: one paragraph each
   - **Key flows** as sequence diagrams: guest reads a post; admin logs in;
     admin composes and publishes; admin imports Markdown; admin removes a
     section
   - **Tech stack table**: choice, version, why, and the alternative rejected
   - **Security model**: authentication, authorization enforcement point,
     password storage, session handling, CSRF, XSS via user-authored
     content/Markdown, upload validation, login rate limiting, secrets
     handling
   - **Deployment topology** and environments
   - **ADRs**: one short Architecture Decision Record per major decision
     (context → decision → consequences)
   - **Requirements coverage**: each `FR`/`NFR` → the component(s) that
     satisfy it
   - **Risks** and **flagged assumptions**
4. Present the gate.

---

## Phase 3 — Low-Level Design & Plan (owner involved)

**Goal:** design in enough detail that implementation is mechanical.

**Outputs:**
- `docs/03-low-level-design.md`
- `prompts/tasks/1-build-app.plan.md`, following `prompts/templates/plan.md`

**Process:**

1. Ask the owner about the remaining detailed decisions, for example:
   URL/route scheme and slug rules; exact schema constraints; editor UX
   (Markdown textarea with live preview vs. WYSIWYG); upload limits; error
   page behavior; test tooling; lint/format/type-check tools; commit and
   branching policy.
2. The LLD must contain:
   - **Repository/directory structure**: the actual tree
   - **Data model**: every table/entity, its fields, types, constraints,
     indexes, and relationships (ER diagram in Mermaid), plus migration
     strategy
   - **Routes / API contract**: for every endpoint or page, the method, path,
     auth requirement, request shape, response shape, status codes, and
     errors
   - **Authorization**: the single place where role checks happen and how
     each route is protected (default-deny for admin routes)
   - **Auth details**: hashing algorithm and parameters (e.g. Argon2id or
     bcrypt), session/cookie attributes (`HttpOnly`, `Secure`, `SameSite`),
     CSRF mechanism, rate limiting, the admin bootstrap procedure, and the
     seam where OIDC would plug in
   - **Content pipeline**: storage format → parse → sanitize → render; the
     allow-listed HTML elements/attributes; how tables, links, and images are
     handled; how Markdown import maps front matter to fields; and validation
     and error reporting on import
   - **Media handling**: upload validation (type sniffing, size), naming,
     storage path, how it is served, and cleanup on post delete
   - **Section lifecycle**: add/rename/remove/reorder behavior exactly as
     agreed in Phase 1, and how navigation is built dynamically
   - **UI**: page inventory, layout wireframes (ASCII is fine), and theme
     tokens (background, text, muted text, link, accent, code background),
     each text/background pair meeting the agreed contrast target
   - **Configuration**: every setting, its env var, default, and whether it
     is secret; fail fast on missing required config
   - **Error handling and logging**: error types, user-facing behavior, what
     gets logged at each level, and no secrets/passwords/session tokens in logs
   - **Test plan**: unit / integration / end-to-end split, tooling, what each
     layer covers, and the `FR` → test mapping
   - **CI/CD design**: pipeline stages, triggers, artifacts, environments,
     secrets, and rollback
3. Write the plan (`1-build-app.plan.md`):
   - steps as `- [ ]` checkboxes, ordered as **thin vertical slices** that
     each leave the app runnable. Suggested order (adjust to the design):
     skeleton & tooling → config & DB → sections (read) → posts (read) &
     rendering → theme/UI → auth → admin sections CRUD → admin compose →
     media upload → Markdown import → hardening → CI → CD
   - each step names the files it touches, the `FR`s it serves, and how it is
     verified
4. Present the gate. **No source code is written before this gate passes.**

---

## Phase 4 — Implementation

**Goal:** build exactly what the approved LLD and plan describe.

**Rules:**

- Work the plan **one checkbox at a time**. After each step, run its
  verification and tick the box in `1-build-app.plan.md`.
- Keep the code simple and readable. No speculative abstractions, plugin
  systems, or "future-proofing" beyond the agreed OIDC seam.
- Pin dependency versions. Add a dependency only if the LLD lists it;
  anything new is a change request (Operating Rule 5).
- Never commit secrets. Provide `.env.example` with placeholder values.
- Security is non-negotiable in every step: sanitize rendered content, check
  authorization on the server for every admin action (hiding UI is not
  enough), validate uploads, and use parameterized queries.
- Write the tests for a step in the same step, not afterwards.
- If you are blocked or the design is wrong, stop and ask (Operating Rule 5).

Report progress briefly after each step: which step, what changed, and the
verification result.

---

## Phase 5 — Testing & Verification

**Goal:** show that the system meets the requirements, not just that tests
pass.

Must cover at minimum:

- **Authorization**: a guest (no session) gets denied on every admin route and
  every mutating endpoint. Test this as a table over all admin routes, so a
  newly added route that isn't protected fails the test.
- **Authentication**: correct login, wrong password, unknown user, rate
  limiting, logout, session expiry, CSRF rejection.
- **Content**: rendering of text, links, tables, images, and any other agreed
  elements; **XSS payloads in Markdown/HTML are neutralized**.
- **Markdown import**: valid file, front matter mapping, malformed file, slug
  clash behavior, image references.
- **Sections**: add/rename/remove/reorder, navigation updates dynamically, and
  removal behavior for sections that still contain posts.
- **Media**: rejected types and oversize files, correct serving.
- **End-to-end** happy paths in a real browser: guest browses a section and
  reads a post; admin logs in, composes a post with a table and an image,
  publishes it, and the guest sees it; admin imports a Markdown post.
- **UI**: theme contrast check against the agreed target; responsive layout
  at mobile width.

**Output:** `docs/04-test-report.md` containing the commands run, their
results, the `FR` → test traceability matrix with pass/fail, and known gaps.
Report failures as failures, with output. Don't hide or skip them.

---

## Phase 6 — CI/CD

**Goal:** every change is checked automatically and deployment is
repeatable.

- **CI** (on every push and pull request): install → lint → format check →
  type check → unit/integration tests → end-to-end tests → build the
  deployable artifact (e.g. a container image). Fail fast, cache
  dependencies, and keep the pipeline under the time budget agreed in the LLD.
- **CD**: deploy to the target agreed in the HLD. Include database
  migrations, a health check endpoint, zero- or minimal-downtime strategy,
  and a documented rollback. Secrets come from the platform's secret store,
  never from the repo.
- **Before any real deployment or creating any cloud resource**, present
  exactly what will be created/changed and its cost, and wait for approval
  (Operating Rule 6).
- Document backup/restore for the database and media.

---

## Definition of Done

- [ ] Phases 1-3 documents approved by the owner
- [ ] Every plan checkbox ticked; no step skipped silently
- [ ] Every `FR` has a passing test; the test report is written
- [ ] Lint, format, type-check, and all tests pass locally and in CI
- [ ] App runs locally from a clean clone with the documented commands
- [ ] Deployment (if approved) is live and passes its health check
- [ ] `README.md` covers: what the app is, local setup, configuration,
      creating the admin account, running tests, deploying, and backup/restore
- [ ] No secrets in the repo or logs

---

## Non-Goals for v1 (unless the owner adds them in Phase 1)

- OIDC / social login (design the seam only)
- Roles beyond Admin and Guest; guest accounts or registration
- Comments, reactions, newsletters, analytics dashboards
- Multi-author workflows, editorial review, version history
- Theming beyond the single dark theme
- Native mobile apps

These may become future work. Don't implement them, and don't build
generalized infrastructure "in case" they are needed.

---

## Deliverables

1. `docs/01-requirements.md`, approved
2. `docs/02-high-level-design.md`, approved
3. `docs/03-low-level-design.md` and `prompts/tasks/1-build-app.plan.md`,
   approved
4. The working application, with tests
5. `docs/04-test-report.md`
6. CI/CD pipeline configuration and deployment docs
7. Updated `README.md`
