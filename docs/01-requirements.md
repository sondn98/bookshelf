# Bookshelf — Requirements (Phase 1)

> Status: **APPROVED by the owner (Phase 1 gate, 2026-11-30).**
> All three question batches are answered; §5–§12 are the spec.

---

## 1. Brief, restated

Bookshelf is a personal blog. Anyone can read published posts without
logging in. A single privileged role, Admin, logs in with a username and
password and manages content. Posts are grouped into sections (topic areas
such as Tech, Economics, Travel). The admin creates and removes sections at
runtime, and the navigation follows without a code change. Posts hold rich
content (text, links, tables, images, maybe more). The admin can write a post
in the browser or import one from a Markdown file. The look is plain: dark
background, light text, content first. OIDC login may come later. It is not
built now, but the design must leave one clear place to plug it in.

## 2. Ambiguities, gaps and hidden decisions found

Grouped by topic. Each one becomes a question in one of the batches below.

**Users & access**
- How many admin accounts, and how the first one is created.
- Password change/reset, session length, "remember me", logout everywhere.
- What "managing content" covers beyond creating posts: edit, delete,
  unpublish, drafts, scheduled publishing, reordering.

**Content model**
- Post fields (slug, summary, cover image, tags, dates, author).
- Canonical storage format (Markdown / HTML / structured blocks). This drives
  the editor, the importer, rendering and sanitization.
- How rich tables need to be.
- Extra content types: code highlighting, math, embeds, footnotes, callouts.
- Images: uploaded vs. external links, limits, resizing, storage location.
- Posts in exactly one section, or several.

**Sections**
- What happens to a removed section's posts.
- Section attributes (slug, description, order, visibility).
- Renaming, and whether URLs change (redirects?).

**Markdown import**
- Single file vs. batch; YAML front matter fields.
- Image references in imported files (relative paths / zip / URLs only).
- Slug clash behaviour; Markdown export (round-trip).

**Reader experience**
- Home page shape; pagination, search, tags, RSS/Atom, sitemap, OG/SEO meta.
- Comments/likes/view counts (expected non-goals).
- Mobile, accessibility target (e.g. WCAG AA), light-mode toggle.
- UI and content language(s), i18n.

**Non-functional**
- Traffic and content volume; hosting target and budget; domain/HTTPS/DNS.
- Backups and durability; privacy/analytics.
- Tech stack constraints. The repo has `pyproject.toml` with
  `requires-python = ">=3.13"` and a Python `.gitignore`. That is evidence,
  not a decision, so it is asked below.

---

## 3. Question batch 1 — foundational decisions

These are first because most of the other answers depend on them.

### Q1.1 — Tech stack constraint

`pyproject.toml` requires Python ≥ 3.13 and has no dependencies yet. Is Python
a binding constraint, or did it just come with the repo template? This decides
every later stack choice.

Options:
- **A — Python is binding**: backend in Python 3.13+ (framework picked in
  Phase 2). Tradeoff: matches the existing repo and probably your skills. The
  rich-text editor ecosystem is JS either way, so the frontend still needs
  some JS.
- **B — Open, Python preferred**: I propose the best fit in Phase 2 and
  Python wins ties. Tradeoff: more freedom, one more decision later.
- **C — Fully open**: any language (e.g. a TypeScript full-stack framework).
  Tradeoff: could mean one language end to end, but it throws away the
  current repo setup.

Recommendation: **A**, because the repo is already set up for it and a blog
this size needs nothing Python can't do. (The owner decides.)

**Answer:** A

### Q1.2 — Canonical content format

The format posts are stored in. It decides the editor, the importer (F4),
rendering and the XSS story.

Options:
- **A — Markdown (GFM) as source of truth**, rendered and sanitized to HTML on
  output. Tradeoff: import becomes nearly free, the format is portable and
  diffable, and export is trivial. Composing in the browser is a Markdown
  editor with preview, not WYSIWYG. Merged table cells aren't possible.
- **B — Sanitized HTML** produced by a WYSIWYG editor; imported Markdown is
  converted to HTML once. Tradeoff: friendlier to compose in. Import is
  lossy one-way, round-trip export is weak, and there is more XSS surface.
- **C — Structured blocks (JSON)**, e.g. an Editor.js/ProseMirror document.
  Tradeoff: richest editing and structure, but Markdown import and export
  need custom converters. Heaviest option.

Recommendation: **A**, because import is a first-class requirement and
Markdown keeps both the content and the sanitizer simple. (The owner decides.)

**Answer:** B

### Q1.3 — Admin content-management scope

The brief says "creating posts (and managing content; scope to be
clarified)". Which post lifecycle operations are in v1?

Options:
- **A — Minimal**: create, edit, delete. Every post is public as soon as it
  is saved. Tradeoff: least code, but no way to work on a post privately.
- **B — Standard**: create, edit, delete, plus a **draft / published** status
  (unpublish = back to draft). Drafts are visible to the admin only.
  Tradeoff: small extra cost, and it covers the usual blogging workflow.
- **C — Extended**: B plus **scheduled publishing** (publish at a future
  time). Tradeoff: needs a time-based visibility check or a scheduler, plus
  timezone handling.

Recommendation: **B**, because drafts are cheap and you'll want them right
away. Scheduling can come later. (The owner decides.)

**Answer:** B

### Q1.4 — Admin accounts and bootstrap

How many admin accounts exist, and how is the first one created?

Options:
- **A — Exactly one admin, from a CLI seed command** (e.g.
  `bookshelf create-admin`) that reads the password interactively. Tradeoff:
  simple and secure, and the password never sits in env or the repo. It needs
  shell access to the server.
- **B — One or more admins, created by a CLI command** (can be run more than
  once). Tradeoff: barely more code than A, and it allows a second account
  (e.g. a backup login).
- **C — Credentials from env vars** (`ADMIN_USERNAME` / `ADMIN_PASSWORD_HASH`).
  Tradeoff: works on PaaS hosts without a shell, but there is a secret in the
  platform config and changing the password means a redeploy.
- **D — First-run web setup page.** Tradeoff: convenient, but whoever reaches
  a fresh deploy first takes it over. I advise against this.

