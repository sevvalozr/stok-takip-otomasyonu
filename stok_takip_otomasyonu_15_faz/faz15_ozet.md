# Faz 15 Özeti: Canlıya Hazırlık, Yük Testi, Güvenlik ve Yedekleme

**Durum:** Kurulum hazır ve bu bilgisayarda canlıdaki gibi denendi. **İnternette yayında değil:** sunucu ve alan adı gerekiyor. Adımlar: `docs/canliya_alma.md`.

## Eklenenler
- **Üretim kurulumu:** `docker-compose.prod.yml` ile Nginx, arayüz, API, tahmin işçisi, gece temizliği, PostgreSQL, Redis ve yedekleme tek komutla açılır. Dışarıya yalnızca 80 ve 443 portları açıktır. API, tablo sahibinin parolasını görmez.
- **Güvenlik:** HTTPS zorunlu; `CSP`, `HSTS`, `X-Frame-Options` başlıkları. Gerçek IP yalnızca Nginx'ten kabul edilir. Bütün günlük satırları parola, anahtar ve e-postadan arındırılır.
- **İzleme:** Prometheus, Grafana panosu, 9 uyarı kuralı ve e-posta. Sentry, `SENTRY_DSN` boşken kapalıdır.
- **Yedekleme:** pgBackRest ile her saat artımlı, her gece tam yedek; AES-256 şifreli, 14 gün saklanır. İstenen dakikaya dönülebilir.
- **Kişisel veri:** IP adresi 6 ay, denetim kaydı 2 yıl, kapanmış oturum 30 gün, bildirim 1 yıl sonra silinir. Denetim kayıtlarını 90 günden önce veritabanının sahibi bile değiştiremez (migration `0012`).
- **CI:** `.github/workflows/ci.yml`; her gönderimde testler, taramalar, üretim kurulumu ve geri yükleme denemesi. Her pazartesi yeniden tarar.

## Yük testi (k6, bu dizüstü bilgisayarda)
5.000 açık oturum, her biri ortalama 20 saniyede bir istek, 100 firma, 1,8 milyon satış kaydı:

| Ölçüm | Sonuç | Hedef |
|---|---|---|
| p95 yanıt süresi | **59 ms** | 200 ms |
| p99 yanıt süresi | 168 ms | – |
| Hata | 21.323 istekte 0 | %1 altı |

Sınır: 4 API süreciyle saniyede 250 istek rahat, 500'de yanıtlar saniyelere çıkıyor. 8 süreçle 500 istek rahat (p95 40 ms), 750'de tıkanıyor. Aşırı yükte sistem çökmedi, yavaşladı.

k6'dan önce kendi betiğimle yaptığım, aynı yükteki iki ölçümden biri 71 ms, diğeri 227 ms verdi. Aynı bilgisayardaki başka işler sonucu etkiliyor; canlı sunucuda yinelenmeli.

## Diğer denemeler
| Deneme | Sonuç |
|---|---|
| Backend testleri | 330 geçti |
| Tarayıcı testleri | 25 geçti; 9'u ayrıca üretim kurulumunda HTTPS üzerinden geçti (gerçek tahmin işçisiyle) |
| Arayüz birim testleri | 36 geçti |
| Satışları silip yedekten 1 dakika öncesine dönmek | 31 saniye; ürün, satış ve denetim tabloları birebir aynı |
| Günlük taraması (193.058 satır) | Parola, anahtar, oturum veya e-posta yok |
| 11 koruma kuralı bilerek bozulduğunda | Hepsini testler yakaladı |
| Redis kapalıyken panel | Çalıştı, yavaşladı |
| Tahmin sürerken işçinin ölmesi | Görev en az 5 dakika sonra "yarıda kesildi" oldu |
| API'nin ölmesi | Yeniden başlatılınca yaklaşık 5 saniyede döndü |
| Sentry (sahte alıcı) ve uyarı e-postası (Mailpit) | Ulaştı; kişisel veri yok |

Lighthouse, üretim kurulumu, telefon (3 ölçümün ortancası): giriş 100, stok 91, tahminler 97, ürün tahmini 90, rehber 96. Masaüstünde hepsi 100. Ürün tahmininin bir telefon ölçümü 67, stoğun biri 89 çıktı.

## Denemelerin ortaya çıkardığı ve düzeltilen sorunlar
- API ölçüm klasörü oluşmadığından her istek hata sayılıyordu.
- Nginx'in varsayılan günlüğü adres sorgularını da yazıyordu.
- Sentry kitaplığı sıradan günlük satırlarını süzgeçten geçirmeden gönderiyordu.
- İlk başarısız tahmin uyarı üretmiyordu.
- Nginx varsayılan ayarla 5.000 bağlantıya yetmeyebilirdi; sınır yükseltildi.

## Bilinen açıklar
- **LightGBM CVE-2026-92786, Pillow CVE-2026-137940:** düzeltmesi yok. Dışarıdan model dosyası almadığımız ve ImageMath kullanmadığımız için etkilenmiyoruz.
- Backend imajındaki Debian paketlerinde düzeltmesi yayımlanmamış, yüksek dereceli açıklar var. Konteyner root olmadan, salt okunur ve yetkisiz çalışır. Düzeltme çıkınca haftalık tarama uyarır; imaj yeniden derlenmelidir.
- Diğer imajlarda düzeltmesi olan kritik veya yüksek açık kalmadı.

## Denenmeyenler
- Let's Encrypt sertifikası ve S3'e ikinci yedek: gerçek alan adı ve depolama ister.
- GitHub Actions hattı: ilk kez gönderimde çalışacak.
- Grafana panosunun görünümü; sorguları ve yüklendiği denetlendi. "Boş disk" göstergesi Docker Desktop'ta veri vermez.

## Canlıya çıkmadan önce
1. Sunucu, alan adı ve SMTP hizmeti.
2. `FIELD_ENCRYPTION_KEYS` ve `BACKUP_PASSWORD` değerlerini sunucu dışında saklamak.
3. Yedekleri ikinci bir yere kopyalamak; şu an veritabanıyla aynı diskteler.
4. Saklama süreleri için KVKK uzmanına danışmak.

## Geliştirme ortamıyla ilgili not
Test sırasında yanlışlıkla geliştirme veritabanında "Rehber Kırtasiye" adlı bir deneme firması oluştu. "Deneme Firma" etkilenmedi. Denetim kayıtları silinemediği için firma yerinde bırakıldı.
