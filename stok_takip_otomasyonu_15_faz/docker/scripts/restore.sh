#!/bin/sh
# Yedekten döner. Son hale: sh docker/scripts/restore.sh
# Belirli bir ana:           sh docker/scripts/restore.sh "2026-12-27 14:30:00+03"
set -eu
cd "$(dirname "$0")/../.."
export MSYS_NO_PATHCONV=1
compose="docker compose --env-file ${ENV_FILE:-.env.production} -f docker-compose.prod.yml ${COMPOSE_EXTRA:-}"

if [ "${CONFIRM:-}" != "evet" ]; then
  printf 'Veritabanının şimdiki hali silinip yedekten yüklenecek. Devam için "evet" yazın: '
  read -r answer
  [ "$answer" = "evet" ] || exit 1
fi
$compose stop nginx api worker maintenance backup db
if [ $# -gt 0 ]; then
  $compose run --rm --no-deps --entrypoint pgbackrest backup --stanza=main --delta \
    --type=time "--target=$1" --target-action=promote restore
else
  $compose run --rm --no-deps --entrypoint pgbackrest backup --stanza=main --delta restore
fi
$compose up -d --wait
echo "Geri yükleme tamamlandı."
