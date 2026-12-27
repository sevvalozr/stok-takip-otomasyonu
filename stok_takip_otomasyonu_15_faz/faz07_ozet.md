# Faz 07 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- `GET /imports/templates/{products|sales}.{csv|xlsx}`: örnek şablon.
- `POST /imports/{products|sales}`: aktarım; `?dry_run=true` ile hiçbir şey kaydetmeyen önizleme.
- `GET /imports`: geçmiş aktarımlar. Hepsi `Admin` ve `Depo_Sorumlusu` rollerine açık.
- `backend/app/imports/`: dosya denetimi, okuma, satır doğrulama, veritabanına yazma.
- Migration `0006`: `data_imports` tablosu (RLS'li) ve API rolüne geçici tablo yetkisi.
- Testler `pytest -n 4` ile paralel çalışır; her işçinin kendi test veritabanı vardır.

## Hız ve bellek (yerel makine, çalışan sunucu, gerçek PostgreSQL)
| Dosya | Süre | Sonuç |
|---|---|---|
| CSV, 50.000 ürün; 500 zararlı formül, 1.000 hatalı satır | 21,5 sn | 49.000 eklendi, 1.000 hata raporlandı, 500 formül temizlendi |
| CSV, 100.000 satış | 12,5 sn | 98.000 eklendi, 2.000 hata |
| Excel, 50.000 ürün | 31,5 sn | 50.000 eklendi |
| Aynı ürün dosyası yeniden | 4,9 sn | Değişen ürün yok |

Sunucu belleği en çok 124 MB oldu (boşta 102 MB). Aktarım sürerken `/health` ortanca 2-4 ms, en kötü 179 ms içinde yanıt verdi.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 184 test geçti (58'i bu fazda eklendi) |
| Sahte uzantı, makrolu Excel, zip bombası, XML saldırısı, sınırı aşan dosya | Reddedildi |
| Yetkisiz kullanıcı | Dosya okunmadan reddedildi |
| Önizleme | Hiçbir şey yazmadı, raporu gerçek aktarımla aynı |
| Aynı satış dosyası, eşzamanlı 4 yükleme | Yalnızca biri aktarıldı |
| Formül temizliği, yetki, önizleme, barkod ve zip denetimi bilerek bozulduğunda | 11 test başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

Geliştirme sırasında bulunup kapatılan iki açık: bozuk Excel verisi 500 hatası veriyordu; sahte satır numarası içeren küçük bir Excel sunucuyu uzun süre meşgul edebiliyordu. İkisinin de testi var.

## Plandan ve belgeden farklar
- Polars veya Pandas yerine satır satır okuma kullanıldı. Sürenin çoğu okumada değil, veritabanının bütünlük denetimlerinde ve denetim kayıtlarında geçiyor.
- PostgreSQL, RLS açık tabloya `COPY` yapılmasına izin vermiyor; satırlar geçici tablo üzerinden yazılıyor.
- Ek paketler: `tzdata` (Türkiye saatine göre tarih denetimi) ve `pytest-xdist` (paralel test).
- Excel için ek sınır: en fazla 50 sütun.

## Bilinmesi gerekenler
- Süre satır sayısıyla artar. 500.000 satırlık ürün dosyası için kaba tahmin 3-4 dakikadır; ölçülmedi. İstek bu sürede açık kalır; Faz 11'de arka plana alınmalı.
- Aktarım, güncellediği ürünleri bitene kadar kilitler; bu ürünlerin stok hareketleri o sırada bekler.
- Satış aktarımı stoğu değiştirmez. Tekrar koruması dosyanın birebir aynısını yakalar; içeriği az da olsa değişen dosya yeni sayılır. Bu yüzden düzeltilen satırlar ayrı dosyada yüklenmeli.
- Boş hücre "değiştirme" demektir; dosyayla bir alan boşaltılamaz.
- `+` veya `-` ile başlayan ürün adı ve kodlarındaki bu işaret silinir, raporda uyarı olarak görünür.
- Kritik eşiğin altında stokla eklenen veya eşiği dosyayla yükseltilen ürün bildirim üretmez (tekli işlemlerde de böyledir); `GET /products?low_stock=true` listesinde görünür.

## Sonraki fazlar için kurallar
- Tahmin fazları satış geçmişini `sales_history` tablosundan okumalı.
- Faz 11: aktarımı arka plan görevine taşırken `import_service.run_import` kullanılmalı.
- Ön yüz önce `dry_run=true` ile raporu göstermeli, onaydan sonra aktarmalı.
