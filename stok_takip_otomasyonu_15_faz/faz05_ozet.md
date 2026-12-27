# Faz 05 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- `/products`: ekleme, listeleme, arama, güncelleme, soft delete.
- `/products/{id}/movements`: `GİRİŞ`, `ÇIKIŞ`, `İADE`, `SAYIM_FARKI` ve hareket geçmişi.
- `stock_service`: ürün satırı `SELECT ... FOR UPDATE` ile kilitlenir; bakiye ve hareket aynı transaction'da yazılır.
- Migration `0004`: `pg_trgm` indeksi, Türkçe karakterleri sadeleştiren arama; hareketler API için salt eklenir.

## Doğrulama (gerçek PostgreSQL)
| Kontrol | Sonuç |
|---|---|
| `pytest` | 109 test geçti (22'si bu fazda yazıldı, 3'ü mevcut yetki testine eklendi) |
| Stok 150, eşzamanlı 100 çıkış | 100'ü başarılı, bakiye tam 50 |
| Stok 60, eşzamanlı 100 çıkış | 60'ı başarılı, 40'ı `409`, bakiye 0 |
| Satır kilidi bilerek kaldırıldığında | İki eşzamanlılık testi de başarısız oldu |
| Rol yetkileri ve firma izolasyonu | Plandaki tabloyla aynı; başka firmanın ürünü `404` |
| `ruff`, `mypy --strict` | Hatasız |

## Arama hızı (200.000 ürün, firma başına 100.000; ortanca)
| Arama | Süre |
|---|---|
| Birkaç sonuç veren kelime | 10 ms |
| Tam SKU | 13 ms |
| 2 harf | 30 ms (ilk arama yaklaşık 900 ms) |
| Firmanın 100.000 ürününün hepsiyle eşleşen kelime | 152 ms |

Süreler API servisinden, bu bilgisayarda ölçüldü. İndekssiz ve RLS'li ilk denemede yalnızca sorgu yaklaşık 250 ms sürüyordu.

## Bilinmesi gerekenler
- `İADE` müşteriden dönen üründür ve stoğu artırır; tedarikçiye iade `ÇIKIŞ` olarak girilir.
- `ÇIKIŞ` hareketi satış geçmişine (`sales_history`) kayıt eklemez.
- Aynı istek iki kez gönderilirse iki hareket kaydedilir; frontend çift tıklamayı engellemeli (Faz 12).
- Miktarlar yanıtta metin olarak döner (`"12.500"`), ondalık kayıp olmaz.

## Sonraki fazlar için kurallar
- `current_stock` yalnızca `stock_service.record_movement` ile değişmeli.
- Faz 06: kritik stok denetimi ve denetim kaydı aynı transaction'a eklenmeli.
- Faz 07: toplu yükleme de ürünü kilitlemeli ve hareket kaydetmeli.
