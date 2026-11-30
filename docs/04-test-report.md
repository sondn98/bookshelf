# Bookshelf — Test Report (Phase 5)

> Date: 2026-11-30 · Branch `feat/build-app` · Python 3.14.4, Django 6.1.3
> Inputs: `docs/01-requirements.md` (FR/NFR), `docs/03-low-level-design.md` §12 (test plan).
> Every result below comes from an actual run (JUnit XML), not from memory.

## 1. Summary

- **290 / 290 test cases pass**: 279 unit + integration, 11 end-to-end.
- **All 35 functional requirements (FR-1 … FR-35) have at least one passing test** (§4).
- Lint, format check and strict type check are clean, locally and in CI.
- **GitHub Actions CI is green** on commit `76c63c5`, the head that added this report
  (push and pull request): `checks` 32 s, `e2e` 1 m 40 s, within the 12-minute budget (Q3.6).
- Known gaps are listed honestly in §6. The main ones: the off-site R2 upload,
  the Docker Hub publish and real HTTPS haven't run yet, because each needs
  owner credentials or a server.

## 2. Commands run

| Layer | Command | Result |
|---|---|---|
| Lint | `uv run ruff check .` | All checks passed |
| Format | `uv run ruff format --check .` | 75 files already formatted |
| Types | `uv run mypy` (strict, django-stubs) | no issues in 66 source files |
| Unit + integration | `uv run pytest` | **279 passed**, 0 failed, 0 skipped (27.9 s) |
| E2E | stack: `cd deploy && E2E_HTTP_PORT=18080 docker compose --env-file .env.e2e -f docker-compose.yml -f compose.e2e.yml up -d --build --wait` + `exec -T app python manage.py migrate`; then `E2E_HTTP_PORT=18080 uv run pytest tests/e2e` | **11 passed**, 0 failed (17.0 s) |
| Deploy checks | `manage.py check --deploy` with production-like env | no issues (3 silenced on purpose, see `bookshelf/settings.py`) |
| Workflows | `actionlint` (Docker) | 0 errors |
| Release build | `docker buildx build --platform linux/amd64,linux/arm64 .` (no push) | success |
| Fresh clone | clone → `uv sync` → `.env` from `.env.example` → `migrate` → `runserver`; then the full gate in that clone | pages `/`, `/healthz`, `/feed.xml`, `/admin/login/` 200; `/admin/` 302; gate green, 279 passed |
| CI (GitHub) | runs triggered by push / PR of `76c63c5` | `checks` ✅ 0:32 · `e2e` ✅ 1:40 |

E2E ran on port 18080 locally because port 8080 is used by another container
on the dev machine. CI uses 8080 (the default).

## 3. Test layers

| Layer | Tooling | Count | What it covers |
|---|---|---|---|
| Unit | pytest | 152 | config fail-fast, logging redaction, slugs, content pipeline + XSS corpus (25 payloads), editor round-trip fixtures (captured from the real TipTap bundle), media processing, importer parsing, tags, WCAG contrast of every theme token pair, template `|safe` usage |
| Integration | pytest-django, Django test client, real SQLite + FTS5 | 127 | every route: status codes, authz table over **all** URL patterns, auth/session/CSRF, sections, posts, uploads, import, search, feed, sitemap, security headers, cookies, health |
| E2E | pytest-playwright (Chromium) + axe-core 4.14.1 | 11 | the real image behind Caddy via compose: compose → publish → guest reads; Markdown import; theme switch and no-JS; 360 px layout; axe in both themes on guest, admin and post pages; backup → restore round-trip |

## 4. FR → test traceability

Generated from the JUnit results (`×n` = parametrized cases, all passing).

