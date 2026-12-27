# Faz 14 Uygulama Planı: Komut Paleti, Başlangıç Rehberi, Sipariş Formu, Bildirimler

**Durum:** Onaylandı ve uygulandı. Sonuçlar: `faz14_ozet.md`.
**Kapsam dışı:** Canlıya alma, yük testi, izleme (Faz 15); tedarikçi kartları ve verilen siparişlerin takibi; telefona veya e-postaya anlık bildirim; kullanıcı yönetimi ekranı.

## 1. Komut paleti
- `Ctrl+K` / `Cmd+K` ile her sayfada açılır. Telefonda üst çubuktaki arama düğmesi aynı pencereyi açar.
- Ürün ad, SKU veya barkodla aranır. Seçilen üründe iki iş sunulur: stok hareketi veya tahmini görme.
- Sayfalar arası geçiş, ürün ekleme ve tema değişimi de buradadır.
- Stok hareketi, stok ekranındaki pencereyi kullanır; ikinci bir form yazılmaz.
- Analist yalnızca yetkili olduğu işleri görür.

## 2. Başlangıç rehberi ve dosya yükleme
| Adres | İçerik |
|---|---|
| `/baslangic` | 3 adım: ürünler, geçmiş satışlar, ilk tahmin |
| `/yukle` | Aynı yükleme ekranı; rehber bittikten sonra da menüden açılır |

- Yeni firma, kayıttan sonra rehbere yönlendirilir. Rehber istenince geçilir.
- Adımların tamamlanması gerçek veriden anlaşılır: ürün, satış veya tahmin varsa adım biter. Yarıda bırakan kişi kaldığı yerden sürer.
- **Yükleme:** Şablon indirilir, dosya seçilir. Önce önizleme gösterilir (eklenecek, değişecek ve hatalı satırlar); onaydan sonra kaydedilir. Hatalı satırlar satır numarası ve nedeniyle listelenir.
- Geçmiş satış yüklemek stoğu değiştirmez; ekran bunu yazar.
- Son adım tahmini başlatır, ilerlemeyi gösterir ve sonuç grafiğine götürür.
- Analist rehberi ve yüklemeyi görmez.

## 3. Satın alma formu
- Tahminler sayfasında "Sipariş formu" düğmesi. 7 gün içinde sipariş edilmesi gereken ürünler seçili gelir. Tek tıkla PDF veya Excel iner; istenirse ürün çıkarılır, miktar değiştirilir.
- Formda firma adı, tarih, form numarası, ürünler, miktarlar, birim maliyet ve toplam ile imza alanı bulunur. Tedarikçi adı ve not isteğe bağlı yazılır.
- Dosyayı backend üretir: `POST /purchase-orders/export`. Excel için kurulu `openpyxl`, PDF için `fpdf2` ve Türkçe karakterli, serbest lisanslı bir yazı tipi kullanılır.
- Tarayıcı yalnızca ürün ve miktarı gönderir; ad ve fiyat sunucudan okunur. Excel'e zararlı formül yazılamaz.

**Sınırlar:**
- Sistemde tedarikçi bilgisi yok; form ürünleri tedarikçiye göre ayıramaz. Kullanıcı seçimle ayırır.
- Form kaydedilmez. Ürün, mal gelip stok girişi yapılana kadar öneri listesinde kalır.
- Maliyeti girilmemiş ürün varsa toplam "eksik" olarak belirtilir.

**Para birimi:** Firma başına tek birim (TL, ABD doları veya euro). Admin seçer; değiştirmek tutarları çevirmez ve ekran bunu söyler. Ürün başına farklı birim ve kur desteği kapsam dışıdır.

## 4. Bildirim çekmecesi
- Menüde okunmamış sayısını gösteren zil; tıklayınca bildirimler yandan açılır. Bildirime tıklayınca ilgili ürüne gidilir.
- Yeni bildirim türleri: "Tahmin tamamlandı" ve "Tahmin başarısız oldu" (migration `0011`). Kritik stok uyarısı zaten üretiliyor.
- "Tümünü okundu işaretle" için `POST /notifications/read-all` eklenir. Bugünkü kural sürer: bir kişi okuyunca firma için okunmuş sayılır, Analist işaretleyemez.
- **Canlılık:** 30 saniyede bir sorulur; sekme arka plandayken durur, öne gelince hemen sorulur. Sürekli açık bağlantı seçilmedi: Faz 15'te hedeflenen 5.000 kullanıcı için 5.000 açık bağlantı gerekirdi.

## 5. Açık ve koyu tema
- Açık, koyu ve "sistemle aynı" seçenekleri. Tercih tarayıcıda saklanır; sayfa açılırken yanlış renkte parlama olmaz.
- Koyu temadaki grafik renkleri, renk körlüğü ve karşıtlık için ayrıca sınanır.

## 6. Dosyalar ve paketler
- Yeni kod `components/ux/`, `components/onboarding/` ve ilgili sayfalarda; backend'de `purchase_orders` ve bildirim eklemeleri. TODO yalnızca arayüz klasörlerini sayıyor, ancak sipariş formu ve tahmin bildirimi backend'siz yapılamaz.
- Yeni paketler: `cmdk` (komut paleti), `next-themes` (tema), `fpdf2` (PDF).

## 7. Doğrulama
- **Lighthouse:** Giriş, stok, tahminler, ürün tahmini ve rehber sayfaları; üretim derlemesi, telefon ve masaüstü ayarı. Her sayfa 3 kez ölçülür, ortanca yazılır. Hedef üç skorda da 90+. Ölçüm bu bilgisayarda yapılır; canlı sunucudaki değer Faz 15'te ayrıca ölçülmelidir.
- **Tarayıcı testleri:** Yalnızca klavyeyle ürün bulup stok girişi; rehberin baştan sona tamamlanması; hatalı satırlı dosya; PDF ve Excel indirme; bildirimin kendiliğinden gelmesi; tema; Analist görünümü; 375 piksel ekran. Faz 13'te eklenip henüz çalıştırılmayan kaydırma çubuğu kontrolü de çalışır.
- **Dosya içeriği:** PDF ve Excel geri okunup ürün, miktar, toplam ve Türkçe karakterler denetlenir; PDF'in görünüşüne gözle bakılır.
- **Güvenlik:** Başka firmanın ürünü forma konulamaz ve bildirimi okunamaz; formül içeren ürün adı zararsız yazılır.
- Backend testleri, `ruff`, `mypy`, Biome, tür denetimi, derleme ve temel kuralların bilerek bozulması.
- Sonuçlar `faz14_ozet.md` dosyasına yazılır.
