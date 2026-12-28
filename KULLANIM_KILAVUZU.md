# Stok Takip: Kullanım Kılavuzu

Bu kılavuz siteyi kullanacak kişiler içindir. Kurulum için [canlıya alma rehberine](stok_takip_otomasyonu_15_faz/docs/canliya_alma.md) bakın. Ekran görüntüleri deneme verisiyle alındı.

**İçindekiler:** [Hızlı başlangıç](#hızlı-başlangıç) · [Giriş ve hesap](#giriş-ve-hesap) · [Stok](#stok-ekranı) · [Veri yükleme](#excel-veya-csv-ile-veri-yükleme) · [Tahminler](#tahminler) · [Ürün tahmini](#ürün-tahmini-ve-senaryolar) · [Sipariş formu](#sipariş-formu) · [Bildirimler](#bildirimler) · [Kısayollar ve görünüm](#kısayollar-ve-görünüm) · [Yetkiler](#kim-ne-yapabilir) · [Sorun giderme](#sık-karşılaşılan-durumlar)

## Hızlı başlangıç
1. Giriş sayfasında **Yeni firma kaydı**'na basıp firmanızı oluşturun.
2. **Başlangıç rehberi** açılır. Sırayla ürünlerinizi ekleyin, geçmiş satışlarınızı yükleyin ve ilk tahmini başlatın.
3. **Tahminler** sayfasından hangi üründen ne zaman, kaç tane sipariş vermeniz gerektiğini görün.

Rehberi **Şimdilik geç** ile kapatabilir, sonra **Ctrl+K** ile açılan aramadan yeniden bulabilirsiniz.

## Giriş ve hesap
**Yeni firma:** Firma adı, firma kodu, e-posta ve en az 12 karakterlik bir parola girin. Firma kodu adınızdan kendiliğinden oluşur, değiştirebilirsiniz. **Bu kodu not alın, her girişte sorulur.** Kaydı yapan kişi yönetici olur.

**Giriş:** Firma kodu, e-posta ve parolanızla girin.

**Parolanızı unuttuysanız:** **Parolamı unuttum**'a basın. E-postanıza gelen bağlantı 30 dakika geçerlidir.

**Çıkış:** Sol alttaki **Çıkış yap** düğmesini kullanın. Ortak bilgisayarlarda mutlaka çıkış yapın.

## Stok ekranı
![Stok ekranı: ürün listesi, arama ve filtreler](stok_takip_otomasyonu_15_faz/docs/gorseller/stok.png)

- **Arama:** Ürün adı, SKU (stok kodu) veya barkod yazın.
- **Filtreler:** Kategori seçin ya da **Kritik stok** ile yalnızca azalan ürünleri görün. Stoğu kritik eşiğin altına inen ürünün yanında **Kritik** yazar.
- **Ürün ekle:** Sağ üstteki düğmeyle tek ürün ekleyin.
- **Düzenleme:** Satırın sonundaki kalem simgesine basın. Yönetici ürünü buradan silebilir; stoğu sıfır olmayan ürün silinemez.

Ürün formundaki bazı alanlar:

| Alan | Anlamı |
|---|---|
| SKU | Ürüne verdiğiniz benzersiz kod |
| Kritik eşik | Stok bunun altına inince uyarı gelir |
| Emniyet stoğu | Beklenmedik satışlar için elde tutulacak miktar; 0 ise sistem hesaplar |
| Teslim süresi | Siparişin kaç günde geldiği; boşsa firma varsayılanı kullanılır |
| Birim maliyet | Sipariş hesabında kullanılır |

### Stok hareketi girme
![Stok hareketi penceresi](stok_takip_otomasyonu_15_faz/docs/gorseller/stok-hareketi.png)

Üründeki **Stok hareketi** düğmesine basın, türü ve miktarı girip **Kaydet** deyin.

| Tür | Ne zaman kullanılır | Ne yazılır |
|---|---|---|
| Giriş | Mal geldiğinde | Gelen miktar |
| Çıkış | Mal çıktığında | Çıkan miktar |
| İade | Ürün geri alındığında | İade alınan miktar |
| Sayım | Rafı saydığınızda | **Rafta saydığınız toplam**, fark değil |

Yanlış kayıt silinmez; ters yönde yeni bir hareket veya sayım girerek düzeltin.

## Excel veya CSV ile veri yükleme
![Veri yükle sayfası](stok_takip_otomasyonu_15_faz/docs/gorseller/veri-yukle.png)

1. **Veri yükle** sayfasında **Boş şablon** yanındaki **Excel** veya **CSV**'yi indirin.
2. Şablonu doldurun, sütun başlıklarını değiştirmeyin.
3. Dosyayı seçin. Önce inceleme sonucu gösterilir, **henüz hiçbir şey kaydedilmez**.
4. Hatalı satırlar satır numarasıyla listelenir. Dosyayı düzeltip yeniden seçin ya da kaydet düğmesine basın; hatalı satırlar atlanır.

Dosya en fazla 50 MB ve 500.000 satır olabilir.

**Ürünler:** `sku` zorunludur, yeni üründe `ad` da gerekir. Aynı SKU kayıtlıysa ürün güncellenir, boş hücreler eski değeri değiştirmez. `baslangic_stogu` yalnızca yeni ürünlerde kullanılır.

**Geçmiş satışlar:** `sku`, `satis_tarihi` (örneğin 31.12.2025) ve `miktar` zorunludur. Ürünler önceden eklenmiş olmalıdır. Bu dosya stoğu değiştirmez, yalnızca tahmin için kullanılır.

## Tahminler
![Tahminler sayfası: en acil siparişler](stok_takip_otomasyonu_15_faz/docs/gorseller/tahminler.png)

**Tahmini güncelle**'ye basınca satışlarınız incelenir, 90 günlük talep ve sipariş önerileri hesaplanır. Listede en acil ürün en üsttedir. Sağda önerilen sipariş tarihi ve miktarı, altında stoğun ne zaman biteceği yazar.

- Tahmin kendiliğinden yenilenmez. Yeni satış yükledikten sonra yeniden güncelleyin.
- Satış geçmişi 30 günden kısa olan ürünlerin tahmini güvenilir değildir. Geçmiş uzadıkça tahmin iyileşir.

## Ürün tahmini ve senaryolar
![Ürün tahmini sayfası ve senaryo aracı](stok_takip_otomasyonu_15_faz/docs/gorseller/urun-tahmini.png)

Listede bir ürüne basın.

- **30 günlük isabet:** Sistemin, görmediği son dönemin satış toplamını ne kadar yakın tahmin ettiği.
- **Yeterli geçmiş yok:** Tahmin henüz sınanamadı, dikkatli kullanın.
- **Şöyle olsa ne olur?:** Kaydırıcılarla talebi %50 azaltıp %100'e kadar artırabilir, teslimatı 30 güne kadar geciktirebilirsiniz. Sonuçlar hemen değişir, **hiçbir şey kaydedilmez**. **Sıfırla** ilk duruma döndürür.
- **Grafikler:** İlki geçmiş ve beklenen satışı, ikincisi kalan stoğu gösterir. **%95 aralık**, satışın büyük olasılıkla içinde kalacağı bölgedir. **Sayıları tablo olarak göster** aynı bilgiyi tablo olarak açar.

Tahminler kesin sonuç değildir. Kampanya veya bayram gibi bildiğiniz durumları kararınıza siz katın.

## Sipariş formu
![Satın alma formu](stok_takip_otomasyonu_15_faz/docs/gorseller/siparis-formu.png)

1. **Tahminler** sayfasında **Sipariş formu**'na basın. 7 gün içinde sipariş edilmesi gerekenler seçili gelir.
2. Ürünleri işaretleyin, miktarları gerekirse değiştirin. İsterseniz tedarikçi ve not yazın.
3. **PDF indir** veya **Excel indir**'e basıp dosyayı tedarikçinize kendiniz gönderin.

Form sistemde saklanmaz ve stoğu değiştirmez. Mal gelince **Giriş** hareketi yapın; ürün o zamana kadar öneri listesinde kalır. Formda en fazla 200 ürün olabilir.

Yönetici buradan para birimini değiştirebilir. Tutarlar kurla çevrilmez: 100, yine 100 olarak kalır.

## Bildirimler
Sol üstteki zil, okunmamış bildirim sayısını gösterir. Stok kritik eşiğin altına indiğinde ve tahmin bittiğinde ya da tamamlanamadığında bildirim gelir. Bir kişi okuyunca bildirim firmadaki herkes için okunmuş olur. Dosyayla eklenen ürünler bildirim üretmez; onları **Kritik stok** filtresinde görün.

## Kısayollar ve görünüm
![Komut paleti](stok_takip_otomasyonu_15_faz/docs/gorseller/komut-paleti.png)

- **Ctrl+K:** Ürün veya sayfa arar; ürün ekleme ve stok hareketi gibi işlemleri klavyeyle açar.
- **Esc:** Açık pencereyi kapatır.
- **Tema:** Sol alttan açık, koyu veya sistemle aynı görünümü seçin.
- Site telefonda da çalışır; menü düğmesiyle sayfalara ulaşırsınız.

## Kim ne yapabilir
| İşlem | Yönetici | Depo sorumlusu | Analist |
|---|:-:|:-:|:-:|
| Stok ve tahminleri görme | ✓ | ✓ | ✓ |
| Ürün ekleme, stok hareketi, veri yükleme | ✓ | ✓ | – |
| Tahmini güncelleme, sipariş formu | ✓ | ✓ | – |
| Ürün silme, para birimi | ✓ | – | – |

Her firma yalnızca kendi verisini görür. Firmaya yeni kullanıcı eklemek için şu an bir ekran yok; bunu sistemi kuran kişi yapar.

## Sık karşılaşılan durumlar
| Durum | Ne yapmalı |
|---|---|
| "Firma kodu, e-posta veya parola hatalı" | Firma **adını** değil **kodunu** yazdığınızı denetleyin |
| Parola e-postası gelmedi | Gereksiz posta klasörüne ve yazdığınız firma koduna bakın |
| Öneri listesi boş | **Tahmini güncelle**'ye basın; yine boşsa 90 gün içinde sipariş gerekmiyordur |
| "Yeterli geçmiş yok" | O ürün için daha fazla geçmiş satış yükleyin |
| Ürün silinemiyor | Stoğunu önce **Sayım** ile 0 yapın |
| Satış dosyasında satırlar hatalı | SKU'ların kayıtlı olduğunu ve tarih biçimini denetleyin |
| "Bu sayfa için yetkiniz yok" | Yöneticinizden yetki isteyin |
