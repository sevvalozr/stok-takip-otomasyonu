# Faz 11 Uygulama Planı: Arka Plan Görevleri ve Akıllı Sipariş Önerisi

**Durum:** Onaylandı ve uygulandı. Sonuçlar: `faz11_ozet.md`.
**Kapsam dışı:** Ekranlar (Faz 12-13), PDF/Excel sipariş formu (Faz 14), tedarikçi kayıtları ve açık sipariş takibi.

## 1. Dosyalar
| Dosya | İçerik |
|---|---|
| `backend/app/workers/` | Celery uygulaması ve tahmin görevi |
| `backend/app/services/task_service.py`, `routers/tasks.py` | Görev başlatma ve durum sorgulama |
| `backend/app/services/recommendation_service.py`, `routers/recommendations.py` | Sipariş hesabı ve uç noktaları |
| `backend/alembic/versions/0009_*` | `background_tasks` ve `reorder_settings` tabloları (RLS'li), ürüne iki yeni alan |

Yeni paket: `celery 5.7.0` (mevcut Redis istemcisiyle uyumlu).

## 2. Görev kuyruğu
- `POST /forecasts/run` anında `task_id` döndürür; hesap ayrı bir işçi programında çalışır. `Admin` ve `Depo_Sorumlusu` başlatabilir.
- `GET /tasks/{id}`: durum (bekliyor, çalışıyor, tamamlandı, başarısız), yüzde (0-100) ve bulunduğu adım.
- Yüzde, tamamlanan hesap adımlarından gelir; süreye bakarak uydurulmaz.
- Firma başına aynı anda tek tahmin çalışır. İkinci istek, süren görevin `task_id` değerini döndürür.
- Görev durumu Redis'te değil PostgreSQL'de tutulur: firma izolasyonunu RLS sağlar ve Redis yeniden başlayınca geçmiş kaybolmaz. Kuyruğa yalnızca firma ve görev kimliği yazılır.
- **Windows:** Celery'nin çoklu işlem biçimi (`prefork`) denemede görevleri çalıştırmadı, tekli biçimi (`solo`) çalıştı. İşçi `solo` ile açılır; hesap zaten kendi içinde paralel çalışıyor. Aynı anda birden fazla firma için ek işçi açılır.

## 3. Hata ve yeniden deneme
- Geçici hatalarda (veritabanı veya bağlantı) en fazla 3 yeniden deneme: 30, 60 ve 120 saniye arayla. Deneme sayısı durumda görünür.
- Kalıcı hatalarda (ör. satış yok) yeniden denenmez; nedeni kullanıcıya açık bir cümleyle gösterilir, teknik ayrıntı yalnızca günlüğe yazılır.
- İşçi kapanırsa veya Redis kuyruğu silinirse görev sonsuza kadar "çalışıyor" kalmaz: düzenli yaşam sinyali kesilen görev başarısız sayılır ve yeniden başlatılabilir.

## 4. Sipariş önerisi
`GET /recommendations`: aciliyete göre sıralı liste. Her satırda ne zaman, kaç adet ve hesabın dayandığı sayılar bulunur.

| Değer | Hesap |
|---|---|
| Teslim süresi talebi | Tahminin bugünden teslim gününe kadarki toplamı |
| Emniyet stoğu | Üründe girilmişse o; yoksa 1,65 × günlük hata × √teslim süresi (yaklaşık %95 hizmet düzeyi) |
| Sipariş noktası | Teslim süresi talebi + emniyet stoğu |
| Sipariş tarihi | Stoğun sipariş noktasına ineceği ilk gün; şimdiden altındaysa bugün |
| Miktar | EOQ = √(2 × yıllık talep × sipariş maliyeti / yıllık elde tutma maliyeti) |

- Yeni ürün alanları: teslim süresi ve birim maliyet. Ürün şablonuna da eklenir.
- Firma ayarı (`reorder_settings`): varsayılan teslim süresi 7 gün, sipariş maliyeti, yıllık elde tutma oranı (%20).
- Maliyetler girilmemişse EOQ hesaplanamaz; 30 günlük talep önerilir ve satırda hangi yöntemin kullanıldığı yazar.
- Miktar en az sipariş noktasındaki açığı kapatır. `adet` birimli ürünler yukarı yuvarlanır.
- Emniyet stoğunda güven aralığının üst sınırı kullanılmaz: Faz 10'da aralıklar çok geniş çıktı ve gereksiz büyük siparişe yol açardı.
- Öneri istendiği anda hesaplanır; stok hareketi hemen yansır.
- Tahminin başlangıcı 14 günden eskiyse satır "tahmin eski" olarak işaretlenir. Tahmini olmayan ürün için öneri üretilmez.
- **Sınır:** Yolda olan siparişler sistemde tutulmadığı için, sipariş verilen ürün mal gelene kadar listede kalır.

## 5. Doğrulama
1. 1.000 ürünlük tahmin çalışırken API yanıt süreleri; görevsiz ölçümle karşılaştırma. İşçinin işlemci önceliği düşürülür. Etki varsa sonuç olduğu gibi raporlanır.
2. Yüzdenin geriye gitmediği ve 100'e ulaştığı; başka firmanın görevinin görülemediği.
3. Geçici hatada yeniden deneme aralıkları; işçi ortada kapatılınca görevin kilitli kalmaması.
4. Sipariş hesapları elle hesaplanan örneklerle: yeterli stok, acil ürün, maliyetsiz ürün, talebi sıfır ürün, 90 günü aşan teslim süresi.
5. pytest, ruff ve mypy temiz geçer. Sonuçlar `faz11_ozet.md` dosyasına yazılır.

## 6. Onay gereken karar
**CSV/Excel aktarımı da bu fazda arka plana alınsın mı?** Faz 7'de bunun gerekeceğini belirtmiştim, ancak Faz 11 belgesinde yok.
- **Öneri: şimdi alınmasın.** 50.000 ürünlük dosya 20-30 saniyede bitiyor ve ekran bunu bekleyebilir. Arka plan için yüklenen dosyaların sunucuda saklanması, işçiyle paylaşılması ve silinmesi gerekir. Kuyruk hazır olacağından, çok büyük dosyalar gerçekten kullanılırsa Faz 15'ten önce eklenebilir.
- **Alternatif: alınsın.** Büyük dosyalarda da yüzde görünür; faz belirgin biçimde uzar.
