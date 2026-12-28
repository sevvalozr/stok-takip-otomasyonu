#!/bin/sh
# Ölçüm toplayıcısı: yalnızca sistem istatistiklerini görür, müşteri tablolarını okuyamaz.
set -eu
psql -v ON_ERROR_STOP=1 -U postgres -v pw="$MONITOR_DB_PASSWORD" <<'SQL'
CREATE ROLE stok_monitor LOGIN NOSUPERUSER NOBYPASSRLS CONNECTION LIMIT 5 PASSWORD :'pw';
GRANT pg_monitor TO stok_monitor;
GRANT CONNECT ON DATABASE stok_takip TO stok_monitor;
SQL
