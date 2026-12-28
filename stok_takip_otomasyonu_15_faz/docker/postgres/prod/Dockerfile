FROM postgres:18.7-alpine
# gosu eski Go kitaplığı taşır; aynı işi gören su-exec onun yerine geçer
RUN apk upgrade --no-cache && apk add --no-cache pgbackrest su-exec \
    && cp /sbin/su-exec /usr/local/bin/gosu
COPY prod/pgbackrest.conf /etc/pgbackrest/pgbackrest.conf
COPY init/01-roles.sh prod/02-monitor.sh /docker-entrypoint-initdb.d/
COPY --chmod=755 prod/backup.sh /usr/local/bin/backup.sh
RUN install -d -o postgres -g postgres /backups /metrics
