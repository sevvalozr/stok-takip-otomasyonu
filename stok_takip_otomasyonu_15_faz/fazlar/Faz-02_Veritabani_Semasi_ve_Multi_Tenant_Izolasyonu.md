# Faz 02: Veritabanı Şeması ve Multi-Tenant İzolasyonu

**Hedef:** Yüksek trafik altında darboğaz yaratmayacak ve firmalar arası veri sızıntısını imkansız kılacak veritabanı mimarisini kurmak.
**Bağlam Kuralı:** Sadece `backend/models/` ve `backend/database.py` dosyalarıyla çalışın.

---

## TODO Listesi
- [x] PostgreSQL için asenkron bağlantı havuzu (SQLAlchemy Async + Asyncpg Connection Pool) yapılandır.
- [x] Temel tabloları oluştur: `Tenants` (Firmalar), `Users`, `Products`, `StockMovements`, `SalesHistory`, `Forecasts`, `AuditLogs`.
- [x] **Multi-Tenant İzolasyon:** Tüm tablolara zorunlu `tenant_id` sütunu ekle ve PostgreSQL **Row-Level Security (RLS)** politikalarını tanımla.
- [x] Yüksek trafikli sorgular için bileşik indeksler (Composite Indexes: `tenant_id + product_id + created_at`) ekle.
- [x] Veritabanı versiyonlama (migration) için **Alembic** altyapısını kur ve ilk migration dosyasını oluştur.
- [x] **Faz Doğrulama:** İki farklı `tenant_id` ile test verisi ekleyerek birbirlerinin verisine erişemediklerini doğrula (`faz02_ozet.md`).
