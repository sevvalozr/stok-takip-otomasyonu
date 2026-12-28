#!/bin/sh
# Üretim ayarlarını ve parolalarını oluşturur: sh docker/scripts/generate-env.sh stok.example.com admin@example.com
set -eu
cd "$(dirname "$0")/../.."
domain="${1:?alan adı gerekli}"
email="${2:?uyarı e-postası gerekli}"
if [ -e .env.production ]; then
  echo ".env.production zaten var; şifreleme anahtarı kaybolmasın diye üzerine yazılmaz." >&2
  exit 1
fi
secret() { openssl rand -hex 32; }
umask 077
cat >.env.production <<EOF
DOMAIN=$domain
PUBLIC_URL=https://$domain
ALERT_EMAIL=$email

POSTGRES_ADMIN_PASSWORD=$(secret)
OWNER_DB_PASSWORD=$(secret)
APP_DB_PASSWORD=$(secret)
MONITOR_DB_PASSWORD=$(secret)
REDIS_PASSWORD=$(secret)
GRAFANA_PASSWORD=$(secret)
JWT_SECRET_KEY=$(secret)

# DİKKAT: Bu ikisini sunucu dışında da saklayın. Kaybolursa şifreli veriler ve yedekler açılamaz.
FIELD_ENCRYPTION_KEYS=k1:$(openssl rand -base64 32)
BACKUP_PASSWORD=$(secret)

# E-posta hizmetinizin bilgileri
SMTP_HOST=
SMTP_PORT=587
SMTP_STARTTLS=true
SMTP_USERNAME=
SMTP_PASSWORD=
MAIL_FROM=stok-takip@$domain

# İsteğe bağlı: hata takibi
SENTRY_DSN=
EOF
# Gerçek sertifika alınana kadar Nginx'in açılması için geçici sertifika
mkdir -p docker/certs
if [ ! -e docker/certs/fullchain.pem ]; then
  MSYS_NO_PATHCONV=1 openssl req -x509 -newkey rsa:2048 -nodes -days 30 -subj "/CN=$domain" \
    -addext "subjectAltName=DNS:$domain" \
    -keyout docker/certs/privkey.pem -out docker/certs/fullchain.pem 2>/dev/null
fi
echo ".env.production oluşturuldu. SMTP bilgilerini doldurun."
