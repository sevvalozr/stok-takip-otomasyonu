# Faz 13 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- **Tahminler (`/forecasts`):** en acil siparişler, ürün arama, "Tahmini güncelle" düğmesi ve ilerleme yüzdesi.
- **Ürün tahmini (`/forecasts/[id]`):** geçmiş satış, tahmin ve %95 aralık; olağan dışı gün işaretleri; iki ucu oynayan tarih sürgüsü; aynı sayıların tablosu.
- **Senaryo aracı:** talep (-%50 ile +%100) ve tedarik gecikmesi (0-30 gün). Hesap tarayıcıda yapılır, hiçbir şey kaydedilmez.
- **İsabet rozeti:** "30 günlük isabet: %86" biçiminde. Modelin görmediği son 90 günde, aylık toplamların hatasından hesaplanır.
- **Yeni uçlar:** `GET /products/{id}/sales-history` ve `GET /products/{id}/reorder`.
- **Migration `0010`:** `forecast_totals.accuracy_30`.

Yeni paketler: `recharts 3.11.3`, `react-is`.

## Senaryo hesabı
- Talep sürgüsü günlük tahminin tamamını aynı oranda değiştirir. Emniyet stoğu sabit kalır.
- Gecikme, siparişsiz tükenme tarihini değiştirmez; malın gelişini öteler.
- "Öneriye uyulursa" satırında sipariş günü ve miktarı normal plandaki gibi kalır. Grafik yalnızca ilk siparişi gösterir.
- Kurallar backend'deki `reorder.py` ile aynıdır. Orada bir şey değişirse `scenario.ts` de değişmeli ve ortak örnekler `python -m tests.scenario_cases` ile yenilenmelidir. Unutulursa backend testi başarısız olur.

## Sürgü hızı
Gerçek Chrome, üretim derlemesi, 2 yıllık verinin son 365 günü ve 90 günlük tahmin. Tuşa basıştan ekrana çizime kadar, 60 adım, milisaniye.

| Durum | Sonuç metni ortanca / en uzun | Grafik ortanca / en uzun |
|---|---|---|
| Normal | 16 / 45 | 27 / 59 |
| İşlemci 4 kat yavaşlatılmış | 24 / 81 | 92 / 224 |

100 ms hedefi yavaş bilgisayar taklidinde ortancada tutuldu, en uzun adımda tutulmadı. İlk ölçümde bu ortanca 227 ms'ydi; grafik her adımda geçmişi yeniden hesaplıyordu.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| Backend ile tarayıcı hesabı, 180 ortak örnek | Aynı |
| Talep sürgüsünün 5'er adımı, gün gün hesapla karşılaştırma | Tükenme tarihi her adımda aynı |
| Sürgü oynarken sunucuya istek | Yok |
| Uçtan uca (gerçek API ve Chrome) | 18 test geçti |
| Birim testleri (arayüz) | 36 test geçti |
| `pytest` (backend) | 290 test geçti |
| Başka firmanın ürünü | Görülemedi |
| 5 hesap kuralı bilerek bozulduğunda | Testler başarısız oldu (birini fark etmedikleri için test eklendi) |
| Biome, tür denetimi, `ruff`, `mypy --strict`, `npm audit` | Hatasız |

Uçtan uca testlerin tamamı hız iyileştirmesinden önce birlikte çalıştırıldı; sonrasında tahmin, sürgü ve kaydırma testleri yinelendi.

## Deneme verisi
`python -m tests.demo_data <firma-kodu>` bir firmaya 20 ürün ve 2 yıllık uydurma satış ekler, sonra tahmini çalıştırır. "Deneme Firma"da çalıştırıldı.

## Bilinmesi gerekenler
- "Tahmini güncelle" için arka plan işçisi açık olmalı. Sayfa yenilenirse ilerleme görünmez; düğmeye yeniden basınca süren tahmin izlenir.
- Tarayıcı testinde tahmin ilerlemesi taklit edilir. Akış ayrıca gerçek işçiyle, "Deneme Firma"da bir kez elle denendi ve tamamlandı.
- Eski tahminlerde isabet boştur; tahmin yeniden çalışınca dolar.
- Stok listesinin kaydırma hızı, 4 kat yavaşlatılmış işlemcide bu kez 51-54 FPS ölçüldü (Faz 12'de 59,6). Normal hızda 60 FPS. Neden kesinleştirilmedi.
- OneDrive derleme klasörünü (`.next`) kilitleyip derlemeyi bir kez durdurdu. Klasörü silmek çözdü; kalıcı çözüm projeyi OneDrive dışına taşımak.
