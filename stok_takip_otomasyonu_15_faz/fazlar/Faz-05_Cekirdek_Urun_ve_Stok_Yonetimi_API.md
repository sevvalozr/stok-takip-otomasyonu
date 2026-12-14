# Faz 05: Çekirdek Ürün ve Stok Yönetimi API'leri

**Hedef:** Eşzamanlı yüksek trafik altında bile stok miktarını hatasız ve tutarlı (ACID) yöneten API katmanını yazmak.
**Bağlam Kuralı:** Sadece `backend/routers/products.py`, `backend/routers/stocks.py` ve `backend/services/stock_service.py` dosyalarını kullanın.

---

## TODO Listesi
- [ ] Ürün CRUD endpoint'lerini (SKU/Barkod benzersizlik kontrolü ve Soft Delete desteğiyle) asenkron olarak geliştir.
- [ ] Stok hareketleri (`GİRİŞ`, `ÇIKIŞ`, `İADE`, `SAYIM_FARKI`) servisini yaz.
- [ ] **Race Condition Koruması:** Eşzamanlı stok düşümlerinde eksi bakiyeye düşülmesini veya veri kaybını önlemek için veritabanı satır kilitleme (`SELECT ... FOR UPDATE`) uygula.
- [ ] Barkod / SKU ve ürün adına göre milisaniyeler içinde arama yapan PostgreSQL `pg_trgm` (Trigram) indeksli arama endpoint'i ekle.
- [ ] **Faz Doğrulama:** Aynı ürüne eşzamanlı 100 stok çıkış isteği göndererek stok bakiyesinin matematiksel olarak %100 doğru kaldığını test et (`faz05_ozet.md`).
