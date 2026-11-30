#!/bin/sh
# Restore a snapshot into /restore (mounted read-write by the operator; see RUNBOOK.md).
# Usage: restore.sh [snapshot-id|latest] [repo]   (repo defaults to the local repository)
set -eu
SNAPSHOT="${1:-latest}"
REPO="${2:-${RESTIC_LOCAL_REPOSITORY:-/backups/restic}}"
TARGET=/restore
mkdir -p "$TARGET"
restic -r "$REPO" restore "$SNAPSHOT" --host bookshelf --target "$TARGET"
echo "restore: files written under $TARGET (tmp/snap/db.sqlite3 and source/media/)"
