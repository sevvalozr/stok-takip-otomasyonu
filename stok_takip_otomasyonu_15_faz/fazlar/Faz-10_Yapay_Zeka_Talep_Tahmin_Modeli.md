# Faz 10: Hibrit Yapay Zeka Talep Tahmin Motoru

**Hedef:** Ürünlerin gelecek 7, 30 ve 90 günlük talep miktarlarını güven aralığıyla birlikte yüksek doğrulukta tahmin etmek.
**Bağlam Kuralı:** Sadece `backend/ml_engine/models/` klasöründeki dosyalarla çalışın.

---

## TODO Listesi
- [ ] Hızlı istatistiksel zaman serisi modeli (**Prophet** veya **StatsForecast AutoARIMA/ETS**) ile makine öğrenmesi modelini (**LightGBM**) içeren modüler tahmin motoru yaz.
- [ ] Her ürünün veri geçmişi uzunluğuna göre en düşük hata oranını (**MAPE** ve **RMSE**) veren modeli otomatik seçen çapraz doğrulama (Time-Series Split) mekanizması kur.
- [ ] Tahmin çıktılarını tek bir rakam yerine **%95 Güven Aralığı** (`lower_bound`, `expected_demand`, `upper_bound`) ile üret.
- [ ] Eğitilmiş modelleri her firma (`tenant_id`) için izole şekilde sıkıştırılmış (Joblib/ONNX) olarak sakla ve versiyonla.
- [ ] **Faz Doğrulama:** Örnek perakende satış verisi üzerinde MAPE hata oranını ölç ve tahmin sonuçlarını veritabanına yaz (`faz10_ozet.md`).
