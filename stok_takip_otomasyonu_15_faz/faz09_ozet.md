# Faz 09 Özeti

**Durum:** Tamamlandı.

## Yapılanlar (`backend/app/ml_engine/`)
- `dataset.py`: firmanın silinmemiş ürünlerini ve günlük satış toplamlarını okur.
- `preprocessing.py`: kesintisiz günlük seri, aykırı değer işareti ve sınırlanmış miktar.
- `calendar.py`, `features.py`: takvim, Türkiye tatilleri, arifeler, gecikmeler (1, 7, 14, 30) ve ortalamalar (7, 14, 30).
- `cold_start.py`: 30 günden az geçmişi olan ürünler için kategori, yoksa firma ortalaması.
- `pipeline.prepare`: hepsini sırayla çalıştırır.

Yeni paketler: `polars 2.2.0`, `holidays 0.111`. Veritabanı şeması değişmedi, yeni uç nokta yok.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 249 test geçti (12'si bu fazda eklendi) |
| Eksik günler, aynı güne çoklu satış, gecikme ve ortalamalar | Elle hesaplanan değerlerle aynı |
| Tek seferlik 300 adetlik satış (normali 10-12) | İşaretlendi, özgün miktar korundu |
| Seyrek veya sabit satış, tatil öncesi artış | Aykırı sayılmadı |
| Gelecekteki satışlar değiştirildiğinde | Önceki günler değişmedi |
| Silinen ürün ve başka firmanın satışı | Okunmadı |
| Geleceği görme önlemi, birim eşleşmesi ve seri bitişi bilerek bozulduğunda | 6 test başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

**Hız:** 1.000 ürün ve 2 yıllık üretilmiş veri (730 bin satır, 19 sütun) 0,88 saniyede hazırlandı. İşlemin tepe belleği 763 MB oldu; bunun 279 MB'ı ölçüm verisi yüklenince zaten doluydu. Veritabanından okuma bu süreye dahil değildir.

## Uygulamada belirlenen ayrıntılar
- Aykırı değer eşiği: önceki en fazla 365 satış gününden Q3 + 3 × IQR. Alışılmış 1,5 yerine 3 seçildi; yalnızca belirgin sıçramalar işaretlensin. IQR, Q3'ün dörtte birinden küçük alınmaz; satışı hep aynı olan üründe küçük artış aykırı sayılmaz.
- Gecikme ve ortalamalar varsayılan olarak sınırlanmış miktardan (`quantity_clean`) hesaplanır; `source="quantity"` ile özgün miktar seçilebilir.

## Bilinmesi gerekenler
- Kalıcı bir satış artışı da ilk günlerde aykırı işaretlenebilir; yeni düzey geçmişe girdikçe eşik yükselir.
- Stok bittiği için satılamayan günler `0` görünür ve talebi olduğundan düşük gösterebilir.
- Satışı durmuş ürünün serisi firmanın son satış gününe kadar sıfırla sürer.
- Ramazan ve Kurban bayramı tarihleri ileri yıllar için hesaplamaya dayanır; `holidays` paketi güncel tutulmalı.

## Sonraki fazlar için kurallar
- `lag_1` gibi özellikler 30 gün sonrası tahmin edilirken bilinmez. Faz 10, tahmin ufkuna uygun özellikleri seçmeli veya adım adım tahmin yapmalı.
- Başarı, sınırlanmış değil özgün miktara (`quantity`) göre ölçülmeli.
- `prepare` işlemciyi meşgul eder; API isteği içinde çalıştırılmamalı (Faz 11).
