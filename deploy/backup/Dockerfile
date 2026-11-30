FROM restic/restic:0.20.0
RUN apk add --no-cache sqlite tzdata \
    && adduser -D -H -u 10001 -s /bin/sh app
COPY backup.sh restore.sh entrypoint.sh /usr/local/bin/
RUN chmod +x /usr/local/bin/backup.sh /usr/local/bin/restore.sh /usr/local/bin/entrypoint.sh
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