Recommendation: **B**, because it has A's security, costs almost nothing
extra, and also matches OIDC later (several identities map to the Admin
role). (The owner decides.)

**Answer:** C

### Q1.5 — Post ↔ section relationship and section removal

Does a post belong to exactly one section? And when the admin removes a
section that still has posts, what happens?

Options:
- **A — Exactly one section; removal is blocked** while it has posts (the
  admin moves or deletes them first). Tradeoff: simplest and safest, no
  surprise data loss. A little more clicking.
- **B — Exactly one section; removal asks for a target section** and moves
  the posts there in one step. Tradeoff: convenient, and one more admin form.
- **C — Exactly one section; posts become "Uncategorized"** (a built-in
  section that can't be deleted). Tradeoff: never blocks, but one special-case
  section lives in the model forever.
- **D — Many-to-many** (a post can be in several sections). Tradeoff: more
  flexible, but navigation, URLs (which section is canonical?) and removal
  rules all get more complex. Tags (if wanted) usually cover this.

Recommendation: **A**, because it can't lose data by accident and has no
special cases. **B** is a fine upgrade if you expect to reorganise often.
(The owner decides.)

**Answer:** C

### Q1.6 — Images

Are images uploaded to the app, or only linked from elsewhere?

Options:
- **A — Uploaded and stored on the app's local disk** (a volume), served by
  the app. Size limit and type check, no resizing. Tradeoff: self-contained
  and cheap. Backups must include the media directory, and hosting needs a
  persistent disk.
- **B — Uploaded to object storage** (S3/R2/B2-compatible). Tradeoff: survives
  ephemeral/PaaS hosts and scales, but adds a cloud dependency, credentials
  and a small cost.
- **C — External URLs only** (no uploads). Tradeoff: least code, but you rely
  on third-party hosts and Markdown import with local images doesn't work.

Also: should the app **generate resized versions/thumbnails**? (Default
suggestion: no, only a max upload size.)

Recommendation: **A** with no resizing, because it's the simplest thing that
works for a personal blog on a VPS. The final storage choice depends on
hosting (Q1.7). (The owner decides.)

**Answer:** A

### Q1.7 — Scale, hosting target and budget

Roughly how much traffic and content do you expect, and where should this
run? This tells us how simple the stack can be (e.g. whether SQLite and local
disk are enough).

Options:
- **A — Small VPS / home server, single container** (e.g. a $4–6/month VPS),
  SQLite + local disk. Tradeoff: cheapest and simplest, full control. You
  handle OS updates and backups.
- **B — PaaS** (Fly.io / Render / Railway), container with a persistent
  volume or managed Postgres. Tradeoff: less ops and easy HTTPS. Typically
  $5–20/month, some vendor lock-in, ephemeral disks may force object storage
  (Q1.6 B).
- **C — Undecided / local only for now**: build it containerised, pick a host
  in Phase 6. Tradeoff: defers the decision, but storage/DB choices then have
  to stay portable.

Please also give a rough figure: _expected visitors/day_ and _number of posts
over the next few years_ (my assumption: < 1,000/day, < 1,000 posts).

Recommendation: **A** (or C leaning A), because a personal blog at this scale
runs comfortably on one small box. (The owner decides.)

**Answer:** A

---

### What batch 1 implies

- **Python 3.13+ backend** (Q1.1 A). Framework is chosen in Phase 2.
- **Sanitized HTML is the source of truth** and posts are composed in a
  WYSIWYG editor (Q1.2 B). So:
  - Markdown import is a **one-way conversion** (Markdown → HTML) at import
    time. The original Markdown is not kept unless you ask (Q1.13).
  - HTML is sanitized against an allow-list **when saved** and is never
    trusted at render time. This is the main XSS defence.
  - Markdown export would be lossy (asked in Q1.14).
- **Drafts** (Q1.3 B): a post is `draft` or `published`; unpublishing puts it
  back to draft. Guests never see drafts, not even by guessing the URL (404).
- **Admin credentials from env vars** (Q1.4 C). That means **exactly one
  admin**, and changing the password means changing config and restarting.
  So v1 has no password-change UI. The env-var shape is asked in Q1.8.
- **Uncategorized** (Q1.5 C): every post is in exactly one section. A
  built-in "Uncategorized" section always exists and can't be deleted.
  Removing another section moves its posts there. Whether it shows in the
  navigation is asked in Q1.11.
- **Images uploaded to local disk** (Q1.6 A); the thumbnail sub-question was
  left open, so it moves to Q1.14.
- **Small VPS, single container, SQLite and local disk** (Q1.7 A). No traffic
  figures were given, so I am working from **< 1,000 visitors/day and
  < 1,000 posts** (FA-3). Correct me if that's wrong.

---

## 4. Question batch 2 — content model, sections, import

### Q1.8 — Admin credential format in env

With Q1.4 C, what does the environment hold?

Options:
- **A — Username + password hash** (`ADMIN_USERNAME`,
  `ADMIN_PASSWORD_HASH`, Argon2id). A small CLI command
  `bookshelf hash-password` prints the hash for you to paste in. Tradeoff:
  someone who reads the env (logs, `docker inspect`, backups) gets a hash,
  not your password. One extra step at setup.
- **B — Username + plaintext password** (`ADMIN_PASSWORD`), hashed in memory
  at startup. Tradeoff: easiest to set up, but the real password sits in the
  host config in clear text.

Recommendation: **A**, because it costs one command and keeps the plaintext
password off the server. (The owner decides.)

**Answer:** B

### Q1.9 — Post fields

Besides title, body (HTML), section and status, which fields does a post
have? The created/updated/published timestamps and a URL slug are always
included.

Options:
- **A — Minimal**: title, slug, section, body, status, timestamps.
  Tradeoff: least to build. Listings show title + date only, or an
  auto-generated excerpt.
- **B — A + summary + optional cover image.** The summary is used in listings
  and link previews; the cover image shows at the top of the post and in
  listings. Tradeoff: nicer listings and previews, two more fields to fill.
- **C — B + tags** (free-form, many per post, with a tag page). Tradeoff: a
  second way to browse across sections, plus a tag table, tag pages and tag
  editing.

No author field: with one admin it is always you. Is the slug made from the
title (and editable)? I assume yes (FA-4).

Recommendation: **B**, because listings look much better with a summary.
Tags can come later without breaking anything. (The owner decides.)

**Answer:** C

### Q1.10 — Rich content beyond text, links, tables and images

Which extra elements does the editor and renderer need to support? Each
one adds editor configuration, sanitizer allow-list entries and tests.

Options (pick any combination):
- **A — Code blocks with syntax highlighting.** Cheap. Useful for a Tech
  section.
- **B — Video embeds (YouTube/Vimeo only)** via allow-listed `iframe` hosts.
  Tradeoff: needs a careful iframe allow-list and CSP rules.
- **C — Math (LaTeX/KaTeX).** Tradeoff: an extra JS/CSS dependency, and
  awkward to edit in WYSIWYG.
- **D — Footnotes / callout boxes.** Tradeoff: few WYSIWYG editors support
  these well out of the box.
- **E — None for v1.**

Tables: **basic** (header row, cell alignment) or **rich** (merged cells,
captions)? WYSIWYG editors usually make merged cells easy, but they don't
survive Markdown export.

Recommendation: **A only**, with **basic tables**, to keep the sanitizer
small. (The owner decides.)

**Answer:** A

### Q1.11 — Section attributes, URLs and renaming

Which attributes does a section have, do post URLs include the section, and
what happens to URLs when you rename a section or move a post?

Options:
- **A — Section-free post URLs**: posts at `/posts/<slug>`, sections at
  `/sections/<slug>`. A section has name, slug, optional description and
  display order. Renaming a section can change its slug, and only the
  section page URL changes. Moving a post between sections never breaks its
  link. Tradeoff: stable links; the URL shows nothing about the topic.
- **B — Nested URLs** `/<section-slug>/<post-slug>`, plus **automatic
  redirects** from old URLs after a rename or move. Tradeoff: nicer URLs, but
  this needs a redirect table, and section removal (→ Uncategorized) changes
  every affected post's URL.
- **C — Nested URLs without redirects.** Tradeoff: simple, but renaming,
  moving or removing a section breaks shared links.

Also: should **Uncategorized be hidden from the navigation when it's
empty**? (Suggestion: yes.)

Recommendation: **A**, because removing a section moves posts to
Uncategorized, and only section-free URLs survive that without redirects.
(The owner decides.)

**Answer:** A

### Q1.12 — Markdown import: scope and front matter

How is importing used?

Options:
- **A — One `.md` file at a time, with optional YAML front matter** (`title`,
  `slug`, `section`, `summary`, `date`, `status`). Missing values fall back
  to: title = first `# heading` or the file name; section = Uncategorized;
  status = draft. You review the post and publish it. Tradeoff: simple and
  safe, but slow for moving many old posts.
- **B — A + multi-file upload** (several `.md` files in one go, each handled
  as in A, with a per-file result list). Tradeoff: good for migrating an old
  blog, plus a results screen.
- **C — Single file, no front matter**: everything is filled in by hand after
  import. Tradeoff: least code, but more manual work for each import.

Unknown `section` in front matter: **create it**, or **fall back to
Uncategorized with a warning**? (Suggestion: fall back and warn, so a typo
doesn't create a new section.)

Recommendation: **A**. B is a small increment if you have an existing blog
to migrate. (The owner decides.)

**Answer:** A

### Q1.13 — Import: images and slug clashes

(1) How are images referenced in an imported Markdown file handled?

- **A — External URLs only**; relative paths are reported as errors.
  Tradeoff: least code, but posts written locally with local images won't
  import cleanly.
- **B — Upload a `.zip`** with the `.md` file and its images; relative image
  paths are rewritten to the uploaded media. Tradeoff: handles local images
  properly, but zip handling must be hardened (size limits, path traversal,
  zip bombs).
- **C — External URLs as-is; relative paths left as broken placeholders**
  and listed for you to replace in the editor. Tradeoff: never fails the
  import, but means manual fixing.

(2) If the imported slug already exists:
- **X — Fail with a clear error** (you change the slug and retry).
- **Y — Auto-suffix** (`my-post-2`) and tell you.
- **Z — Overwrite** the existing post. Risky.

Recommendation: **B + Y** if you write posts locally with images; otherwise
**A + Y**. Never Z, because it silently destroys content. (The owner
decides.)

**Answer:** B + Y

### Q1.14 — Image limits, thumbnails, Markdown export

Three small scope calls, which can be answered together:

1. **Upload limits**: allowed types and max size. Suggestion: JPEG, PNG,
   WebP and GIF, **≤ 10 MB**, checked by file signature, not just the
   extension. SVG excluded because it can carry scripts.
2. **Resizing/thumbnails**: **none** (images served as uploaded) vs. **one
   downscaled display size** generated at upload (e.g. max 1600 px wide,
   which saves bandwidth, needs Pillow) vs. **several sizes with `srcset`**.
   Suggestion: none for v1.
3. **Markdown export** of a post (HTML → Markdown, lossy for anything
   Markdown can't express): **yes** or **no** for v1? Suggestion: no.
   Backups of the DB and media cover data safety.

**Answer:** 1. JPEG and PNG only whose size **≤ 10 MB**; 2. Images can be resized to fit with the frame; 3. No for v1 

---

### What batch 2 implies

- **Plaintext admin password in env** (Q1.8 B). It is hashed in memory at
  startup, compared in constant time, and never logged. The plaintext stays
  in the host config, so the `.env` file must be root-only (`chmod 600`).
  This risk is recorded and accepted.
- **Post fields** (Q1.9 C): title, slug, section, summary, optional cover
  image, tags, body (HTML), status, created/updated/published timestamps.
  Tags are many-to-many and have their own pages (details in Q1.16).
- **Rich content** (Q1.10 A): code blocks with syntax highlighting. Tables
  are **basic** (header row, alignment; no merged cells). I took basic from
  the recommendation because the sub-question had no separate answer
  (FA-5).
- **URLs** (Q1.11 A): `/posts/<slug>`, `/sections/<slug>`. A section has
  name, slug, optional description and display order. Uncategorized is
  **hidden from the navigation while it is empty** (FA-5).
- **Import** (Q1.12 A): one file at a time, optional YAML front matter,
  imported as a draft. An unknown `section` **falls back to Uncategorized
  with a warning** (FA-5).
- **Import images / clashes** (Q1.13 B+Y): a `.zip` with the `.md` and its
  images is accepted, and relative image paths are rewritten to uploaded
  media. On a slug clash the new post gets an auto-suffix and you are told.
- **Uploads** (Q1.14): **JPEG and PNG only, ≤ 10 MB**, checked by file
  signature. No Markdown export in v1. "Resized to fit the frame" needs one
  clarification (Q1.15).

---

## 4b. Question batch 3 — reader experience & non-functional

### Q1.15 — Meaning of "images can be resized to fit the frame" (follow-up to Q1.14)

This can mean two quite different things.

Options:
- **A — Display-only fit**: the original file is stored and served, and CSS
  scales it to the content column (`max-width: 100%`) on any screen.
  Tradeoff: no image processing and no new dependency, but a 10 MB photo is
  still downloaded in full on a phone.
- **B — Downscale at upload**: the server stores one copy limited to e.g.
  1600 px on the long edge (and re-encodes it, which strips EXIF/GPS
  metadata). CSS still fits it to the column. Tradeoff: much smaller pages
  and no location leaks from phone photos, but it needs Pillow and the
  full-size original is not kept.
- **C — B + keep the original** as well. Tradeoff: the original is
  available for later, at double the storage.

Recommendation: **B**, because it keeps pages light and strips photo GPS
data, which matters on a public blog. (The owner decides.)

**Answer:** B

### Q1.16 — Reader pages: home, listings, tags

What do guests see, and how are listings paged?

Options:
- **A — Home = latest published posts from all sections**, newest first,
  paginated (10 per page). The section page and tag page use the same list
  format, filtered. Each list item shows title, date, section, tags, summary
  and cover thumbnail.
- **B — Home = a section index** (each section with its 3 latest posts), and
  full lists on section pages. Tradeoff: shows how the blog is organised,
  but the home page is busier.
- **C — A, with "Load more"/infinite scroll** instead of numbered pages.
  Tradeoff: needs JS and hurts linking to page 2; not suggested.

Tags: there is no separate tag-management screen. Tags are typed while
editing a post, created when first used, and a tag with no published posts
doesn't appear anywhere. Does that work for you?

Recommendation: **A**, with tags handled as described. (The owner decides.)

**Answer:** A

### Q1.17 — Discovery features

Which of these are in v1? (Pick any.)

- **A — RSS/Atom feed** (site-wide; per section optional). Cheap.
- **B — `sitemap.xml` + `robots.txt`.** Cheap.
- **C — SEO / Open Graph meta** (title, description from the summary, cover
  image as `og:image`) so shared links get previews. Cheap.
- **D — Full-text search** over published posts (SQLite FTS5). Moderate:
  needs index upkeep on save and a search page.
- **E — None.**

Recommendation: **A + B + C**. They are cheap and standard. Search (D) is
reasonable but could wait until there are enough posts to need it. (The
owner decides.)

**Answer:** A + B + C + D

### Q1.18 — Admin login sessions and protection

How long does a login last, and how is the login form protected?

Options:
- **A — Server-side session, 7 days, expiry extended on activity**, with a
  plain "Log out" that kills the session. Login is rate-limited to
  **5 failed attempts per 15 min per IP**, and then rejected with HTTP 429.
  No "remember me" checkbox, since 7 days already is one.
- **B — Browser-session cookie** (gone when the browser closes) **+ an
  optional "remember me" (30 days)**. Same rate limit. Tradeoff: more
  control and one more setting.
- **C — A + "log out everywhere"** (invalidates every session). Tradeoff:
  useful if a device is lost. Note that with env-var credentials, changing
  the password also has to invalidate sessions; I'd do that either way.

Recommendation: **A**. With one admin, changing the password plus a restart
already serves as "log out everywhere" if sessions are tied to the
credentials. (The owner decides.)

**Answer:** A

### Q1.19 — Responsiveness, accessibility, language

Options:
- **A — Responsive down to 360 px phone width; WCAG 2.2 AA** (text contrast
  ≥ 4.5:1 on the dark theme, keyboard-navigable, alt text on images, which
  the editor asks for). **UI in English only**; post content can be any
  language (UTF-8, `lang` set per site). No i18n framework.
- **B — A, but the UI is in another language** (please name it), still with
  no i18n framework.
- **C — Multilingual UI** (i18n framework, language switch). Tradeoff:
  significant extra work; normally a non-goal.

Also confirm: **no light-mode toggle** (single dark theme).

Recommendation: **A**, with no light mode. (The owner decides.)

**Answer:** A with switchable light/dark mode

### Q1.20 — Domain, HTTPS and backups

Options for HTTPS:
- **A — You have (or will buy) a domain and point DNS at the VPS yourself.**
  The container sits behind **Caddy**, which gets and renews Let's Encrypt
  certificates automatically. Tradeoff: simplest HTTPS, and you manage DNS.
- **B — Behind Cloudflare** (proxy + TLS at the edge). Tradeoff: free CDN
  and DDoS protection, but it depends on Cloudflare.

Backups (the DB and media are one SQLite file + one directory):
- **X — Nightly script**: a consistent SQLite snapshot + media tarball,
  kept **locally for 14 days**, plus documented restore steps. Off-site copy
  is your job (e.g. VPS provider snapshots). Free.
- **Y — X + automatic off-site copy** to object storage (e.g. Backblaze B2 /
  R2, cents per month). Tradeoff: survives losing the VPS, but adds a
  credential and a small cost.

Recommendation: **A + Y**, because a single VPS is a single point of
failure, and Y is the cheap protection for your writing. (The owner
decides.)

**Answer:** A + Y

### Q1.21 — Final confirmations: analytics, scale, non-goals

Please confirm or correct each:

1. **Analytics/privacy**: no analytics, no tracking cookies, no third-party
   scripts. The only cookie is the admin session cookie (so no cookie
   banner is needed). Server access logs only, with no IP retention beyond
   log rotation.
2. **Scale** (FA-3): under 1,000 visitors/day and under 1,000 posts.
3. **Non-goals for v1**: OIDC (seam only); roles beyond Admin/Guest; guest
   accounts/registration; comments, likes, view counts, newsletters,
   analytics dashboards; multi-author/editorial workflow/version history;
   scheduled publishing; light mode or other themes; native apps; Markdown
   export; post reordering (lists are always by date); search (unless picked
   in Q1.17).

**Answer:** Confirm

---

### What batch 3 implies

- **Uploads are downscaled** to ≤ 1600 px on the long edge and re-encoded,
  which strips EXIF/GPS. The original is not kept (Q1.15 B).
- **The home page lists the latest posts from all sections**, 10 per page.
  Tags are created when first used and are hidden when they have no
  published posts (Q1.16 A).
- **RSS/Atom, sitemap/robots, SEO/OG meta and full-text search** are all in
  v1 (Q1.17 A+B+C+D).
- **7-day sliding server-side session**, with a login rate limit of 5 failed
  attempts per 15 min per IP (Q1.18 A).
- **WCAG 2.2 AA, responsive to 360 px, English UI** (Q1.19 A), **plus a
  light/dark mode switch**. This is a scope **addition**: the brief listed
  "theming beyond the single dark theme" as a non-goal and Q1.21 confirmed
  "no light mode", but the explicit Q1.19 answer is the more specific one and
  wins. So v1 ships **two themes, dark by default**, and both must meet AA
  (FA-6).
- **Caddy + Let's Encrypt on your own domain; nightly local backups (14 days)
  plus an off-site copy to object storage** (Q1.20 A+Y). The object-storage
  provider is chosen in Phase 2; creating the bucket needs your approval in
  Phase 6.
- **Analytics, scale and the non-goals list confirmed** (Q1.21), except for
  light mode, as above.

---

## 5. Summary

Bookshelf v1 is a personal blog with one admin, served from one container
on a small VPS (Python 3.13, SQLite, local media disk, Caddy for HTTPS).
Guests read published posts by section, by tag, through full-text search
and through an RSS/Atom feed, in a content-first UI with a dark theme (the
default) and a light theme they can switch to. The admin logs in with a
username and password set in environment variables, manages sections
(Uncategorized is built in) and writes posts in a WYSIWYG editor that
stores sanitized HTML, with drafts, tags, a cover image, basic tables,
highlighted code blocks and uploaded images (downscaled, metadata
stripped). Posts can also be imported from a Markdown file or a zip of
Markdown and images. The DB and media are backed up nightly, on the server
and off-site.

## 6. Roles & permissions matrix

| Action | Guest | Admin |
|---|:-:|:-:|
| View home, section, tag, search pages (published posts only) | ✅ | ✅ |
| Read a published post | ✅ | ✅ |
| Read / preview a draft post | ❌ (404) | ✅ |
| RSS/Atom feed, sitemap, robots.txt | ✅ | ✅ |
| Switch light/dark theme | ✅ | ✅ |
| Log in / log out | (log in) | ✅ |
| Open any `/admin` page | ❌ → login | ✅ |
| Create / edit / rename / reorder / delete sections (not Uncategorized) | ❌ | ✅ |
| Create / edit / publish / unpublish / delete posts | ❌ | ✅ |
| Upload images | ❌ | ✅ |
| Import Markdown / zip | ❌ | ✅ |
| Edit tags (via a post) | ❌ | ✅ |

The server enforces every ❌. Hiding UI is not access control.

## 7. Functional requirements

### Reading (guest)

**FR-1 — Home page.**
- Given published posts in several sections, when a guest opens `/`, then
  they see the 10 most recent published posts across all sections, newest
  first by published date. Each item shows title, published date, section,
  tags, summary and cover thumbnail (if set).
- Given more than 10 published posts, when the guest follows "Older posts",
  then `/?page=2` shows the next 10. An out-of-range page returns 404.
- Given drafts exist, when the guest opens `/`, then no draft appears.

**FR-2 — Post page.**
- Given a published post with slug `s`, when a guest opens `/posts/s`, then
  they see title, published date, section (linked), tags (linked), cover
  image and the rendered body.
- Given a draft post, or no post, with slug `s`, when a guest opens
  `/posts/s`, then they get a 404 page. The response does not reveal
  whether a draft exists.

**FR-3 — Section page.**
- Given section slug `x`, when a guest opens `/sections/x`, then they see
  its name, description and published posts in the FR-1 list format,
  paginated at 10.
- Given an unknown section slug, when opened, then 404.

**FR-4 — Tag page.**
- Given tag slug `t` with at least one published post, when a guest opens
  `/tags/t`, then they see the published posts with that tag in the FR-1
  list format, paginated at 10.
- Given a tag with no published posts, or an unknown tag, when opened, then
  404, and that tag is not linked anywhere on guest pages.

**FR-5 — Dynamic navigation.**
- Given the admin adds, renames, reorders or removes a section, when any
  page next loads, then the navigation lists the current sections in display
  order, with no restart or redeploy.
- Given Uncategorized has no published posts, when a guest views the
  navigation, then Uncategorized is not shown. Given it has at least one,
  then it is shown.

**FR-6 — Full-text search.**
- Given published posts, when a guest submits a query at `/search?q=…`,
  then they see matching published posts (title, summary, body text and
  tags searched), best match first, paginated at 10.
- Given a word that appears only in a draft, when searched, then that
  draft does not appear.
- Given an empty query, then the search page shows the search form only.
  Given no matches, then it shows "No results".
- Given a post is published, edited, unpublished or deleted, when a
  search follows, then the results reflect the change.

**FR-7 — RSS/Atom feed.**
- Given published posts, when `/feed.xml` is requested, then a valid Atom
  feed of the 20 most recent published posts is returned (title, link,
  published/updated dates, summary). It contains no drafts.

**FR-8 — Sitemap and robots.**
- When `/sitemap.xml` is requested, then it lists the home page, every
  section page, every tag page with published posts and every published
  post. No drafts, no admin URLs.
- When `/robots.txt` is requested, then it disallows `/admin` and points to
  the sitemap.

**FR-9 — SEO / Open Graph meta.**
- Given a published post, when its page is fetched, then it has `<title>`,
  `meta description` (= summary), canonical URL, and `og:title`,
  `og:description`, `og:url`, `og:type=article`, plus `og:image` when it
  has a cover image.
- List pages have a title, a description and a canonical URL.

**FR-10 — Light/dark theme switch.**
- Given a first-time visitor, when any page loads, then the dark theme is
  shown.
- When the visitor uses the theme switch, then the page changes theme
  without a reload, and later visits keep the choice. The choice is stored
  in the browser (`localStorage`), not in a cookie.
- Pages stay readable with JavaScript disabled (dark theme).

### Authentication & authorization

**FR-11 — Admin login.**
- Given `ADMIN_USERNAME` / `ADMIN_PASSWORD` configured, when the correct
  pair is submitted at `/admin/login`, then a server-side session is
  created and the admin is redirected to the admin dashboard.
- Given a wrong password or an unknown username, when submitted, then the
  same generic "Invalid username or password" message is shown in both
  cases, and no session is created.

**FR-12 — Login rate limiting.**
- Given 5 failed login attempts from one IP within 15 minutes, when a 6th
  attempt is made from that IP in that window, then it is rejected with
  HTTP 429, even if the credentials are correct, until the window passes.

**FR-13 — Session lifetime and logout.**
- Given a logged-in admin, when they make a request within 7 days of their
  last activity, then the session stays valid and its expiry moves to 7
  days from now.
- Given 7 days with no activity, when they return, then they must log in
  again.
- When the admin clicks "Log out", then the session is destroyed on the
  server, and the old cookie no longer grants access.

**FR-14 — Credential change invalidates sessions.**
- Given existing admin sessions, when the admin changes `ADMIN_USERNAME` or
  `ADMIN_PASSWORD` and restarts the app, then all existing sessions are
  rejected.

**FR-15 — Admin-route protection and CSRF.**
- Given no valid session, when any `/admin/*` page is requested (except
  the login page), then the guest is redirected to `/admin/login`. Given
  no valid session, when any mutating request (POST/PUT/PATCH/DELETE) is
  sent, then it is rejected (401/403) and nothing changes.
- Given a valid session, when a mutating request lacks a valid CSRF token,
  then it is rejected with 403 and nothing changes.
- The guard is default-deny: an admin route added without protection fails
  the authorization test table.

### Sections (admin)

**FR-16 — Create section.**
- When the admin submits a name (required), optional description and
  optional slug, then the section is created. The slug defaults to the
  slugified name, and the section is placed at the end of the display
  order.
- Given a name or slug already in use, when submitted, then a validation
  error is shown and nothing is created.

**FR-17 — Edit / rename section.**
- When the admin changes a section's name, slug or description, then it is
  saved, and navigation and the section page show the new values. Given
  the slug changed, then `/sections/<new>` works, `/sections/<old>`
  returns 404, and post URLs are unaffected.

**FR-18 — Reorder sections.**
- When the admin changes the display order, then the navigation and the
  admin section list follow the new order.

**FR-19 — Delete section.**
- Given a section with N posts, when the admin asks to delete it, then a
  confirmation says "N posts will be moved to Uncategorized". When
  confirmed, then the section is deleted and its posts (drafts included)
  are moved to Uncategorized with their slugs and URLs unchanged.
- Given the Uncategorized section, then it cannot be deleted or renamed
  (the server rejects the attempt). It can be reordered and its
  description edited.

### Posts (admin)

**FR-20 — Compose post.**
- When the admin opens "New post", then a WYSIWYG editor supports:
  paragraphs, headings (H2–H4), bold, italic, strikethrough, inline code,
  links, bulleted/numbered lists, blockquotes, horizontal rule, basic tables
  (header row, column alignment, no merged cells), images (with alt text),
  and code blocks with a chosen language.
- When the admin saves with a title (required), section (defaults to
  Uncategorized), optional summary, optional cover image and optional tags,
  then the post is stored as a **draft**. The slug defaults to the
  slugified title and can be edited.
- Given a slug already in use, when saving from the editor, then a
  validation error is shown. Auto-suffixing applies to import only
  (FR-30).

**FR-21 — Edit post.**
- When the admin edits and saves any field of an existing post, then the
  changes are stored and `updated_at` changes. Given the post is
  published, then guests see the change on the next load.

**FR-22 — Publish / unpublish.**
- Given a draft, when the admin publishes it, then it becomes visible to
  guests. `published_at` is set to now on first publication, or to the
  date from import front matter if one was given (FA-8).
- Given a published post, when the admin unpublishes it, then it is a
  draft again and guest requests to its URL return 404. On republishing,
  `published_at` is kept (FA-8).

**FR-23 — Delete post.**
- When the admin deletes a post and confirms, then the post, its tag links
  and the uploaded images used only by that post are removed. Its URL then
  returns 404.

**FR-24 — Admin post list and draft preview.**
- When the admin opens the post list, then they see all posts (drafts and
  published) with title, status, section and updated date, newest first,
  paginated.
- Given a draft, when the admin opens its URL while logged in, then they
  see it rendered as guests would, with a "Draft" marker.

**FR-25 — Tags.**
- When the admin enters tags on a post, then unknown tags are created (the
  name is trimmed, the slug is a lower-case slug) and known tags are
  reused, matched case-insensitively.
- Given a tag no longer used by any published post, then it is not shown
  on any guest page (FR-4). Tags left with no posts at all are removed
  automatically.

**FR-26 — Content sanitization.**
- When a post body is saved (by the editor or by import), then the HTML is
  sanitized against the allow-list of elements and attributes implied by
  FR-20. `<script>`, `<iframe>`, `<style>`, `on*` attributes, `style`
  attributes, and `javascript:`/`data:` URLs in links are removed before
  storage.
- Given a stored body, when it is rendered, then it is output as stored. No
  other user-supplied text (title, summary, tags) is ever rendered without
  escaping.
- External links get `rel="noopener noreferrer"`.

### Media (admin)

**FR-27 — Image upload.**
- When the admin uploads an image (in the editor or as a cover), then it
  is accepted only if its file signature is JPEG or PNG and it is ≤ 10 MB.
  Anything else is rejected with a clear message and nothing is stored.
- Given an accepted image, then it is downscaled to ≤ 1600 px on the long
  edge (smaller images are not upscaled), re-encoded in its own format,
  stripped of EXIF/metadata, stored under a generated name, and served from
  `/media/<name>` with a correct `Content-Type`.
- Given an image in a post body, when the post is rendered, then it fits
  the content column at any width (no horizontal scroll).

### Markdown import (admin)

**FR-28 — Import a single Markdown file.**
- When the admin uploads a UTF-8 `.md` file, then a post is created from
  it. Markdown (GFM: tables, fenced code with language, links, images) is
  converted to HTML and sanitized (FR-26).
- Front matter maps as follows: `title`, `slug`, `section` (section name or
  slug), `summary`, `tags` (list), `date` (→ `published_at`), `status`
  (`draft`|`published`, default `draft`), `cover` (image path inside a zip,
  or none).
- Given no `title`, then the title is the first `# heading` (which is then
  removed from the body), or else the file name.
- After import, the admin is taken to the new post's editor with a summary
  of any warnings.

**FR-29 — Import a zip with images.**
- When the admin uploads a `.zip` containing exactly one `.md` file and
  JPEG/PNG images, then each relative image reference in the Markdown is
  processed as an upload (FR-27) and rewritten to its `/media/…` URL.
  External image URLs are left as they are.
- Given a relative image path not present in the zip, or an invalid image,
  then the import still succeeds. The reference is left as a missing image
  and listed in the warnings.
- Given a zip with zero or several `.md` files, path-traversal entries,
  more than 100 entries, an uncompressed size over 100 MB, or a total
  upload over 50 MB, then the import is rejected and nothing is created
  (FA-9).

**FR-30 — Slug clash on import.**
- Given the target slug `s` already exists, when importing, then the post
  is created with `s-2` (or the next free suffix), and the result says so.

**FR-31 — Malformed import.**
- Given a file that is not `.md`/`.zip`, is not UTF-8, has invalid YAML
  front matter, or has a front-matter field of the wrong type, when
  imported, then a clear error naming the problem is shown and nothing is
  created.

**FR-32 — Unknown section on import.**
- Given front matter names a section that does not exist, when imported,
  then the post goes to Uncategorized and a warning names the unknown
  section. No section is created.

### Operations

**FR-33 — Health check.**
- When `/healthz` is requested, then it returns 200 if the app can query
  the DB and write to the media directory, otherwise 503. It exposes no
  internal details.

**FR-34 — Error pages.**
- When a page is not found or an unexpected error occurs, then a themed 404
  or 500 page is shown. A 500 page shows no stack trace or internals.

**FR-35 — Backups.**
- Every night a job writes a consistent SQLite snapshot and a media
  archive, keeps local copies for 14 days, and uploads them to the agreed
  object storage.
- Given a backup, when the documented restore procedure is followed on a
  fresh host, then the site comes back with all posts, sections, tags and
  images.

## 8. Non-functional requirements

- **NFR-1 Performance**: at the FA-3 scale on a 1 vCPU / 1 GB VPS, guest
  pages have server time p95 < 200 ms and search p95 < 500 ms. Guest pages
  load no third-party resources. Page JS beyond the theme switch is limited
  to the admin editor and code highlighting.
- **NFR-2 Security — authn/session**: the admin password is compared in
  constant time against a hash computed at startup. Session cookie is
  `HttpOnly`, `Secure`, `SameSite=Lax`, with a random session ID that is
  rotated on login. CSRF tokens are required on every mutating request.
  Login is rate-limited (FR-12).
- **NFR-3 Security — content & transport**: HTML is sanitized on save
  (FR-26). Uploads are validated by file signature (FR-27) and zip input
  is hardened (FR-29). All SQL is parameterized. HTTPS only (HSTS), with a
  strict Content-Security-Policy (no inline scripts, no third-party
  origins), `X-Content-Type-Options: nosniff`, and `frame-ancestors
  'none'`.
- **NFR-4 Security — secrets**: no secrets in the repo or in logs. The
  admin password exists only in the environment file (root-only, mode
  600). `.env.example` holds placeholders. Passwords, session IDs and CSRF
  tokens are never logged. Accepted risk: the password is stored in
  plaintext in the host env (Q1.8 B).
- **NFR-5 Accessibility**: WCAG 2.2 AA in **both** themes. Body/muted text
  contrast ≥ 4.5:1, large text and UI components ≥ 3:1. Fully keyboard
  navigable with visible focus. Semantic landmarks and headings. Alt text
  required on uploaded images.
- **NFR-6 Responsiveness**: usable from 360 px to desktop widths with no
  horizontal page scroll. Wide tables and code blocks scroll inside their
  own box.
- **NFR-7 Availability & durability**: a single instance that restarts
  automatically on crash or reboot. Brief downtime (≤ 1 min) during a
  deploy is acceptable (FA-7). RPO ≤ 24 h (nightly backup). RTO ≤ 4 h by
  following the documented restore.
- **NFR-8 Cost**: VPS around $4–6/month plus object storage under
  $1/month. No other paid services.
- **NFR-9 Privacy**: no analytics, tracking or third-party scripts. The only
  cookie is the admin session cookie (the theme choice is in
  `localStorage`). Access logs are kept only as long as log rotation
  keeps them.
- **NFR-10 Maintainability**: Python ≥ 3.13, pinned dependencies, lint +
  format + type-check + tests in CI, and a README that lets a clean clone
  run locally.
- **NFR-11 Browser support**: the last 2 versions of Chrome, Firefox, Safari
  and Edge, desktop and mobile (FA-10).
- **NFR-12 Language**: UI text in English. Content in any language (UTF-8
  throughout, including slugs made from non-ASCII titles, which are
  transliterated).

## 9. Non-goals for v1 (owner-confirmed, Q1.21)

- OIDC / social login (only the seam is designed; see §10)
- Roles beyond Admin/Guest; more than one admin; guest accounts or
  registration
- A password change/reset UI (credentials are changed in env, then restart)
- Comments, likes, view counts, newsletters, analytics of any kind
- Multi-author, editorial review, version history
- Scheduled publishing
- Themes beyond the agreed **dark (default) + light** pair
- Native mobile apps
- Markdown export / round-trip
- Batch (multi-file) Markdown import
- Video/other embeds, math, footnotes, callouts, merged table cells
- Multiple image sizes / `srcset`; keeping original uploads
- Manual post ordering (lists are always by date)
- Per-section feeds (site-wide feed only, FA-11)
- An i18n framework or translated UI

## 10. Future considerations (and the constraint each puts on v1)

- **OIDC login**: identity checking sits behind a single authentication
  seam (one function/module that turns a login into "this is the Admin").
  Sessions store an identity, not a password-derived value, so a second
  login method can create the same session. Route guards check the
  *session role* and never call the password check directly.
- **More than one admin / DB-stored users**: keep "who is admin" in the
  auth seam, not scattered `username == env` checks, so moving credentials
  from env into a table touches one place.
- **Scheduled publishing**: visibility is decided by one "is published"
  predicate (status + `published_at`), used by every guest query, the feed,
  the sitemap and search. Adding "and `published_at` ≤ now" later is then a
  one-line change.
- **Markdown export**: the canonical format is HTML, so export would be an
  HTML→Markdown converter. The sanitizer allow-list stays small so that
  this stays feasible.
- **Larger scale**: plain SQL against SQLite, through a migration tool, so
  moving to Postgres is possible. Search uses FTS5 behind one search
  function.
- **Responsive images (`srcset`)**: media is stored under generated names
  through one media module, so more sizes could be added later without
  touching posts.

## 11. Q&A log

| Q | Topic | Answer |
|---|---|---|
| Q1.1 | Tech stack constraint | **A** — Python 3.13+ is binding |
| Q1.2 | Canonical content format | **B** — sanitized HTML, WYSIWYG editor |
| Q1.3 | Content-management scope | **B** — create/edit/delete + draft/published |
| Q1.4 | Admin accounts & bootstrap | **C** — credentials from env vars (one admin) |
| Q1.5 | Post↔section & removal | **C** — one section per post; posts move to built-in Uncategorized |
| Q1.6 | Images | **A** — uploaded, local disk (thumbnails → Q1.14) |
| Q1.7 | Hosting | **A** — small VPS, single container, SQLite + local disk (volume figures not given → FA-3) |
| Q1.8 | Admin credential format | **B** — username + plaintext password in env (risk accepted) |
| Q1.9 | Post fields | **C** — minimal + summary + cover image + tags |
| Q1.10 | Rich content extras | **A** — code blocks with syntax highlighting (tables basic → FA-5) |
| Q1.11 | URLs & sections | **A** — `/posts/<slug>`, `/sections/<slug>`; name, slug, description, order (Uncategorized hidden when empty → FA-5) |
| Q1.12 | Import scope | **A** — single file, optional YAML front matter (unknown section → Uncategorized + warning, FA-5) |
| Q1.13 | Import images / slug clash | **B + Y** — `.zip` bundle with images; auto-suffix slug |
| Q1.14 | Upload limits / resize / export | JPEG + PNG only, ≤ 10 MB; "resized to fit the frame" (clarified in Q1.15); no Markdown export |
| Q1.15 | Image resizing | **B** — downscale to ≤ 1600 px at upload, re-encode, strip EXIF; original not kept |
| Q1.16 | Reader pages / tags | **A** — home = latest across sections, 10/page; tags created inline, hidden when unused |
| Q1.17 | Discovery | **A + B + C + D** — Atom feed, sitemap/robots, SEO/OG meta, full-text search |
| Q1.18 | Sessions | **A** — server-side, 7-day sliding; 5 failures / 15 min / IP → 429 |
| Q1.19 | Responsive / a11y / language | **A + switchable light/dark mode** — WCAG 2.2 AA, 360 px, English UI (light mode added to scope) |
| Q1.20 | HTTPS / backups | **A + Y** — own domain + Caddy/Let's Encrypt; nightly local (14 d) + off-site object storage |
| Q1.21 | Analytics, scale, non-goals | **Confirmed** (light mode is no longer a non-goal, per Q1.19) |

## 12. Flagged assumptions

- **FA-1**: The `prompts/tasks/1-build-app.md` phase process (Phases 1–6
  with approval gates) is followed rather than the generic `/task`
  spec→plan→execute flow. The task file is the more specific prompt, so it
  takes precedence (per `prompts/prompt.md`). The plan file
  `1-build-app.plan.md` is produced in Phase 3 as specified.
- **FA-2**: Requirement docs live under `docs/` as the task specifies.
- **FA-3**: Expected scale is < 1,000 visitors/day and < 1,000 posts
  (Q1.7's figures were not given). A much higher figure would revisit SQLite
  and single-instance hosting.
- **FA-4**: The post slug is generated from the title, can be edited by the
  admin, and is unique across all posts.
- **FA-5**: Q1.10–Q1.12 were answered with a bare letter, so I took my
  recommendation for each sub-question: basic tables (no merged cells);
  Uncategorized hidden from the navigation while it is empty; an unknown
  front-matter `section` falls back to Uncategorized with a warning (no
  auto-create). Say so if any of these is wrong.
- **FA-6**: Light mode: dark is the default for first-time visitors (it is
  not taken from the OS `prefers-color-scheme` setting, keeping the brief's
  "dark background" identity). The choice is stored in `localStorage`, so
  no new cookie is added.
- **FA-7**: Brief downtime (≤ 1 min) during a deploy is acceptable for a
  personal blog. True zero-downtime would need two instances or a swap.
- **FA-8**: `published_at` is set on first publish and kept through
  unpublish/republish. A front-matter `date` sets it on import.
- **FA-9**: Zip import limits: 50 MB upload, 100 entries, 100 MB
  uncompressed, exactly one `.md`.
- **FA-10**: Browser support: the last 2 versions of the major evergreen
  browsers.
- **FA-11**: The feed is site-wide only (per-section feeds were "optional"
  in Q1.17 A and are left out). The feed holds the 20 latest posts.
- **FA-12**: Front matter `status: published` publishes on import;
  otherwise imports are drafts. Admin-authored HTML is still sanitized
  (defence in depth, in case the session is compromised).
- **FA-13**: The editor's slug clash is a validation error; auto-suffixing
  applies only to import (Q1.13 Y was asked in the import context).
