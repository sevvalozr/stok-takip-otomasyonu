# Faz 06 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- `audit_service`: ürün, stok, kullanıcı, firma kaydı ve oturum işlemlerini kullanıcı, IP, eski ve yeni değerle yazar.
- `events/low_stock.py`: kritik stok uyarısını hareketle aynı transaction'da `notifications` tablosuna yazar.
- Uç noktalar: `GET /audit-logs` (yalnızca `Admin`), `GET /notifications`, `POST /notifications/{id}/read`, `GET /products?low_stock=true`.
- Migration `0005`: bildirim tablosu (RLS'li) ve `audit_logs` için değişikliği yasaklayan trigger.

## Doğrulama (gerçek PostgreSQL)
| Kontrol | Sonuç |
|---|---|
| `pytest` | 126 test geçti (17'si bu fazda eklendi) |
| Stok kritik eşiğin altına düşünce | Denetim kaydı ve bildirim birlikte oluştu |
| Eşzamanlı 100 çıkış, eşik bir kez geçiliyor | Tek bildirim, 100 eksiksiz denetim kaydı |
| Reddedilen işlem | Ne kayıt ne bildirim |
| Tablo sahibiyle `UPDATE`, `DELETE`, `TRUNCATE` | Trigger reddetti |
| Kayıtlarda parola, özet veya token | Bulunmadı |
| Uyarı koşulu ve trigger bilerek bozulduğunda | Testler başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

## Plandan fark
Uyarı iki seviyelidir: stok kritik eşiğin altına inince bir kez, emniyet stoğunun da altına inince bir kez daha ("acil"). Plandaki tek uyarıyla, stok yavaş yavaş azaldığında acil durum hiç bildirilmeyecekti.

## Bilinmesi gerekenler
- Kritik eşiği 0 olan ürün uyarı üretmez; varsayılan değer 0'dır.
- Trigger yanlışlıkla veya API üzerinden değişikliği engeller. Veritabanı yöneticisi trigger'ı kaldırabilir.
- Kritik stok filtresi ile arama aynı istekte kullanılamaz.
- IP ve e-posta kişisel veridir; saklama süresi Faz 15'ten önce kararlaştırılmalıdır.

## Sonraki fazlar için kurallar
- Veri değiştiren her yeni işlem `audit_service.record` çağırmalı; parola, token ve şifreli alanların açık hali verilmemeli.
- Stok değiştiren her yeni işlem `handle_stock_change` çağırmalı.
- Faz 07: toplu yükleme de hareket, denetim kaydı ve uyarı üretmeli.
