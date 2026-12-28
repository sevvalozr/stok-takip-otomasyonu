#!/bin/sh
# CI için .env.example dosyasından rastgele parolalı .env üretir; var olan .env değişmez
set -eu
cd "$(dirname "$0")/../.."
[ ! -e .env ] || exit 0
while IFS= read -r line; do
  case "$line" in
    FIELD_ENCRYPTION_KEYS=*) echo "FIELD_ENCRYPTION_KEYS=k1:$(openssl rand -base64 32)" ;;
    [A-Z]*=degistir) echo "${line%%=*}=$(openssl rand -hex 32)" ;;
    *) printf '%s\n' "$line" ;;
  esac
done <.env.example >.env
