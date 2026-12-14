# Faz 13: İnteraktif Tahmin Grafikleri ve "What-If" Senaryo Simülasyonu

**Hedef:** Karmaşık yapay zeka tahminlerini yöneticilerin saniyeler içinde karar alabileceği görsel ve etkileşimli grafiklere dönüştürmek.
**Bağlam Kuralı:** Sadece `frontend/src/components/charts/` ve `frontend/src/app/forecasts/` klasörleriyle çalışın.

---

## TODO Listesi
- [ ] **İnteraktif Talep Grafiği (Recharts / ApexCharts):** Geçmiş satışları düz çizgi, gelecek yapay zeka tahminini kesikli çizgi ve alt/üst güven aralığını yarı saydam gölgeli alan olarak çiz.
- [ ] Grafik üzerinde tarih aralığı yakınlaştırma (Zoom/Brush) ve anomali günlerini özel ikonlarla işaretleme özelliği ekle.
- [ ] **"What-If" (Senaryo Simülasyonu) Aracı:** Kullanıcının sürgü (slider) ile *"Talep %25 artarsa veya tedarik 5 gün gecikirse stok ne zaman tükenir?"* senaryosunu anlık olarak grafik üzerinde görmesini sağla.
- [ ] Ürün bazlı model doğruluk skorunu (örn. *"%94 Tahmin Güveni"*) sade ve anlaşılır bir rozetle göster.
- [ ] **Faz Doğrulama:** Senaryo sürgüsü hareket ettirildiğinde stok tükenme tarihinin anlık ve hatasız güncellendiğini doğrula (`faz13_ozet.md`).
