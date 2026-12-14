# Faz 06: Audit Log ve Kritik Stok Olay Motoru

**Hedef:** Sistemdeki her veri değişikliğini kayıt altına almak ve kritik stok seviyelerinde otomatik uyarı üretmek.
**Bağlam Kuralı:** Sadece `backend/services/audit_service.py` ve `backend/events/` klasörüyle çalışın.

---

## TODO Listesi
- [ ] Değiştirilemez **Audit Log** (Denetim Günlüğü) servisi yaz: Kullanıcı ID, IP adresi, işlem zamanı, eski değer ve yeni değeri JSONB olarak kaydet.
- [ ] Audit Log tablosunda `UPDATE` ve `DELETE` işlemlerini veritabanı trigger'ı ile yasakla (Append-Only).
- [ ] Ürün bazlı `min_stock_threshold` (Kritik Stok Eşiği) ve `safety_stock` (Emniyet Stoğu) alanlarını yönet.
- [ ] Her stok çıkışı sonrasında mevcut stok kritik eşiğin altına düştüyse asenkron bir `LowStockEvent` tetikle ve bildirim tablosuna yaz.
- [ ] **Faz Doğrulama:** Bir ürünün stoğunu kritik seviyenin altına düşürerek hem Audit Log kaydını hem de kritik stok uyarısını doğrula (`faz06_ozet.md`).