| Requirement | Tests | Result |
|---|---|---|
| FR-1 Home page | `test_public::test_home_lists_latest_published_10`<br>`test_public::test_home_pagination_and_404`<br>`test_public::test_home_excludes_drafts`<br>`test_public::test_home_empty_is_200` | ✅ pass |
| FR-2 Post page | `test_public::test_post_page_renders_fields`<br>`test_public::test_draft_404_for_guest`<br>`test_public::test_unknown_post_404`<br>`test_public::test_post_title_is_escaped` | ✅ pass |
| FR-3 Section page | `test_public::test_section_page_lists_published`<br>`test_public::test_unknown_section_404` | ✅ pass |
| FR-4 Tag page | `test_public::test_tag_page`<br>`test_public::test_tag_without_published_posts_404` | ✅ pass |
| FR-5 Dynamic navigation | `test_sections::test_nav_reflects_add_rename_reorder_delete`<br>`test_sections::test_uncategorized_hidden_when_empty` | ✅ pass |
| FR-6 Search | `test_search::test_search_finds_published_by_title_body_tag`<br>`test_search::test_search_excludes_drafts`<br>`test_search::test_search_reflects_edit_unpublish_delete`<br>`test_search::test_search_diacritics_insensitive`<br>`test_search::test_search_empty_and_no_results`<br>`test_search::test_search_query_syntax_is_neutralized` ×8 | ✅ pass |
| FR-7 Atom feed | `test_feeds::test_atom_feed_valid_20_latest_no_drafts` | ✅ pass |
| FR-8 Sitemap & robots | `test_feeds::test_sitemap_contents`<br>`test_feeds::test_robots_txt` | ✅ pass |
| FR-9 SEO / Open Graph | `test_public::test_post_meta_og_tags`<br>`test_public::test_post_og_image_when_cover`<br>`test_public::test_list_meta_canonical` | ✅ pass |
| FR-10 Theme switch | `test_guest::test_theme_toggle_persists`<br>`test_guest::test_no_js_is_dark_and_hides_toggle`<br>`test_contrast::test_contrast` ×36 | ✅ pass |
| FR-11 Admin login | `test_auth::test_login_success`<br>`test_auth::test_login_wrong_password`<br>`test_auth::test_login_unknown_user_same_message`<br>`test_auth::test_login_redirects_to_safe_next_only` | ✅ pass |
| FR-12 Login rate limit | `test_auth::test_rate_limit_429_after_5_failures_even_with_correct_password`<br>`test_auth::test_rate_limit_window_expires`<br>`test_auth::test_rate_limit_uses_forwarded_ip_only_when_trusted`<br>`test_auth::test_successful_login_clears_failures` | ✅ pass |
| FR-13 Session & logout | `test_auth::test_session_cookie_attributes_and_sliding_expiry`<br>`test_auth::test_session_expired_requires_login`<br>`test_auth::test_session_id_rotated_on_login`<br>`test_auth::test_logout_invalidates_session`<br>`test_auth::test_logout_requires_post` | ✅ pass |
| FR-14 Credential change | `test_auth::test_credential_change_invalidates_sessions` | ✅ pass |
| FR-15 Route protection & CSRF | `test_authz_table::test_every_admin_route_denies_anonymous_get` ×14<br>`test_authz_table::test_every_admin_route_denies_anonymous_post` ×14<br>`test_authz_table::test_public_routes_reject_mutations` ×9<br>`test_authz_table::test_route_table_is_not_empty`<br>`test_auth::test_csrf_rejected_on_every_admin_post`<br>`test_admin::test_guest_cannot_reach_admin` | ✅ pass |
| FR-16 Create section | `test_sections::test_create_section`<br>`test_sections::test_create_duplicate_rejected` | ✅ pass |
| FR-17 Rename section | `test_sections::test_rename_changes_slug_old_404_posts_unaffected` | ✅ pass |
| FR-18 Reorder sections | `test_sections::test_move_up_down` | ✅ pass |
| FR-19 Delete section | `test_sections::test_delete_moves_posts_to_uncategorized`<br>`test_sections::test_confirm_shows_count`<br>`test_sections::test_system_section_cannot_be_deleted_or_renamed`<br>`test_models::test_single_uncategorized_system_section` | ✅ pass |
| FR-20 Compose post | `test_posts::test_create_draft_defaults`<br>`test_posts::test_create_and_publish`<br>`test_posts::test_slug_clash_form_error`<br>`test_posts::test_title_without_slug_chars_gets_fallback_slug`<br>`test_content::test_editor_roundtrip_fixtures` ×2<br>`test_admin::test_compose_table_code_image_publish_guest_sees` | ✅ pass |
| FR-21 Edit post | `test_posts::test_edit_updates_fields_and_updated_at` | ✅ pass |
| FR-22 Publish / unpublish | `test_posts::test_publish_sets_published_at_once`<br>`test_posts::test_unpublish_hides_and_keeps_date` | ✅ pass |
| FR-23 Delete post | `test_posts::test_delete_removes_post_tags_and_unshared_media` | ✅ pass |
| FR-24 Admin list & draft preview | `test_posts::test_admin_list_shows_all_statuses`<br>`test_posts::test_admin_can_preview_draft` | ✅ pass |
| FR-25 Tags | `test_tags::test_parse_tags_rules`<br>`test_tags::test_parse_tags_limits`<br>`test_posts::test_tags_reused_case_insensitive_and_pruned` | ✅ pass |
| FR-26 Sanitization (XSS) | `test_content::test_xss_corpus_neutralized` ×25<br>`test_content::test_allowlist_preserves_supported_elements`<br>`test_content::test_h1_and_unknown_classes_and_cell_spans_removed`<br>`test_content::test_links_get_rel_and_keep_allowed_schemes`<br>`test_content::test_img_src_restricted` ×5<br>`test_content::test_highlight_cannot_smuggle_markup`<br>`test_content::test_highlight_python_block_and_idempotent`<br>`test_templates::test_safe_filter_only_in_post_body` | ✅ pass |
| FR-27 Image upload | `test_media::test_rejects_non_jpeg_png_by_signature` ×7<br>`test_media::test_rejects_oversize`<br>`test_media::test_rejects_decompression_bomb`<br>`test_media::test_downscales_to_1600_no_upscale`<br>`test_media::test_strips_exif_and_respects_orientation`<br>`test_media::test_stored_name_is_random_and_url`<br>`test_media_upload::test_upload_201_json`<br>`test_media_upload::test_upload_400_json`<br>`test_posts::test_cover_upload_and_remove`<br>`test_posts::test_bad_cover_is_form_error`<br>`test_admin::test_compose_table_code_image_publish_guest_sees` | ✅ pass |
| FR-28 Import .md | `test_importer::test_front_matter_mapping`<br>`test_importer::test_defaults_without_front_matter`<br>`test_importer::test_title_from_h1_or_filename`<br>`test_importer::test_raw_html_in_markdown_escaped`<br>`test_importer::test_unknown_keys_and_slug_normalized_warn`<br>`test_importer::test_date_with_time_and_bom`<br>`test_import::test_import_md_creates_draft`<br>`test_admin::test_import_markdown_post` | ✅ pass |
| FR-29 Import .zip | `test_importer::test_zip_rewrites_image_refs`<br>`test_importer::test_zip_missing_image_warning`<br>`test_importer::test_md_alone_relative_images_warn`<br>`test_importer::test_zip_limits_and_traversal_rejected` ×5<br>`test_importer::test_zip_uncompressed_limit`<br>`test_importer::test_upload_size_limit` | ✅ pass |
| FR-30 Import slug clash | `test_import::test_slug_clash_suffix` | ✅ pass |
| FR-31 Malformed import | `test_importer::test_malformed_inputs_rejected` ×12<br>`test_import::test_rejected_import_creates_nothing` | ✅ pass |
| FR-32 Unknown section on import | `test_import::test_unknown_section_falls_back_with_warning` | ✅ pass |
| FR-33 Health check | `test_health::test_healthz_ok`<br>`test_health::test_healthz_503_when_media_unwritable`<br>`test_health::test_healthz_503_when_db_unavailable` | ✅ pass |
| FR-34 Error pages | `test_public::test_themed_404_500_no_traceback` | ✅ pass |
| FR-35 Backups | `test_backup::test_backup_then_restore_roundtrip` | ✅ pass |

