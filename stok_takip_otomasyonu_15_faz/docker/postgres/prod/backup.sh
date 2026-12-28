#!/bin/sh
# Her saat artımlı, her gece tam yedek. Tek seferlik: backup.sh full | backup.sh incr
set -eu

backup() {
  pgbackrest --stanza=main --type="$1" backup || return 1
  # Yedeğin yaşı izlenir; dosya yarım okunmasın diye tek adımda yerine konur
  printf 'backup_last_success_timestamp_seconds %s\n' "$(date +%s)" >/metrics/backup.prom.tmp
  chmod 644 /metrics/backup.prom.tmp
  mv /metrics/backup.prom.tmp /metrics/backup.prom
  echo "$(date -Iseconds) yedek tamam: $1"
}

if [ $# -gt 0 ]; then
  backup "$1"
  exit
fi

until pg_isready -q && pgbackrest --stanza=main stanza-create; do sleep 5; done
# Hiç tam yedek yoksa pgBackRest bunu kendiliğinden tam yedeğe çevirir
backup incr || echo "$(date -Iseconds) YEDEK ALINAMADI"
while true; do
  sleep $((3600 - $(date +%s) % 3600))
  if [ "$(date +%H)" = "02" ]; then type=full; else type=incr; fi
  backup "$type" || echo "$(date -Iseconds) YEDEK ALINAMADI"
done
