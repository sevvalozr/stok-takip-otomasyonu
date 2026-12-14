# Faz 03: Zero-Trust Kimlik Doğrulama ve Yetkilendirme

**Hedef:** Kullanıcı hesaplarını ve oturumlarını en güncel kriptografik standartlarla korumak.
**Bağlam Kuralı:** Sadece `backend/auth/` ve `backend/models/user.py` dosyalarını bağlam olarak verin.

---

## TODO Listesi
- [ ] Parolaları veritabanına kaydetmeden önce **Argon2id** (veya Bcrypt) algoritması ile tuzlayarak (salting) hash'le.
- [ ] Çift token mimarisini kur: Kısa ömürlü (15 dk) `Access Token` + `HttpOnly`, `Secure`, `SameSite=Strict` çerezinde saklanan `Refresh Token`.
- [ ] Refresh Token rotasyonu (Token Rotation) ekleyerek çalınan tokenların tekrar kullanılmasını engelle.
- [ ] Rol Tabanlı Erişim Kontrolü (**RBAC**) middleware'i yaz: `Admin`, `Depo_Sorumlusu`, `Analist` rollerinin uç nokta yetkilerini ayır.
- [ ] Kayıt, giriş, parola sıfırlama ve token yenileme endpoint'lerini Pydantic şemalarıyla tam doğrulamalı olarak yaz.
- [ ] **Faz Doğrulama:** Yetkisiz rol ile admin endpoint'ine erişim denemesi yapıp `403 Forbidden` döndüğünü doğrula (`faz03_ozet.md`).
