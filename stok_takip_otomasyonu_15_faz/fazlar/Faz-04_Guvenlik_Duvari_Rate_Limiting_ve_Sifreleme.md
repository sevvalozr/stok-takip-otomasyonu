# Faz 04: Güvenlik Duvarı, Rate Limiting ve Veri Şifreleme

**Hedef:** API katmanını DDoS, kaba kuvvet saldırıları, enjeksiyon ve veri sızıntılarına karşı zırhlandırmak.
**Bağlam Kuralı:** Sadece `backend/middleware/` ve `backend/core/security.py` dosyalarıyla çalışın.

---

## TODO Listesi
- [ ] Redis destekli **Rate Limiting** (API istek sınırlama) middleware'i ekle (Giriş endpoint'leri için dakikada max 5 deneme, genel API için dakikada 120 istek).
- [ ] Hassas ticari veriler (tedarikçi alış fiyatları, özel iskonto oranları) için **AES-256 (Fernet)** tabanlı alan bazlı şifreleme (Encryption at Rest) yardımcı sınıfı yaz.
- [ ] Sıkı **CORS** politikası tanımla; yalnızca izin verilen frontend alan adlarına izin ver.
- [ ] Global hata yakalayıcı (Exception Handler) yaz; canlı ortamda stack trace veya veritabanı hata detaylarının kullanıcıya sızmasını engelle.
- [ ] Tüm gelen JSON ve query parametrelerinde katı Pydantic doğrulaması ve XSS/SQLi sanitizasyonu uygula.
- [ ] **Faz Doğrulama:** Saniyede 50 istek göndererek Rate Limiter'ın `429 Too Many Requests` döndüğünü doğrula (`faz04_ozet.md`).