## 5. Non-functional checks

| NFR | Evidence | Result |
|---|---|---|
| NFR-1 Performance | Request log durations on the local stack: ~10–15 ms for guest pages; no third-party resources (CSP `default-src 'self'`). No load test (see §6). | ✅ partial |
| NFR-2 Auth/session security | `test_auth` (cookie `HttpOnly`/`SameSite=Lax`/7-day sliding, ID rotation, constant-time check, rate limit), `test_security_headers::test_login_page_uses_session_csrf_no_csrftoken_cookie` | ✅ |
| NFR-3 Content & transport | XSS corpus, `test_security_headers::test_security_headers_on_pages` (strict CSP, nosniff, DENY, COOP, Referrer-Policy), `test_hsts_when_secure`, `test_no_inline_scripts_in_pages`; image signature/bomb/EXIF tests; zip traversal/limit tests; e2e: Caddy serves `/media` with `nosniff`; the CSP really does block injected scripts (seen when axe needed `bypass_csp`) | ✅ |
| NFR-4 Secrets | `test_config` (fail fast, values never echoed), `test_logging::test_sensitive_extra_keys_are_redacted`; repo/history/image audit: no real credentials (only labelled test/build dummies) | ✅ |
| NFR-5 Accessibility (WCAG 2.2 AA, both themes) | `test_contrast` (all 18 token pairs × 2 themes), `test_a11y` axe: no serious/critical violations on home, search, login, admin list/editor/sections/import and a published post with table + code, in dark and light | ✅ (automated only) |
| NFR-6 Responsive | `test_guest::test_mobile_360_no_horizontal_scroll` | ✅ |
| NFR-7 Availability & durability | healthcheck + `restart: unless-stopped`; `test_health`; e2e backup → restore round-trip (local restic repo) | ✅ partial (R2 not run) |
| NFR-8 Cost | design only (one VPS + R2) | n/a |
| NFR-9 Privacy | `test_security_headers::test_guests_get_no_cookies` (no cookie on any guest page), theme in `localStorage` (`test_theme_toggle_persists` asserts no cookies) | ✅ |
| NFR-10 Maintainability | pinned deps (`uv.lock`, exact npm pins), CI gates green, fresh-clone run | ✅ |
| NFR-11 Browsers | Chromium only | ⚠ partial |
| NFR-12 Language/UTF-8 | slug transliteration (Vietnamese), diacritic-insensitive search | ✅ |

