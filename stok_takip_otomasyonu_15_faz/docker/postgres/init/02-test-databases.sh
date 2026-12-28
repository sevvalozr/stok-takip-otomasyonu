#!/bin/sh
# Yalnızca geliştirme ve CI içindir; üretim imajına girmez.
set -eu

# `pytest -n 4` için işçi başına ayrı test veritabanı
for name in test test_gw0 test_gw1 test_gw2 test_gw3; do
  psql -v ON_ERROR_STOP=1 -U postgres <<SQL
CREATE DATABASE stok_takip_$name OWNER stok_owner;
REVOKE ALL ON DATABASE stok_takip_$name FROM PUBLIC;
GRANT CONNECT ON DATABASE stok_takip_$name TO stok_app;
SQL
done
