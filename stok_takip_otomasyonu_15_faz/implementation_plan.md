# Faz 15 Uygulama Planı: Canlıya Hazırlık, Yük Testi, Güvenlik ve Yedekleme

**Durum:** Onaylandı ve uygulandı; internete açma adımı sunucu bekliyor. Sonuçlar: `faz15_ozet.md`.
**Varsayım:** Henüz sunucu ve alan adı yok. Her şey hazırlanır ve bu bilgisayarda canlıdaki gibi çalıştırılıp denenir. İnternete açma adımı, sunucu alındığında `docs/canliya_alma.md` ile yapılır.
**Kapsam dışı:** Sunucu, alan adı veya ücretli hizmet satın almak; hesap açmak; birden çok sunucuya yayılma; tarayıcıdaki hataların Sentry'ye gönderilmesi.

## 1. Üretim kurulumu
- Backend ve arayüz için çok aşamalı `Dockerfile`. İmajlar root olmayan kullanıcıyla çalışır, geliştirme araçlarını içermez.
- `docker-compose.prod.yml`: Nginx, arayüz, API, tahmin işçisi, zamanlanmış işler, PostgreSQL, Redis. Dışarıya yalnızca Nginx'in 80 ve 443 portları açıktır. Her servisin bellek sınırı ve sağlık denetimi vardır.
- Migration'lar API'den önce ayrı bir adımda, tablo sahibi rolle çalışır. API bu parolayı hiç görmez.
- Tek alan adı kullanılır: arayüz `/`, API `/api`. Oturum çerezinin yolu buna göre ayarlanabilir olur.
- Üretim parolaları bir komutla üretilir ve `.env.production` dosyasında kalır; GitHub'a gitmez. Geliştirme parolalarıyla üretim açılamaz.

## 2. Güvenlik denetimi
- `pip-audit`, `npm audit` ve imaj taraması (Trivy). Düzeltmesi olan yüksek ve kritik açıklar kapatılır; kalanlar nedeniyle yazılır.
- Nginx: HTTPS'e yönlendirme, TLS 1.2 ve üstü, `HSTS`, `X-Frame-Options`, istek boyutu ve zaman aşımı sınırları. `CSP` mevcut haliyle arayüzden gelir, çünkü her sayfada değişen bir anahtar içerir; Nginx onu bozmadan iletir.
- Gerçek kullanıcı IP'si yalnızca Nginx'ten kabul edilir. Sahte `X-Forwarded-For` ile hız sınırının aşılamadığı sınanır.
- Log maskeleme: parola, anahtar, çerez ve e-posta loglara yazılmaz. Testler bilerek gizli değer göndererek bütün servislerin loglarını tarar.

## 3. Yük testi
- Araç: **k6**. Betikler `tests/load/` içinde.
- **"5.000 eşzamanlı kullanıcı" tanımı:** 5.000 ayrı oturum açık; her biri ortalama 20 saniyede bir istek gönderir (yaklaşık 250 istek/sn). Karışım: panel, ürün listesi, arama, bildirim, stok hareketi, öneriler. Kullanıcılar 100 firmaya dağıtılır.
- Hedef: p95 200 ms altında, hata oranı %1 altında. Ayrıca sınır bulunana kadar yük artırılır ve gerçek kapasite yazılır.
- Ölçülen darboğazlar bu fazda giderilir (süreç sayısı, veritabanı bağlantıları, sorgular). Güvenlik denetimleri hız için gevşetilmez.
- **Sınır:** Yükü üreten araç ile uygulama aynı dizüstü bilgisayarı paylaşır (12 iş parçacığı, 16 GB bellek). Hedef tutmazsa sonuç olduğu gibi yazılır. Canlı sunucuda test yinelenmelidir.

## 4. CI/CD ve izleme
- **GitHub Actions:** her gönderimde backend ve arayüz testleri, tür ve biçim denetimi, tarayıcı testleri, bağımlılık ve imaj taraması. Haftalık güvenlik taraması. Sunucu olmadığı için otomatik yayın adımı eklenmez.
- **Prometheus ve Grafana:** istek sayısı, süre, hata oranı, tahmin görevleri, veritabanı, Redis, sunucu ve yedek yaşı. Hazır bir pano ve uyarı kuralları. Panolar internete açılmaz; firma adı ve kişisel veri içermez.
- **Sentry:** API ve tahmin işçisine eklenir, adresi (`SENTRY_DSN`) verilmezse kapalıdır. Kişisel veri, istek gövdesi ve başlıklar gönderilmeden silinir. Hesabı sen açmalısın; açana kadar yerel bir sahte alıcıyla denenir.

## 5. Yedekleme
- **pgBackRest:** her gün tam, her saat artımlı yedek; ayrıca sürekli işlem günlüğü. Böylece belirli bir dakikaya dönülebilir. Yedekler AES-256 ile şifrelenir, 14 gün saklanır.
- Geri yükleme gerçekten denenir: veri silinir, yedekten dönülür, kayıtlar karşılaştırılır; süre yazılır.
- Yedekler varsayılan olarak aynı makinededir. Diskin bozulmasına karşı canlıda ikinci bir yere (S3 uyumlu depolama) kopyalanmalıdır; ayarı hazır bırakılır.
- `FIELD_ENCRYPTION_KEYS` ve yedek parolası yedeğin içinde değildir, ayrıca saklanmalıdır.

## 6. Kişisel verilerin saklanması
Günlük bir iş, süresi dolanları siler. Önerilen süreler; ayardan değiştirilebilir:

| Kayıt | Süre |
|---|---|
| Denetim kayıtlarındaki IP adresi | 6 ay sonra silinir, kaydın kendisi kalır |
| Denetim kayıtları | 2 yıl |
| Kapanmış veya süresi dolmuş oturumlar | 30 gün |
| Bildirimler | 1 yıl |

Bunlar teknik öneridir, hukuki görüş değildir. Canlıya çıkmadan önce bir KVKK uzmanına danışılmalıdır.

## 7. Doğrulama
- Üretim kurulumu sıfırdan açılır; mevcut tarayıcı testlerinin kritik akışları HTTPS üzerinden, kendinden imzalı deneme sertifikasıyla çalıştırılır.
- Yeniden başlatma, API veya Redis'in ölmesi, tahmin sürerken işçinin kapanması denenir.
- Lighthouse üretim kurulumunda yinelenir. Backend ve arayüz testlerinin tamamı koşulur; Faz 14 sonunda taşınan test yardımcısı da böylece çalışır.
- Koruma kuralları bilerek bozulur: log maskeleme, IP güveni, saklama süresi, yedek şifresi.
- Sonuçlar `faz15_ozet.md` dosyasına yazılır.

## 8. Bilgisayara etkisi
- Üretim denemesi ayrı bir Docker projesidir (`stok-takip-prod`); "Deneme Firma" verisine dokunmaz ve deneme bitince kapatılır.
- Docker imajları için yaklaşık 5 GB disk gerekir. Yük testi sırasında bilgisayar birkaç dakika yavaşlar, geliştirme sunucuları kapatılır.

## 9. Senin yapman gerekenler (canlıya çıkmak için)
1. Sunucu (öneri: 4 çekirdek, 8 GB bellek, Linux) ve alan adı almak.
2. Gerçek e-posta gönderimi için bir SMTP hizmeti seçmek; parola sıfırlama buna bağlıdır.
3. İstersen Sentry hesabı açmak.
4. Şifreleme anahtarlarını ve yedek parolasını güvenli bir yerde saklamak.
