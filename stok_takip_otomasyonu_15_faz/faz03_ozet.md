# Faz 03 Özeti

**Durum:** Tamamlandı.

## Yapılanlar
- `backend/app/auth/`: parola (Argon2id), token, oturum, hesap, parola sıfırlama ve rol denetimi.
- Uç noktalar: `/auth/register`, `login`, `refresh`, `logout`, `password-reset/request`, `password-reset/confirm`, `me`; yalnızca `Admin` için `/users`.
- Migration `0003`: `refresh_tokens`, `password_reset_tokens` (RLS'li) ve `find_active_tenant_id` fonksiyonu.
- Mailpit: yerel posta kutusu, http://localhost:8025.

## Doğrulama (gerçek PostgreSQL)
| Kontrol | Sonuç |
|---|---|
| `pytest` | 53 test geçti (29'u bu fazda eklendi) |
| `Depo_Sorumlusu` ve `Analist` ile `/users` | `403`; giriş yapılmamışsa `401` |
| Kullanılmış refresh token | Reddedildi, oturum iptal oldu |
| Aynı token ile 5 eşzamanlı yenileme | Yalnızca biri başarılı |
| Değiştirilmiş veya süresi dolmuş JWT (9 durum) | Hepsi reddedildi |
| Kapatılan kullanıcı veya firma | Erişim anında kesildi |
| Mailpit ile parola sıfırlama, çalışan sunucuda | Başarılı; günlükte parola veya token yok |
| Rol denetimi ve token iptali bilerek bozulduğunda | 4 test başarısız oldu |
| `ruff`, `mypy --strict` | Hatasız |

## Bilinmesi gerekenler
- Oturum, kullanılsa bile girişten 7 gün sonra biter; yenileme bu süreyi uzatmaz.
- `JWT_SECRET_KEY` 32 karakterden kısaysa API açılmaz.
- `Admin`, yeni kullanıcının ilk parolasını belirler; kullanıcı bunu parola sıfırlamayla değiştirebilir.

## Sonraki fazlar için kurallar
- Uç noktaları `CurrentUser` veya `require_roles(...)` ile koruyun; firma kimliğini istekten değil oturumdan alın.
- Faz 04: giriş, kayıt ve sıfırlama uç noktalarına hız sınırı gelmeden API internete açılmamalı.
- Faz 12: frontend aynı anda tek yenileme isteği göndermeli (sekmeler arası dahil); aksi halde ikinci istek oturumu iptal eder. Sıfırlama sayfasının yolu `/parola-sifirla`, token `#token=` parçasında.
