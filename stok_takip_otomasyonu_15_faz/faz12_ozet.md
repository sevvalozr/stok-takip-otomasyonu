# Faz 12 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- **Tasarım sistemi:** Tailwind 4 ve Shadcn/UI (Radix).
- **Oturum ekranları:** `/giris`, `/kayit`, `/parola-unuttum`, `/parola-sifirla`.
- **Stok ekranı (`/inventory`):** arama, barkod okutma, kategori ve kritik stok filtresi, stok hareketi, ürün ekleme, düzenleme ve silme.
- **API istemcisi:** türler OpenAPI belgesinden üretilir. Süresi dolan anahtar yenilenir ve istek bir kez yinelenir; sekmeler sırayla yeniler.
- **Anında tepki:** stok hareketi ekranda hemen görünür, sunucu reddederse geri alınır. Bağlantı koparsa hareket yinelenmez, kaydedilmiş olabileceği bildirilir.
- **Mobil:** menü çekmeceye, satırlar karta dönüşür.
- **Güvenlik:** her yanıtta değişen anahtarlı CSP. Erişim anahtarı yalnızca bellekte.

**Backend değişiklikleri:** ürün listesinde sayfa sınırı 100'den 500'e çıktı; oturum yenilemeye 10 saniyelik tolerans eklendi.

## Çalıştırma
Docker ve API açıkken `frontend` klasöründe `npm run dev`, sonra http://localhost:3000. Adres `127.0.0.1` değil `localhost` olmalı; aksi halde oturum çerezi çalışmaz.

- Birim testleri: `npm test`
- Uçtan uca testler: `npm run build`, ardından `npm run test:e2e`. 3000 ve 8000 portları boş olmalı. API test veritabanıyla kendiliğinden açılır.
- API değişince türleri yenilemek: `backend` içinde `app.openapi()` çıktısı `frontend/openapi.json` olarak yazılır, sonra `npm run api:types`.

## Kaydırma hızı
10.000 satır, gerçek Chrome penceresi, 60 Hz ekran, üretim derlemesi. Her ölçüm 300 kare.

| Durum | FPS | Karelerin %95'i (ms) | En uzun kare (ms) |
|---|---|---|---|
| Sayfalar yüklenirken | 59,8 | 16,9 | 33,1 |
| Tümü yüklü | 60 | 16,9 | 17,1 |
| Çok hızlı kaydırma (karede 1.500 piksel) | 59,6 | 16,9 | 33,6 |
| İşlemci 4 kat yavaşlatılmış | 59,6 | 16,8 | 33,3 |

Sayfada aynı anda en fazla 32 satır bulundu.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| Uçtan uca (gerçek API ve Chrome) | 10 test geçti |
| Birim testleri (arayüz) | 29 test geçti |
| `pytest` (backend) | 286 test geçti |
| Üç sekmede eş zamanlı yenileme, 12 kez üst üste F5 | Oturum açık kaldı |
| 375 piksel genişlik | Taşma yok, dokunma alanları en az 44 piksel |
| Biome, tür denetimi, `ruff`, `mypy --strict`, `npm audit` | Hatasız |

## Bulunup düzeltilenler
- Hızlı F5 oturumu kapatıyordu. Yeni kullanılmış yenileme anahtarı artık 10 saniye boyunca kabul ediliyor. Bu sırada önceki yanıtın anahtarı geçersiz sayılır; anahtar çalınmışsa diğer tarafın sonraki yenilemesi oturumu kapatır.
- Telefonda menü düğmesi 36 pikseldi.

## Bilinmesi gerekenler
- Başka bir kullanıcının değişikliği ekrana kendiliğinden gelmez; "Listeyi yenile" gerekir.
- Arama ve kritik stok filtresi birlikte kullanılamaz (backend kısıtı).
- Gerçek telefon, el terminali ve barkod okuyucuyla denenmedi; telefon ekranı ve klavye girişi taklit edildi. Safari ve Firefox denenmedi.
- Derleme, yazı tipini Google'dan indirir; derlerken internet gerekir. Kullanıcının tarayıcısı Google'a bağlanmaz.

## Sonraki fazlar için kurallar
- Oturum gerektiren istekler `api`, açık uç noktalar `publicApi` ile yapılmalı; hatalar `unwrap` ve `errorMessage` ile işlenmeli.
- Yeni sayfalar `AppShell` kullanmalı ve `nav-links.tsx` içindeki listeye eklenmeli.
- Miktar hesabı `lib/quantity.ts` ile yapılmalı.
- Canlıya alırken `NEXT_PUBLIC_API_URL` derleme öncesinde verilmeli; API ve arayüz aynı ana alan adında olmalı.
