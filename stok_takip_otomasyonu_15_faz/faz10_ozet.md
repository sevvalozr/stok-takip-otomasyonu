# Faz 10 Özeti

**Durum:** Tamamlandı. Tahminler basit yöntemden iyi, ancak kasım-aralık sezonunu olduğundan düşük gördü (aşağıda).

## Yapılanlar
- `ml_engine/models/`: son haftaların tekrarı (temel ölçü), AutoETS, Croston, firma genelinde LightGBM ve ETS ile LightGBM ortalaması ("hybrid").
- `evaluation.py`: zaman sıralı 3 denemeyle ürün başına RMSE'si en düşük modelin seçimi.
- `intervals.py`: %95 aralık; 7, 30 ve 90 günlük toplamlar için ayrı hesaplanır.
- `GET /forecasts` ve `GET /products/{id}/forecast`.
- Migration `0008`: `forecast_totals` ve `forecast_models` (RLS'li). Son 3 model sürümü saklanır.
- Komut: `python -m app.run_forecast <firma-kodu>`

Yeni paketler: `statsforecast 2.1.1`, `lightgbm 4.7.0`, `numpy 2.5.5`.

## Gerçek veride doğruluk
Online Retail II (UCI): İngiliz hediyelik eşya mağazası, 1.000 ürün. Sistem 9 Eylül 2011'e kadarki satışları gördü, sonraki 90 gün gerçekle karşılaştırıldı.

| Ölçü | Motor | Temel ölçü |
|---|---|---|
| Günlük RMSE | 18,5 | 19,5 |
| Günlük WAPE | 1,00 | 1,09 |
| Günlük MAPE (satış olan günler) | 1,20 | 1,47 |
| 7 / 30 / 90 günlük toplam WAPE | 0,65 / 0,53 / 0,50 | 0,69 / 0,55 / 0,53 |
| 7 / 30 / 90 günlük toplam, ortanca MAPE | 0,59 / 0,53 / 0,50 | 0,64 / 0,61 / 0,58 |

- **Sapma:** Toplam talep gerçekleşenden %33-34 düşük tahmin edildi. Dönem, mağazanın yıl sonu sezonuna denk geliyor ve sistem yalnızca bir önceki sezonu görmüştü.
- **Aralık isabeti:** 7 / 30 / 90 günde %98 / %98 / %97; hedef %95. Aralıklar geniş: 90 günde ortanca genişlik, beklenen talebin 12,7 katı. Bu mağazada toptan alımlar satışı çok oynak yapıyor.
- **Sakin dönem (haziran-eylül 2011, 500 ürün):** 90 günlük WAPE 0,48 (temel 0,70), sapma -%13, isabet %92. Ayarlar bu dönemde seçildiği için sonucu iyimser olabilir.
- Son dönem, ayarlar değiştirilmeden önce de bir kez ölçülmüştü (90 günlük WAPE yine 0,50); ayar seçiminde kullanılmadı.

**Süre:** 1.000 ürün 100 saniye (hesap 87, kayıt 12). Veritabanına 90.000 günlük tahmin yazıldı.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 261 test geçti (12'si bu fazda eklendi) |
| Bilinen haftalık örüntü | Günde ortalama 4 adetten az hata |
| Gelecekteki satışların değiştirilmesi | Seçim ve tahmin değişmedi |
| Aynı veri iki kez; model saklanıp geri yüklenince | Aynı sonuç |
| Seyrek, yeni, hiç satılmamış, satışı durmuş ürünler | Geçerli tahmin ve aralık |
| Yarıda kalan kayıt | Eski tahmin korundu |
| Başka firmanın tahmini | Okunamadı |
| Geleceğe bakma, model seçimi, az örnek ve sürüm sınırı bilerek bozulduğunda | Testler başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

## Plandan farklar
- ETS geniş arama yerine trendsiz haftalık modelle (`ANA`, son 365 gün) çalışır: 80 gerçek üründe aynı hata, yaklaşık 10 kat hızlı.
- "hybrid" seçeneği eklendi.
- Aykırı satışlar sınırlanarak öğrenilir; 400 üründe özgün miktardan daha az hata verdi (90 gün WAPE 0,48'e karşı 0,53).
- 40'tan az ürünü olan firmada aralık, gözlenen en uç hatalardan %25 payla hesaplanır. Bu ayar gerçek veride ölçülmedi.

## Bilinmesi gerekenler
- Tahmin, son satış gününün ertesinden başlar. Satışlar güncel yüklenmezse 30 günlük tahminin bir bölümü geçmişte kalır.
- Yıllık sezonu öğrenmek için en az 2 yıllık veri önerilir.
- Türkiye tatillerinin katkısı ölçülmedi; veri İngiltere'ye ait.
- `low_confidence: true` olan tahminlerin hatası ölçülememiştir.

## Sonraki fazlar için kurallar
- Faz 11: `forecast_service.generate_forecasts` arka plan görevinde çağrılmalı. Süreç havuzu açar; Celery'nin alt süreç kısıtı dikkate alınmalı.
- Sipariş önerisi 7, 30, 90 günlük toplamları `forecast_totals` tablosundan almalı, günlük sınırları toplamamalı.
- Arayüz `low_confidence` ve hata oranını göstermeli.
