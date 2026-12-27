# Faz 07: Güvenli Toplu Veri Aktarımı (CSV / Excel Geçmiş Satış Yükleme)

**Hedef:** Kullanıcıların geçmiş satış ve stok verilerini sunucuyu kilitlemeden ve güvenlik açığı oluşturmadan topluca içeri aktarmasını sağlamak.
**Bağlam Kuralı:** Sadece `backend/services/import_service.py` ve `backend/routers/imports.py` dosyalarını bağlam olarak verin.

---

## TODO Listesi
- [x] Kullanıcılar için örnek `.xlsx` ve `.csv` şablon indirme endpoint'i oluştur.
- [x] **Dosya Güvenliği:** Yüklenen dosyalarda gerçek MIME-type (magic bytes) kontrolü, maksimum dosya boyutu (örn. 50MB) sınırı ve zararlı Excel formüllerini (`=`, `+`, `-`, `@`) temizleyen **CSV Injection** koruması uygula.
- [x] 100.000+ satırlık dosyaları RAM'i şişirmeden işlemek için **Polars** veya **Pandas chunking** (parçalı okuma) ve PostgreSQL `COPY` / `bulk_insert_mappings` yapısı kur.
- [x] Hatalı satırları işlemi tamamen durdurmak yerine satır numarası ve hata nedeni ile raporlayan önizleme/doğrulama çıktısı üret.
- [x] **Faz Doğrulama:** İçinde zararlı formül ve hatalı satırlar bulunan 50.000 satırlık test CSV'si yükleyerek güvenliği ve hızı doğrula (`faz07_ozet.md`).
