#!/bin/sh
# Nightly backup: consistent SQLite snapshot + media → restic (local + R2), keep 14 daily.
# Exits non-zero on any failure. Set SKIP_REMOTE=1 to back up to the local repo only.
set -eu

log() { echo "backup: $(date -u +%Y-%m-%dT%H:%M:%SZ) $*"; }

LOCAL_REPO="${RESTIC_LOCAL_REPOSITORY:-/backups/restic}"
SNAP=/tmp/snap
rm -rf "$SNAP" && mkdir -p "$SNAP"

log "snapshotting database"
# Run as the app's user (uid 10001) so any -shm/-wal file SQLite creates stays
# usable by the app; the online-backup API only reads the live database.
chown app "$SNAP"
su -s /bin/sh app -c "sqlite3 /source/data/db.sqlite3 \".backup '$SNAP/db.sqlite3'\""
sqlite3 "$SNAP/db.sqlite3" "PRAGMA integrity_check;" | grep -qx ok

backup_to() {
	repo="$1"
	log "backing up to $(echo "$repo" | sed 's#//.*@#//***@#')"
	restic -r "$repo" cat config >/dev/null 2>&1 || restic -r "$repo" init
	restic -r "$repo" backup --host bookshelf --tag nightly "$SNAP" /source/media
	restic -r "$repo" forget --host bookshelf --keep-daily 14 --prune
}

backup_to "$LOCAL_REPO"
if [ "${SKIP_REMOTE:-0}" != "1" ]; then
	: "${RESTIC_R2_REPOSITORY:?RESTIC_R2_REPOSITORY is required (or set SKIP_REMOTE=1)}"
	backup_to "$RESTIC_R2_REPOSITORY"
fi
rm -rf "$SNAP"
log "done"
