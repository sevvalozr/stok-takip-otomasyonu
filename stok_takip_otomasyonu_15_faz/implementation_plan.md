# Faz 13 Uygulama Planı: Tahmin Grafikleri ve Senaryo Aracı

**Durum:** Onaylandı ve uygulandı. Sonuçlar: `faz13_ozet.md`.
**Kapsam dışı:** Dosya yükleme sihirbazı ve sipariş formu (Faz 14); tahminin her gece kendiliğinden çalışması; yoldaki siparişlerin takibi.

## 1. Ekranlar
| Adres | İçerik |
|---|---|
| `/forecasts` | Siparişi en acil ürünler, ürün arama, "Tahmini güncelle" düğmesi ve ilerleme yüzdesi |
| `/forecasts/[id]` | Ürünün grafiği, isabet rozeti, tükenme tarihi ve senaryo aracı |

Menüye "Tahminler" eklenir. "Tahmini güncelle" düğmesini yalnızca Admin ve Depo Sorumlusu görür. Tahmin için arka plan işçisi açık olmalıdır; görev sırada beklerse ekran bunu söyler.

## 2. Backend değişiklikleri
TODO yalnızca arayüz klasörlerini sayıyor. Ancak üç bilgi bugün API'de yok:

- **Günlük satış geçmişi:** `GET /products/{id}/sales-history` son 365 günü, gün başına tek değer ve anomali işaretiyle verir. Anomali kuralı Faz 9'daki ile aynıdır, yeniden yazılmaz.
- **Senaryo girdileri:** `GET /products/{id}/reorder` bugünün tarihini, stoğu, geçerli teslim süresini, emniyet stoğunu ve öneriyi verir. Bugün öneri yalnızca toplu listede var.
- **Aylık isabet:** `forecast_totals` tablosuna bir alan eklenir (migration `0010`). Mevcut tahminlerde boş kalır; tahmin yeniden çalışınca dolar.

## 3. Grafik (Recharts)
- Geçmiş satış düz, tahmin kesikli çizgi; %95 aralık yarı saydam alan. Bugün, dikey çizgiyle gösterilir.
- Tarih aralığı alttaki sürgüyle veya "30 gün / 90 gün / Tümü" düğmeleriyle seçilir.
- Anomali günleri simgeyle işaretlenir; üzerine gelince veya dokununca miktar ve nedeni yazılır.
- Altında ikinci grafik kalan stoğu gösterir: satış ve stok ölçekleri farklı olduğundan tek eksende karışırlar. İki grafik aynı tarih aralığını kullanır.
- Grafik kodu yalnızca bu sayfada yüklenir; stok ekranı ağırlaşmaz.
- Recharts, ApexCharts yerine seçildi: React bileşeni olarak çalışır ve paketi daha küçüktür.

## 4. Senaryo aracı
- İki sürgü: talep değişimi (-%50 ile +%100) ve tedarik gecikmesi (0-30 gün). Klavyeyle de çalışır; "Sıfırla" düğmesi vardır.
- Hesap tarayıcıda yapılır, sürgü hareketinde sunucuya istek gitmez. Hiçbir şey kaydedilmez.
- **Talep** sürgüsü günlük tahminin tamamını aynı oranda değiştirir.
- **Gecikme** tek başına stoğu bitirmez; malın geliş gününü öteler. Bu yüzden iki sonuç gösterilir:

| Sonuç | Örnek |
|---|---|
| Sipariş verilmezse | "Stok 14 Ocak'ta tükenir (normalde 18 Ocak)" |
| Öneriye uyulursa | "Mal 17 Ocak'ta gelir, 3 gün stoksuz kalırsınız" |

- İkinci satırda sipariş günü ve miktarı normal plandaki gibi kalır; senaryo, planın ne kadar dayanıklı olduğunu gösterir. Yeni duruma göre en geç sipariş tarihi de yazılır.
- Tükenme tarihi, sipariş listesindeki hesapla aynı kuralı kullanır. İki dilde yazılan hesabın aynı kaldığını, ortak örneklerle iki tarafta çalışan testler denetler.

## 5. İsabet rozeti
TODO'daki "%94 Tahmin Güveni" ifadesi yerine **"30 günlük isabet: %78"** biçimini öneriyorum:

- "Güven" bir olasılık gibi okunur. Elimizdeki ölçü ise geçmişte ne kadar yanıldığımızdır.
- Mevcut günlük hata ölçüsü bu iş için uygun değil: Faz 10'daki gerçek veride ortalama hata %100'dü, rozet çoğu üründe %0 yazardı. Sipariş kararı için aylık toplam daha anlamlıdır.
- Hesap: modelin görmediği son 90 gün, üç adet 30 günlük toplama bölünür; isabet = 1 − toplam hata / toplam satış, en az 0.
- %94 gibi değerler düzenli satılan ürünlerde beklenir. Aynı gerçek veride 30 günlük genel isabet %47'ydi.
- Ölçülemeyen üründe yüzde yerine "Yeterli geçmiş yok" yazar. Rozetin yanında kısa açıklama bulunur.

## 6. Diğer durumlar
Tahmini olmayan ürün, hiç satışı olmayan firma, tahminin 14 günden eski olması, 0 stok ve 90 günden sonraya kalan tükenme için ayrı ve açık mesajlar gösterilir. Tahmin penceresi biterse hesap ortalama hızla sürer ve ekran bunu belirtir.

## 7. Deneme verisi
"Deneme Firma"da satış geçmişi yok, bu yüzden grafikler boş görünür. Yaklaşık 20 ürün ve 2 yıllık uydurma satış ekleyen bir komut yazıp bu firmada çalıştıracağım. "Mavi Kalem" ürününe ve başka firmalara dokunulmaz.

## 8. Doğrulama
- **Hesap testleri:** Elle hesaplanmış örnekler; her sürgü değeri için tarayıcı sonucu ile backend hesabının karşılaştırılması; talep artınca tükenme tarihinin ileri gitmemesi.
- **Tarayıcı testleri:** Sürgü hareketi, yakınlaştırma, anomali işareti, rozet, tahmini başlatma, Analist görünümü, 375 piksel ekran.
- **Hız:** Sürgü sürüklenirken kare süresi ölçülür. Hedef: işlemci 4 kat yavaşlatılmışken de güncellemenin 100 milisaniyenin altında kalması.
- **Güvenlik:** Yeni uçlarda başka firmanın ürününün görülemediği sınanır.
- Backend testleri, `ruff`, `mypy`, Biome, tür denetimi ve derleme.
- Sonuçlar `faz13_ozet.md` dosyasına yazılır.

## 9. Küçük temizlik
Next.js'in kendiliğinden eklediği `frontend/AGENTS.md` ayardan kapatılır ve silinir.
