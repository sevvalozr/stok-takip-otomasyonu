# Faz 04 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- Redis 8.12.2 (parolalı, yalnızca `127.0.0.1:6379`).
- Hız sınırı: giriş, kayıt ve sıfırlama için IP başına dakikada 5, giriş ve sıfırlamada ayrıca hesap başına 5; diğer istekler için kullanıcı veya IP başına dakikada 120.
- `backend/app/core/encryption.py`: AES-256-GCM alan şifreleme (`get_settings().field_cipher`).
- CORS, güvenlik başlıkları, 1 MB gövde sınırı, genel hata yakalayıcı ve katı istek doğrulaması.

## Doğrulama
| Kontrol | Sonuç |
|---|---|
| `pytest` | 84 test geçti (31'i bu fazda eklendi) |
| Çalışan sunucuya saniyede 50, toplam 200 istek | 120'si geçti, 80'i `429` aldı |
| Altıncı giriş denemesi, sahte `X-Forwarded-For` ile | `429` |
| Farklı IP'lerden tek hesaba deneme | Altıncı deneme `429` |
| Redis durdurulduğunda | Giriş `503`; diğer istekler çalıştı; Redis açılınca düzeldi |
| Şifreli değeri değiştirme, başka firmaya veya alana taşıma | Çözülmedi |
| İzinsiz CORS adresi, hata ayrıntısı, parola yansıması | Engellendi |
| `ruff`, `mypy --strict` | Hatasız |

**Testte bulunup düzeltilen hata:** Ani yükte Redis bağlantı havuzu dolunca hız sınırı devre dışı kalıyordu. Artık istekler boş bağlantı bekliyor.

## Bilinmesi gerekenler
- `FIELD_ENCRYPTION_KEYS` kaybolursa şifreli veriler geri getirilemez. Şu an şifreli veri yok; hassas alanlar eklenmeden önce anahtarın güvenli bir yedeği alınmalı.
- Hesap başına sınır, bir saldırganın bilerek yanlış deneme yaparak bir kullanıcının girişini geçici olarak engellemesine izin verir. Parola denemelerini durdurmanın bedelidir.
- API `--no-proxy-headers` ile başlatılmalı; aksi halde uvicorn, aynı bilgisayardan gelen `X-Forwarded-For` başlığına güvenir. Faz 15'te yalnızca gerçek proxy adresi tanımlanmalı.

## Sonraki fazlar için kurallar
- İstek gövdeleri ve query modelleri `StrictRequest` sınıfından türemeli; yeni router'lar `main.py` içindeki korumalı listeye eklenmeli.
- Alış fiyatı ve iskonto alanları `field_cipher` ile şifrelenmeli; şifreli alanda veritabanı araması veya toplama yapılamaz.
- Faz 07: dosya yükleme uç noktası 1 MB sınırından ayrı tutulmalı.
