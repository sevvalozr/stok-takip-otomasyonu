# Faz 09: Veri Ön İşleme ve Zaman Serisi Özellik Mühendisliği

**Hedef:** Geçmiş satış verilerini yapay zeka modellerinin en yüksek doğrulukla öğrenebileceği temiz ve zengin özellik setine dönüştürmek.
**Bağlam Kuralı:** Sadece `backend/ml_engine/preprocessing.py` ve `backend/ml_engine/features.py` dosyalarıyla çalışın (Web API kodlarını bağlama dahil etmeyin).

---

## TODO Listesi
- [ ] Satış olmayan günleri `0` olarak dolduran kesintisiz zaman serisi (Time-Series Resampling) oluşturucu yaz.
- [ ] Kampanya veya tek seferlik toplu satışlardan kaynaklanan aykırı değerleri (Outlier - IQR / Z-Score) tespit edip işaretleyen modül ekle.
- [ ] Zaman serisi özellikleri üret: Haftanın günü, ay, yılın haftası, resmi tatiller (Türkiye tatil takvimi entegrasyonu), 7/14/30 günlük hareketli ortalamalar ve lag (gecikme) özellikleri.
- [ ] **Cold-Start Stratejisi:** 30 günden az satış verisi olan yeni ürünler için aynı kategorideki benzer ürünlerin ortalama satış hızını baz alan yedek (fallback) algoritma yaz.
- [ ] **Faz Doğrulama:** Eksik günler ve aykırı değerler içeren örnek veri setini pipeline'dan geçirip üretilen özellik matrisini doğrula (`faz09_ozet.md`).
