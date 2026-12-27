# Faz 06: Audit Log ve Kritik Stok Olay Motoru

**Hedef:** Sistemdeki her veri değişikliğini kayıt altına almak ve kritik stok seviyelerinde otomatik uyarı üretmek.
**Bağlam Kuralı:** Sadece `backend/services/audit_service.py` ve `backend/events/` klasörüyle çalışın.

---

## TODO Listesi
- [x] Değiştirilemez **Audit Log** (Denetim Günlüğü) servisi yaz: Kullanıcı ID, IP adresi, işlem zamanı, eski değer ve yeni değeri JSONB olarak kaydet.
- [x] Audit Log tablosunda `UPDATE` ve `DELETE` işlemlerini veritabanı trigger'ı ile yasakla (Append-Only).
- [x] Ürün bazlı `min_stock_threshold` (Kritik Stok Eşiği) ve `safety_stock` (Emniyet Stoğu) alanlarını yönet.
- [x] Her stok çıkışı sonrasında mevcut stok kritik eşiğin altına düştüyse asenkron bir `LowStockEvent` tetikle ve bildirim tablosuna yaz.
- [x] **Faz Doğrulama:** Bir ürünün stoğunu kritik seviyenin altına düşürerek hem Audit Log kaydını hem de kritik stok uyarısını doğrula (`faz06_ozet.md`).
