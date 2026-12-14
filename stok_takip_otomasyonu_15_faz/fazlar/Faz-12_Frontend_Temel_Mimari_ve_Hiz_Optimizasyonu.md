# Faz 12: Frontend Temel Mimari ve Yüksek Hız Optimizasyonu

**Hedef:** Sıfır bekleme hissi veren, 10.000+ satırlık verileri bile kasmadan gösteren modern arayüz iskeletini kurmak.
**Bağlam Kuralı:** Sadece `frontend/src/lib/`, `frontend/src/components/layout/` ve `frontend/src/app/inventory/` klasörleriyle çalışın.

---

## TODO Listesi
- [ ] Next.js (App Router) + TypeScript + Tailwind CSS + Shadcn/UI tasarım sistemini kur.
- [ ] API iletişimi ve akıllı önbellekleme için **TanStack Query (React Query)** yapılandır; otomatik token yenileme (Axios/Fetch Interceptor) ekle.
- [ ] Sayfa geçişlerinde boş ekran yerine akıcı **Skeleton Loading** bileşenleri ve stok güncellemede anında tepki veren **Optimistic UI** yapısı kur.
- [ ] **Sanal Kaydırma (Virtualization - TanStack Virtual):** 10.000+ ürün içeren stok listesinde yalnızca ekranda görünen satırları DOM'a basarak tarayıcı donmalarını tamamen önle.
- [ ] Mobil cihazlar ve depo el terminalleri için tam duyarlı (Responsive) kenar menü ve dokunmatik dostu butonlar tasarla.
- [ ] **Faz Doğrulama:** 10.000 satırlık sahte ürün listesi ile tablo kaydırma hızının 60 FPS olduğunu doğrula (`faz12_ozet.md`).
