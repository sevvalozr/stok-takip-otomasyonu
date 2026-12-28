#!/bin/sh
# Açık olan deneme kurulumuna yük bindirir: sh tests/load/run.sh [capacity]
# Canlı veritabanında çalıştırmayın: 100 uydurma firma ekler.
set -eu
cd "$(dirname "$0")/../.."
export MSYS_NO_PATHCONV=1
api=stok-takip-prod-api-1
domain=$(sed -n 's/^DOMAIN=//p' .env.production)
docker volume create stok-takip-load >/dev/null
docker exec -i -e PYTHONPATH=/srv/backend "$api" python - <tests/load/seed.py |
  docker run --rm -i -u 0 -v stok-takip-load:/data --entrypoint sh grafana/k6:2.4.0 -c 'cat >/data/users.json'
docker run --rm -i --network stok-takip-prod_edge --ulimit nofile=65536 \
  --add-host "$domain:172.30.77.10" -v stok-takip-load:/data:ro \
  -e "BASE_URL=https://$domain/api" -e "MODE=${1:-users}" \
  grafana/k6:2.4.0 run --quiet --no-usage-report - <tests/load/load.js
docker volume rm stok-takip-load >/dev/null
