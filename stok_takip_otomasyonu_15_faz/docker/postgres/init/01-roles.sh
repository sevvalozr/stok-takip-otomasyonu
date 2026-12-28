#!/bin/sh
# Yalnızca boş veri dizininde, ilk açılışta çalışır.
# stok_owner: tabloların sahibi, migration çalıştırır. stok_app: API'nin kısıtlı rolü.
set -eu

psql -v ON_ERROR_STOP=1 -U postgres \
  -v owner_pw="$OWNER_DB_PASSWORD" -v app_pw="$APP_DB_PASSWORD" <<'SQL'
CREATE ROLE stok_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'owner_pw';
CREATE ROLE stok_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS PASSWORD :'app_pw';

CREATE DATABASE stok_takip OWNER stok_owner;
REVOKE ALL ON DATABASE stok_takip FROM PUBLIC;
GRANT CONNECT ON DATABASE stok_takip TO stok_app;
SQL
