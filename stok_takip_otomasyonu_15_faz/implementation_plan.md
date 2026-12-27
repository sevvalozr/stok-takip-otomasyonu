# Faz 12 Uygulama Planı: Arayüz Temeli ve Stok Ekranı

**Durum:** Onaylandı ve uygulandı. Sonuçlar: `faz12_ozet.md`.
**Kapsam dışı:** Tahmin grafikleri (Faz 13); dosya yükleme sihirbazı, komut paleti, bildirimler, koyu tema ve sipariş formu (Faz 14); canlıya alma (Faz 15).

## 1. Ekranlar
| Adres | İçerik |
|---|---|
| `/giris`, `/kayit` | Giriş ve yeni firma kaydı |
| `/parola-unuttum`, `/parola-sifirla` | Parola sıfırlama; e-postadaki bağlantı bu adrese gider |
| `/inventory` | Stok listesi: arama, kategori ve kritik stok filtresi, stok hareketi |

Ana adres (`/`) stok listesine, oturum yoksa girişe yönlendirir. Menüde yalnızca çalışan sayfalar görünür.

## 2. Dosyalar ve paketler
| Yer | İçerik |
|---|---|
| `frontend/src/lib/` | API istemcisi, oturum, sorgu ayarları, biçimlendirme |
| `frontend/src/components/ui/` | Shadcn/UI bileşenleri |
| `frontend/src/components/layout/` | Kenar menü, üst çubuk, sayfa iskeleti |
| `frontend/src/app/` | Oturum sayfaları ve `inventory/` |

- **Çalışma:** Tailwind 4, Shadcn/UI (Radix), TanStack Query 5, TanStack Virtual 3, `sonner` (kısa bildirimler), `lucide-react` (simgeler).
- **Geliştirme:** Biome (kod denetimi), Vitest (birim testi), Playwright (kurulu Chrome ile; ayrıca tarayıcı indirilmez).
- API türleri backend'in OpenAPI belgesinden üretilir; elle yazılmaz. Üretilen bu dosya 300 satır sınırının dışındadır.

## 3. Oturum
- Erişim anahtarı yalnızca bellekte tutulur, `localStorage`'a yazılmaz. Yenileme anahtarını tarayıcı, sayfa kodunun okuyamadığı çerezde saklar.
- Süresi dolan istek, anahtar yenilenip bir kez kendiliğinden yinelenir. Yenilenemezse giriş sayfası açılır ve sonra kalınan sayfaya dönülür.
- Aynı anda tek yenileme isteği gider; sekmeler arasında da (Web Locks). Aksi halde backend oturumu iptal eder.
- Bir sekmede çıkış yapılınca diğerleri de çıkar ve önbellekteki veriler silinir.
- **Bilinen risk:** Yenileme yanıtı gelmeden F5'e basılırsa eski anahtar ikinci kez kullanılmış sayılır ve oturum kapanabilir. Bu önce sınanır. Olursa backend, yeni kullanılmış anahtarı 10 saniye boyunca hırsızlık saymaz. Bu, çalınan anahtarın fark edilmesini en fazla o kadar geciktirir.
- Sayfalara, yabancı kod çalışmasını engelleyen içerik güvenlik politikası (CSP) eklenir.

## 4. Stok listesi
- Yalnızca ekranda görünen satırlar çizilir. Kaydırdıkça sonraki sayfa kendiliğinden yüklenir.
- Backend değişikliği: ürün listesinde sayfa boyu üst sınırı 100'den 500'e çıkar. Aksi halde 10.000 ürünü gezmek 100 istek tutar ve dakikada 120 istek sınırına dayanır.
- **Stok hareketi:** Giriş, çıkış, iade ve sayım. Yeni miktar ekranda hemen görünür; sunucu reddederse eski değere döner ve nedeni yazılır. Son miktar her zaman sunucudan alınır.
- Bağlantı kesilirse hareket kendiliğinden yinelenmez; aksi halde aynı hareket iki kez kaydedilebilir.
- Yetkiye göre: Analist hareket düğmelerini görmez.
- Yüklenirken satır biçiminde iskelet; boş liste, hata ve sonuçsuz arama için ayrı ekranlar.

## 5. Telefon ve el terminali
- Dar ekranda menü çekmeceye, tablo satırları karta dönüşür. Dokunma alanları en az 44 piksel.
- Barkod okuyucu klavye gibi yazar: arama kutusuna okutulan barkod ürünü bulur.
- Klavyeyle kullanım ve ekran okuyucu etiketleri baştan eklenir.

## 6. Doğrulama
1. 10.000 satırlık listede gerçek Chrome ile kaydırma: kare hızı, en uzun kare ve sayfadaki satır sayısı. Ekran 60 Hz olduğundan ölçülebilecek en yüksek değer 60 FPS'dir. İşlemci 4 kat yavaşlatılarak da ölçülür.
2. Gerçek backend ile uçtan uca: kayıt, giriş, arama, stok hareketi, hatada geri dönme, çıkış.
3. Oturum: süresi dolan anahtar, aynı anda birçok istek, iki sekme, hızlı F5.
4. 375 piksel genişlikte taşma olmaması ve dokunma alanları.
5. Tür denetimi, kod denetimi, `npm run build` ve backend testleri temiz geçer. Sonuçlar `faz12_ozet.md` dosyasına yazılır.

## 7. Onay gereken karar
**Ürün ekleme ve düzenleme formu bu faza eklensin mi?** Belgelerin hiçbirinde açıkça yer almıyor; en yakını Faz 14'teki ilk kurulum sihirbazı.
- **Öneri: eklensin.** Form olmadan ekrandan ürün eklenemez ve liste Faz 14'e kadar yalnızca API üzerinden doldurulabilir. Tek bir form hem ekleme hem düzenleme için kullanılır; teslim süresi ve birim maliyet de buradan girilir. Ürün silme de eklenir (yalnızca stoğu sıfır olan ürün silinebilir).
- **Alternatif: eklenmesin.** Faz kısalır, ekran yalnızca listeleme ve stok hareketi içerir.
