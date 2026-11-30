# Bookshelf runbook

How to run Bookshelf on one Linux VPS with Docker. Everything here is done by
hand by the owner; nothing in CI touches the server.

**What runs** (`deploy/docker-compose.yml`):

| Service | What it does | Volumes |
|---|---|---|
| `app` | Django + Gunicorn on :8000 (internal only) | `data` (SQLite), `media` (images) |
| `caddy` | HTTPS (Let's Encrypt), reverse proxy, serves `/media/` read-only | `caddy_data`, `caddy_config`, `media:ro` |
| `backup` | nightly `backup.sh`: SQLite snapshot + media → restic (local + R2), 14 daily kept | `data` (read-write, used read-only; see LLD CR-1), `media:ro` (under `/source`), `backups` |

## 1. First install

Requirements: a Linux VPS (≥ 1 vCPU / 1 GB RAM) with Docker Engine and the
compose plugin; ports 80 and 443 open; a domain whose A/AAAA record points to
the VPS.

```bash
# On the VPS
git clone https://github.com/<you>/bookshelf.git && cd bookshelf/deploy
cp .env.example .env && chmod 600 .env
python3 -c "import secrets; print(secrets.token_urlsafe(50))"   # → DJANGO_SECRET_KEY
python3 -c "import secrets; print(secrets.token_urlsafe(24))"   # → RESTIC_PASSWORD
$EDITOR .env   # set every change-me value, BOOKSHELF_IMAGE, domain, R2 settings
```

Store `ADMIN_PASSWORD` and **`RESTIC_PASSWORD` in your password manager**.
Without the restic password, backups cannot be read.

```bash
docker compose pull
docker compose run --rm app python manage.py migrate
docker compose up -d
docker compose ps                     # app should be "healthy"
curl -fsS https://<your-domain>/healthz   # → ok
```

Then log in at `https://<your-domain>/admin/` with `ADMIN_USERNAME` /
`ADMIN_PASSWORD`.

**Cloudflare R2 (off-site backups):** create a bucket (e.g. `bookshelf-backups`)
and an R2 API token scoped to *Object Read & Write* on that bucket only. Put
the account ID and bucket in `RESTIC_R2_REPOSITORY`, and the token's key
pair in `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`. The first backup
initialises the repository.

## 2. Changing the admin password

Edit `ADMIN_PASSWORD` (and/or `ADMIN_USERNAME`) in `.env`, then
`docker compose up -d app`. All existing admin sessions are invalidated.

## 3. Upgrade

```bash
cd bookshelf/deploy
docker compose exec backup backup.sh           # backup before every upgrade
$EDITOR .env                                   # BOOKSHELF_IMAGE=…/bookshelf:X.Y.Z
docker compose pull app
docker compose run --rm app python manage.py migrate
docker compose up -d
curl -fsS https://<your-domain>/healthz
```

Expect a few seconds of downtime while `app` restarts (FA-7).

## 4. Rollback

Set `BOOKSHELF_IMAGE` back to the previous tag in `.env`, then
`docker compose up -d`. Migrations are additive within a minor version, so
older code still works with the newer schema. If a release's notes say it has
a destructive migration, restore the pre-upgrade backup instead (§6).

## 5. Backups

* Schedule: `BACKUP_SCHEDULE` (cron, default 03:00 server time).
* Run now: `docker compose exec backup backup.sh`
* Logs: `docker compose logs backup`
* List snapshots: `docker compose exec backup restic -r /backups/restic snapshots`
  (off-site: `-r "$RESTIC_R2_REPOSITORY"`)

Each snapshot holds `tmp/snap/db.sqlite3` (a consistent online-backup copy)
and `source/media/`.

## 6. Restore

```bash
cd bookshelf/deploy
docker compose stop app caddy

# Restore into a scratch volume; use `latest` or a snapshot id. To restore from R2
# (e.g. on a fresh VPS), pass the repository as the second argument:
docker compose run --rm --no-deps --entrypoint sh -v bookshelf_restore:/restore backup \
  -c 'restore.sh latest "$RESTIC_R2_REPOSITORY"'

# Copy restored files into the live volumes
docker run --rm -v bookshelf_restore:/restore -v bookshelf_data:/data -v bookshelf_media:/media \
  alpine sh -c 'cp /restore/tmp/snap/db.sqlite3 /data/db.sqlite3 && rm -f /data/db.sqlite3-wal /data/db.sqlite3-shm \
    && rm -rf /media/* && cp -a /restore/source/media/. /media/ && chown -R 10001:10001 /data /media'

docker compose up -d
docker volume rm bookshelf_restore
```

Check the site, then log in and spot-check a few posts and images.

## 7. Optional: uptime check

Point a free external uptime monitor at `https://<your-domain>/healthz`
(returns `ok` with 200, or 503 when the DB or media volume is unavailable).

## 8. Logs

`docker compose logs -f app` prints JSON lines (requests, auth events,
errors). Docker's default log rotation applies; to limit the size, set
`"log-opts": {"max-size": "10m", "max-file": "5"}` in
`/etc/docker/daemon.json`.
