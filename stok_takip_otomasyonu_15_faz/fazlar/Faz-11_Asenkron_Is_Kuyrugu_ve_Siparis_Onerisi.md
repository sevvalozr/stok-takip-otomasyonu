# Faz 11: Asenkron İş Kuyruğu ve Akıllı Sipariş Öneri Algoritması

**Hedef:** Ağır yapay zeka tahminlerini ana sunucuyu kilitlemeden arka planda çalıştırmak ve tahminleri somut satın alma önerilerine dönüştürmek.
**Bağlam Kuralı:** Sadece `backend/workers/` ve `backend/services/recommendation_service.py` dosyalarıyla çalışın.

---

## TODO Listesi
- [x] **Celery + Redis** (veya Dramatiq) tabanlı asenkron görev kuyruğunu kur.
- [x] Toplu tahmin tetiklendiğinde kullanıcıya anında `task_id` dönen ve işlem yüzdesini (`%0 - %100`) takip eden durum sorgulama endpoint'i yaz.
- [x] **Akıllı Sipariş Önerisi (Reorder Point & EOQ):** Yapay zeka talep tahmini + tedarikçi teslim süresi (Lead Time) + emniyet stoğu formülünü birleştirerek *"Hangi üründen, ne zaman, kaç adet sipariş verilmeli?"* önerisini hesapla.
- [x] Hatalı biten arka plan görevleri için üstel geri çekilme (Exponential Backoff) ile otomatik yeniden deneme (Retry) tanımla.
- [x] **Faz Doğrulama:** 1.000 ürün için aynı anda tahmin kuyruğu başlatıp web API yanıt sürelerinin etkilenmediğini doğrula (`faz11_ozet.md`).
