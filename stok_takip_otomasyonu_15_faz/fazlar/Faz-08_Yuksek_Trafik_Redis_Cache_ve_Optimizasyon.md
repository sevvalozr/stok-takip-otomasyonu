# Faz 08: Yüksek Trafik İçin Redis Önbellekleme ve Sorgu Optimizasyonu

**Hedef:** Yüksek eşzamanlı okuma trafiğinde veritabanı yükünü %80+ azaltmak ve API yanıt sürelerini 50ms altına indirmek.
**Bağlam Kuralı:** Sadece `backend/core/cache.py` ve ilgili okuma servisleriyle çalışın.

---

## TODO Listesi
- [x] Redis önbellekleme katmanını kur; anahtarları `tenant:{tenant_id}:resource:{params}` formatında izole et.
- [x] Dashboard özet metrikleri, kategori dağılımları ve en çok satan ürünler sorgularını TTL (Time-To-Live) ile önbelleğe al.
- [x] **Cache Invalidation:** Yeni satış girildiğinde veya stok güncellendiğinde yalnızca ilgili firmanın (`tenant_id`) önbellek anahtarlarını otomatik temizleyen dekoratör/event mekanizması yaz.
- [x] Büyük ürün ve satış listelerinde klasik yavaş `OFFSET` yerine **Cursor-Based (Keyset) Pagination** uygula.
- [x] API yanıtlarında Gzip / Brotli sıkıştırmasını aktif et.
- [x] **Faz Doğrulama:** Önbellek öncesi ve sonrası API yanıt sürelerini ölçerek performans artışını kaydet (`faz08_ozet.md`).
