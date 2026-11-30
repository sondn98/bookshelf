#!/bin/sh
# Runs backup.sh on BACKUP_SCHEDULE with busybox crond (LLD §13).
set -eu
schedule="${BACKUP_SCHEDULE:-0 3 * * *}"
echo "$schedule /usr/local/bin/backup.sh >> /proc/1/fd/1 2>&1" > /etc/crontabs/root
echo "backup: scheduled '$schedule'"
exec crond -f -l 8
