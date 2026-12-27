# Faz 08 Özeti

**Durum:** Tamamlandı. Eşzamanlı yükte 50 ms hedefi az farkla tutmadı (aşağıda).

## Yapılanlar
- `GET /dashboard/summary`, `/categories`, `/top-products`: 60 saniye önbellekli panel verileri (`core/cache.py`).
- `POST /sales`: bugünün satışını yazar ve stoktan düşer. `GET /sales`: satış listesi.
- Ürün, satış, hareket, denetim ve bildirim listeleri imleçli: `{"items": [...], "next_cursor": "..."}`.
- 1 KB üzerindeki yanıtlara Gzip; `/auth` hariç.
- Migration `0007`: satış ve denetim kaydı sayfalama indeksleri.

## Hız (yerel makine, tek sunucu süreci, 50.000 ürün, 100.000 satış)
Ortanca yanıt süresi, önbelleksiz / önbellekli:

| Uç nokta | Tek istek | 10 eşzamanlı istek |
|---|---|---|
| `summary` | 93 / 18 ms | 153 / 53 ms |
| `categories` | 43 / 18 ms | 95 / 59 ms |
| `top-products` | 66 / 18 ms | 142 / 56 ms |

- **50 ms hedefi:** Tek istekte tuttu, 10 eşzamanlı istekte ortanca 53-59 ms oldu. Paneli kullanmayan `/auth/me` de aynı yükte 50 ms: kalan süre önbellekte değil, her istekteki oturum denetiminde. Bu denetim, kapatılan hesabın anında engellenmesi için bilerek önbelleğe alınmadı.
- **%80 hedefi (panel sorguları):** Veri değişmezken 60 saniyede bir sorgu. Saniyede bir stok hareketi varken 499 istekte 1.996 yerine 32 sorgu (%98 az). Aynı denemede yanıt ortancası 91 ms. Oturum sorguları bu orana dahil değildir.
- **Derin sayfa (yalnızca sorgu):** 90.000. üründen sonrası 36 ms yerine 1,2 ms; 70.000. denetim kaydından sonrası 7,9 ms yerine 2,1 ms.
- **Gzip:** 100 ürünlük yanıt 28.796 bayttan 2.876 bayta indi.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 237 test geçti (53'ü bu fazda eklendi) |
| Ürün, stok, satış ve aktarım sonrası panel | Hemen güncellendi; diğer firmanın önbelleği korundu |
| Reddedilen işlem ve önizleme | Önbelleği temizlemedi |
| Sorgu sürerken veri değişmesi | Eski sonuç saklanmadı |
| Redis kapalıyken | Paneller veritabanından çalıştı |
| 5 stokla 20 eşzamanlı satış | 5 başarılı, 15 ret |
| Önbellek, izolasyon, imleç, satış ve sıkıştırma bilerek bozulduğunda | Testler başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

## Bilinmesi gerekenler
- `POST /sales` ile girilen satış ayrıca dosyayla yüklenirse iki kez sayılır.
- Satış iptali veya düzeltmesi yok. `İADE` hareketi stoğu geri alır, satış geçmişini değiştirmez.
- Redis o anda kapalıysa önbellek temizlenemez; sonuç en fazla 60 saniye eski kalabilir.
- Toplam satış miktarı farklı birimleri (kg, adet) birlikte toplar.
- Kategori listesi en kalabalık 100 kategoriyi, arama en fazla ilk 10.000 civarı sonucu gösterir.

## Sonraki fazlar için kurallar
- ORM ile `Product` veya `SalesHistory` değişince önbellek kendiliğinden temizlenir. Doğrudan SQL ile yazan kod `session.info[CACHE_STALE] = True` yapmalı.
- `cached` yalnızca parametresi az sayıda değer alan sonuçlarda kullanılmalı; Redis belleği giriş sayaçlarıyla ortaktır.
- Büyüyebilen yeni listeler `CursorQuery` ve `fetch_page` kullanmalı.
- "Bugün" için `core/clock.today()` kullanılmalı.
