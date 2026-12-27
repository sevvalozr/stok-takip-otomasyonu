# Faz 14 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- **Komut paleti (`Ctrl+K`):** ürün arama, stok hareketi, ürün ekleme, sayfalar arası geçiş ve tema. Telefonda üst çubuktaki arama düğmesiyle açılır.
- **Başlangıç rehberi (`/baslangic`):** ürünler, geçmiş satışlar, ilk tahmin. Yeni kaydolan firma buradan başlar.
- **Veri yükleme (`/yukle`):** şablon indirme, önizleme, onaydan sonra kaydetme.
- **Satın alma formu:** Tahminler sayfasında; 7 gün içinde sipariş edilecekler seçili gelir, PDF veya Excel iner.
- **Bildirim çekmecesi:** kritik stok, "tahmin tamamlandı" ve "tahmin tamamlanamadı". En geç 30 saniyede görünür.
- **Tema:** açık, koyu veya sistemle aynı.
- **Para birimi:** firma başına TL, USD veya EUR. Admin, satın alma formu penceresinden değiştirir.
- **Yeni uçlar:** `POST /purchase-orders/export`, `POST /notifications/read-all`.
- **Migration `0011`:** yeni bildirim türleri ve para birimi.

Yeni paketler: `cmdk 1.1.1`, `fpdf2 2.9.0`; test için `pypdf`. PDF'te DejaVu yazı tipi kullanılır (lisansı yanındadır).

## Lighthouse
Üretim derlemesi, bu bilgisayar, her sayfa 3 kez; ortanca, parantezde en düşük performans.

| Sayfa | Performans, telefon | Performans, masaüstü | Erişilebilirlik | Best Practices |
|---|---|---|---|---|
| Giriş | 100 (96) | 100 | 100 | 96 |
| Stok | 97 (97) | 100 | 100 | 100 |
| Tahminler | 99 (91) | 100 | 100 | 100 |
| Ürün tahmini | 96 (88) | 100 | 100 | 100 |
| Başlangıç rehberi | 99 (99) | 100 | 100 | 100 |

90+ hedefi tüm ortancalarda tuttu. Ürün tahmininin telefon ölçümlerinden biri 88 kaldı. İlk ölçümde stok 88, ürün tahmini 89'du; grafikler artık ekrana yaklaşınca çiziliyor, stok listesinin ikinci sayfası da açılışta istenmiyor. Canlı sunucudaki değerler Faz 15'te ayrıca ölçülmeli.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` (backend) | 301 test geçti |
| Uçtan uca (gerçek API ve Chrome) | 25 test geçti; 7'si bu fazda eklendi |
| Birim testleri (arayüz) | 36 test geçti |
| Yalnızca klavyeyle ürün bulup stok çıkışı | Çalıştı |
| İnen PDF ve Excel, geri okunarak | Ürün, miktar, toplam ve Türkçe karakterler doğru |
| Başka firmanın ürünü ve bildirimi | Forma konulamadı, okundu yapılamadı |
| Formül içeren ürün adı | Excel'de metin olarak kaldı |
| 6 backend kuralı bilerek bozulduğunda | Testler başarısız oldu (birini fark etmedikleri için test eklendi) |
| 375 piksel ekran | Taşma ve çift kaydırma çubuğu yok |
| Biome, tür denetimi, `ruff`, `mypy --strict`, `npm audit` | Hatasız |

Testler iki sorunu ortaya çıkardı, ikisi de düzeltildi:
- Yükleme sınırı dakikada 5'ti; önizlemeler de sayıldığı için rehbere yetmiyordu. Sınır 20 oldu.
- Migration `0011` geri alınırken yeni tür bildirimler silinemiyordu.

## Plandan farklar
- Tema için `next-themes` yerine kısa bir kendi kodumuz kullanıldı; paket daha az, güvenlik kuralıyla uyumu basit.

## Bilinmesi gerekenler
- Satın alma formu kaydedilmez ve ürünleri tedarikçiye göre ayırmaz. Ürün, stok girişi yapılana kadar öneri listesinde kalır.
- Para birimini değiştirmek tutarları çevirmez.
- Formda en fazla 200 ürün yer alır.
- Bir kişi okuyunca bildirim firmadaki herkes için okunmuş olur. Analist okundu işaretleyemez.
- Dosyayla eklenen ürün, stoğu eşiğin altında olsa da bildirim üretmez; "Kritik stok" filtresinde görünür.
- Rehberde ilk ürün eklenince ikinci adıma geçilir; kalan ürünler "Veri yükle" sayfasından eklenir.
- Tarayıcı testinde tahmin, ayrı işçi yerine test sunucusunun içinde çalışır.
