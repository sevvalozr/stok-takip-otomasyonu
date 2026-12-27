# Faz 11 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- `app/workers/`: Celery kuyruğu ve tahmin görevi. Kuyruğa yalnızca firma ve görev kimliği yazılır.
- `POST /forecasts/run`: anında `task_id` döner (Admin ve Depo Sorumlusu). Firma başına tek tahmin çalışır; ikinci istek süren görevi döndürür.
- `GET /tasks/{id}`: durum, yüzde, adım ve deneme sayısı. Yüzde, biten model eğitimlerinden gelir.
- Geçici hatalarda 30, 60 ve 120 saniye arayla 3 yeniden deneme. 5 dakika yaşam sinyali gelmeyen görev başarısız sayılır.
- `GET /recommendations`: 90 gün içinde sipariş gereken ürünler, en acil olan önce.
- `GET/PUT /recommendations/settings`: varsayılan teslim süresi, sipariş maliyeti, elde tutma oranı (değiştirmek Admin'e açık).
- Üründe ve ürün şablonunda iki yeni alan: teslim süresi (`teslim_suresi`) ve birim maliyet (`birim_maliyet`).
- Migration `0009`: `background_tasks`, `reorder_settings` (RLS'li) ve ürün alanları.

Yeni paket: `celery 5.7.0`.

## Çalıştırma
API'nin yanında ayrı bir terminalde, `backend` klasöründe:

`.\.venv\Scripts\python -m celery -A app.workers.tasks worker --pool=solo`

`--pool=solo` gereklidir. İşçi kapalıyken başlatılan tahmin sırada bekler.

## API hızı
Gerçek API ve gerçek işçiyle, 1.000 ürün ve 126.280 satış satırı. Süreler milisaniye; tahmin yokken 8, tahmin sırasında 52 ölçüm.

| İstek | Tahmin yokken ortanca | Tahmin sırasında ortanca | Tahmin sırasında en uzun |
|---|---|---|---|
| Ürün listesi | 93 | 58 | 89 |
| Arama | 120 | 61 | 84 |
| Stok hareketi | 181 | 80 | 176 |
| Panel | 174 | 92 | 215 |

- Tahmin API'yi yavaşlatmadı. "Tahmin yokken" değerlerinin daha yüksek çıkması, az sayıdaki ölçümün açılıştan hemen sonra yapılmasından kaynaklanıyor olabilir.
- Başlatma isteği 0,3-0,6 saniyede yanıtlandı. Öneri listesi 1.000 üründe 0,2-0,5 saniye sürdü.
- **Tahmin süresi:** Üç ölçümde 192-211 saniye. Faz 10'da aynı ürün sayısı 100 saniye sürmüştü. Hız ölçümler sırasında dalgalandı; bilgisayarda çalışan diğer programlar etkili görünüyor, ancak neden kesinleştirilmedi.

## Ölçümde bulunup düzeltilenler
- Tahmin kaydedilirken bir stok hareketi 5,6 saniye bekledi. Ürün kilidi hafifletildi; yinelenen ölçümde en uzun bekleme 0,18 saniye oldu ve bunun testi eklendi.
- İlk adımın adı ("loading") duruma yazılmıyordu.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 285 test geçti (24'ü bu fazda eklendi) |
| Aynı anda 10 başlatma isteği | Tek görev |
| Yeniden deneme aralıkları, kalıcı hata, ölen işçi, kaybolan mesaj, kapalı kuyruk | Beklenen sonuç |
| Sipariş hesapları | Elle hesaplanan örneklerle aynı |
| Başka firmanın görevi ve önerileri | Görülemedi |
| 7 koruma ve hesap kuralı bilerek bozulduğunda | Testler başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

Ölen işçi, veritabanında yaşam sinyali eskitilerek sınandı; gerçek işçi ortada kapatılarak denenmedi.

## Plandan farklar
- Sipariş miktarı = ekonomik miktar (veya 30 günlük talep) + sipariş noktasındaki açık. Yalnızca açık kapatılsaydı mal gelir gelmez yeniden sipariş gerekirdi.
- Ekonomik miktar bir yıllık talebi aşamaz; çok ucuz ürünlerde formül yıllarca yetecek miktar öneriyordu.
- Hatası ölçülemeyen üründe emniyet stoğu, satışların rastgele geldiği varsayılarak hesaplanır.
- Öneri 7/30/90 günlük toplamlar yerine günlük beklenen talebi toplar; teslim süresi herhangi bir gün sayısı olabilir. Aralık sınırları toplanmaz.

## Bilinmesi gerekenler
- Yoldaki siparişler tutulmaz; sipariş verilen ürün mal gelene kadar listede kalır.
- Tahminler yoğun sezonda düşük kalabilir (Faz 10). Sezon öncesinde öneriler artırılarak kullanılmalı.
- Tahminin kendiliğinden (ör. her gece) çalışması bu fazda yok.

## Sonraki fazlar için kurallar
- Arayüz durumu 2-3 saniyede bir sorgulamalı; kullanıcı başına sınır dakikada 120 istek.
- Faz 14 sipariş formu `GET /recommendations` verisini kullanmalı.
- Faz 15'te işçi ayrı bir servis olarak kurulmalı.
