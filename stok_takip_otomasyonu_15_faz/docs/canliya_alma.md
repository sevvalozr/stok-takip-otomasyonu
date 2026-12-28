# Canlıya Alma Rehberi

Gerekenler: Ubuntu 24.04 veya Debian 13 sunucu (4 çekirdek, 8 GB bellek, 80 GB disk), bir alan adı ve bir SMTP hizmeti. Komutlar sunucuda, `stok_takip_otomasyonu_15_faz` klasöründe çalıştırılır.

## 1. Sunucuyu hazırla
1. Alan adının DNS `A` kaydını sunucunun IP adresine yönlendir.
2. SSH'ye parola yerine anahtarla girilsin, sistem güncellemeleri kendiliğinden kurulsun.
3. Güvenlik duvarında yalnızca 22, 80 ve 443 portlarını aç.
4. Docker'ı resmî belgesindeki adımlarla kur: https://docs.docker.com/engine/install/

## 2. Ayarları oluştur
```sh
git clone https://github.com/sevvalozr/stok-takip-otomasyonu.git
cd stok-takip-otomasyonu/stok_takip_otomasyonu_15_faz
sh docker/scripts/generate-env.sh stok.example.com sen@example.com
nano .env.production   # SMTP bilgilerini doldur
```
**Hemen yap:** `FIELD_ENCRYPTION_KEYS` ve `BACKUP_PASSWORD` satırlarını sunucu dışında, bir parola yöneticisinde sakla. Kaybolursa şifreli alanlar ve yedekler hiçbir şekilde açılamaz.

## 3. Aç
```sh
alias prod='docker compose --env-file .env.production -f docker-compose.prod.yml -f docker-compose.monitoring.yml'
prod up -d --build --wait
```

## 4. Gerçek sertifikayı al
İlk açılışta geçici sertifika kullanılır ve tarayıcı uyarı verir. Alan adı sunucuyu gösterdikten sonra:
```sh
prod --profile certbot run --rm --entrypoint certbot certbot certonly --webroot -w /acme \
  -d stok.example.com -m sen@example.com --agree-tos --no-eff-email \
  --deploy-hook 'cp -L $RENEWED_LINEAGE/fullchain.pem $RENEWED_LINEAGE/privkey.pem /certs/'
prod exec nginx nginx -s reload
prod --profile certbot up -d certbot   # yenilemeyi bundan sonra kendisi yapar
```
Bu adım ancak gerçek bir alan adıyla çalışır; yerelde denenmedi.

## 5. Yayına çıkmadan denetle
- `https://alan-adın` uyarısız açılıyor, `http://` adresi `https://` adresine gidiyor.
- Kayıt ol, parola sıfırlama e-postası iste ve geldiğini gör.
- Yedek var: `prod exec backup pgbackrest --stanza=main info`
- **Geri yüklemeyi bir kez dene** (bölüm 6), henüz gerçek veri yokken.
- Yük testini sunucuda yinele. Uydurma firma eklediğinden yalnızca gerçek veri girilmeden önce çalıştır, sonra `prod down -v` ile sıfırla: `sh tests/load/run.sh`
- Kişisel verilerin saklama süreleri ve aydınlatma metni için bir KVKK uzmanına danış.

## 6. Yedekler
Her saat artımlı, her gece 02.00'de tam yedek alınır; 14 gün saklanır ve AES-256 ile şifrelenir. İşlem günlüğü en geç 5 dakikada bir yedeğe yazılır, yani en kötü durumda son 5 dakika kaybolur.

```sh
sh docker/scripts/restore.sh                              # en son hale dön
sh docker/scripts/restore.sh "2026-12-27 14:30:00+03"     # belirli bir ana dön
```

**Yedekler aynı diskte durur; disk bozulursa ikisi birden gider.** Canlıda ikinci bir yere de yazılmalıdır. S3 uyumlu bir depolama için `docker-compose.prod.yml` içindeki `x-backup-env` bölümüne şunları ekle, sonra `prod up -d` çalıştır:
```yaml
  PGBACKREST_REPO2_TYPE: s3
  PGBACKREST_REPO2_S3_ENDPOINT: s3.eu-central-1.amazonaws.com
  PGBACKREST_REPO2_S3_REGION: eu-central-1
  PGBACKREST_REPO2_S3_BUCKET: kova-adı
  PGBACKREST_REPO2_S3_KEY: ${S3_KEY:?}
  PGBACKREST_REPO2_S3_KEY_SECRET: ${S3_SECRET:?}
  PGBACKREST_REPO2_PATH: /stok-takip
  PGBACKREST_REPO2_CIPHER_TYPE: aes-256-cbc
  PGBACKREST_REPO2_CIPHER_PASS: ${BACKUP_PASSWORD:?}
  PGBACKREST_REPO2_RETENTION_FULL_TYPE: time
  PGBACKREST_REPO2_RETENTION_FULL: 30
```
pgBackRest saatlik yedeği yalnızca ilk depoya alır. İkincisi için `docker/postgres/prod/backup.sh` içindeki `backup` komutu `--repo=2` ile bir kez daha çalıştırılmalı ve `db`, `backup` servisleri `edge` ağına da bağlanmalıdır. Bu bölüm denenmedi; açınca geri yüklemeyi `--repo=2` ile sınayın.

## 7. İzleme
Panolar internete kapalıdır. Kendi bilgisayarından `ssh -L 3001:127.0.0.1:3001 kullanıcı@sunucu` ile bağlanıp http://localhost:3001 adresini aç; kullanıcı `admin`, parola `.env.production` içindeki `GRAFANA_PASSWORD`. Uyarılar `ALERT_EMAIL` adresine gider. Sunucu tümüyle kapanırsa uyarı da gelmez; `https://alan-adın/api/health` adresini dışarıdan izleyen ücretsiz bir hizmet ekle.

Sentry için hesap açıp proje adresini `SENTRY_DSN` satırına yaz ve `prod up -d` çalıştır. Kişisel veri gönderilmeden silinir.

## 8. Güncelleme
```sh
git pull && prod up -d --build --wait
```
GitHub'daki testler yeşil değilken güncelleme. Yeni sürüm sorun çıkarırsa: `git checkout <önceki commit>` ve aynı komut. Veritabanı şeması da değiştiyse önce yedekten dön. Güncelleme sırasında birkaç saniyelik kesinti olur.
