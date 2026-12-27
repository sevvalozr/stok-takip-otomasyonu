# Faz 02 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- PostgreSQL 18.7 (`docker-compose.yml`), yalnızca `127.0.0.1:5432`. Geliştirme ve test veritabanları ayrı.
- `backend/app/database.py`: asenkron bağlantı havuzu ve `tenant_session(tenant_id)`.
- `backend/app/models/`: `tenants`, `users`, `products`, `stock_movements`, `sales_history`, `forecasts`, `audit_logs`.
- Alembic: `0001` tablolar ve indeksler, `0002` RLS politikaları ve yetkiler.
- Roller: `stok_owner` migration çalıştırır, `stok_app` API'nin kısıtlı rolüdür.

## Doğrulama (gerçek PostgreSQL)
| Kontrol | Sonuç |
|---|---|
| `pytest` | 24 test geçti |
| İki firma arasında okuma, ekleme, güncelleme, silme | Engellendi |
| Firma kimliği yokken veya bağlantı yeniden kullanılırken | Hiç satır dönmedi |
| Migration ileri, geri, ileri; modellerle fark | Başarılı; fark yok |
| RLS bilerek bozulduğunda | 13 test başarısız oldu; testler korumayı gerçekten sınıyor |
| `ruff`, `mypy --strict` | Hatasız |

## Plandan farklar
- RLS ayrı migration'da: tek dosya 300 satır sınırını aşıyordu.
- SKU ve barkod benzersizliği yalnızca silinmemiş ürünler için geçerli.
- API rolü `audit_logs` kayıtlarını değiştiremez ve silemez, `tenants` kaydını silemez.

## Sonraki fazlar için kurallar
- Veritabanına yalnızca `tenant_session` ile erişin. Blok içinde `commit()` çağırmayın.
- Yeni her tabloya migration'da RLS politikası ve `stok_app` yetkisi ekleyin; eksikse `test_every_table_enforces_rls` başarısız olur.
- Faz 03: girişte firma kimliği henüz bilinmediği için `slug` ile firma arama RLS'e takılır. Yalnızca firma kimliğini döndüren dar bir `SECURITY DEFINER` fonksiyon gerekir.