## 6. Known gaps (not hidden, not skipped)

1. **Off-site backup to R2 not exercised.** FR-35 is verified against the
   local restic repository only; the R2 upload needs your bucket and keys.
   First check after setup: `docker compose exec backup backup.sh`, then
   `restic -r "$RESTIC_R2_REPOSITORY" snapshots`.
2. **Docker Hub publish not run.** `release.yml` passes actionlint and the
   multi-arch build succeeds locally, but a real run needs the
   `DOCKERHUB_*` secrets and a `v*` tag.
3. **No real deployment / HTTPS.** E2E uses Caddy on plain HTTP. Let's
   Encrypt issuance, HSTS over real TLS and the full runbook restore into
   live volumes (RUNBOOK §6) have not been run on a server.
4. **Performance (NFR-1) not load-tested.** Only single-user request timings
   were observed; there's no p95 measurement on a 1 vCPU VPS.
5. **Browsers (NFR-11).** Only Chromium is automated; Firefox/Safari/Edge are
   untested.
6. **Accessibility is automated only.** axe catches about a third to a half of
   WCAG issues; no manual screen-reader or keyboard-only walkthrough was done.
7. **Session expiry** is tested by moving the DB expiry date, not by waiting 7 days.
8. **Editor cosmetic CSP noise.** TipTap sets inline `style` on table columns
   in the editor; the CSP blocks those styles (column widths only) and the
   server strips them. It has no functional effect.

## 7. Defects found by testing and fixed

| Found by | Defect | Fix |
|---|---|---|
| authz table test | Feed and sitemap answered `POST` with 200 | wrapped in `require_safe` |
| e2e (axe) | Toolbar buttons' accessible names didn't contain their visible labels | visible text = accessible name |
| e2e | Toolbar click stole focus from the editor (typed text lost) | `mousedown` `preventDefault` on toolbar buttons |
| e2e (healthcheck) | Backup container seeded the shared `media` volume as root, so uploads failed | backup mounts under `/source`, starts after `app` |
| e2e | `sqlite3` couldn't snapshot WAL DB through a read-only mount | CR-1 (owner-approved): read-write mount, run as uid 10001 |
| e2e | `integrity_check` failed: slug CHECK regex used `(?:…)`, which the sqlite3 CLI's regexp can't parse | plain group, migration 0004 |
| container run | Gunicorn 27 control socket tried to write read-only `$HOME` | `control_socket_disable = True` |
| CI | Ruff formatted Python inside a pre-existing prompt Markdown file | `prompts/` excluded from Ruff |
| report preparation | a11y test skipped the post page on a fresh stack | test now creates and checks a published post |
