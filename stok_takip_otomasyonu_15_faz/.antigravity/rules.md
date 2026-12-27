# Antigravity Sistem Kuralları

Bu kurallar, Google Antigravity ajanı tarafından tüm geliştirme süreçlerinde otomatik olarak uygulanmalıdır:

1. **Plan-Önce (Plan-First) Zorunluluğu:** Herhangi bir kod dosyası oluşturmadan veya değiştirmeden önce mutlaka `implementation_plan.md` oluştur ve kullanıcı onayını bekle.
2. **Modülerlik ve Satır Sınırı:** Hiçbir kod dosyası 300 satırı geçmemelidir. Sorumlulukları alt modüllere (`services/`, `routers/`, `components/`, `utils/`) böl.
3. **Katı Tip Güvenliği:** Python tarafında tüm fonksiyon parametreleri ve dönüş değerleri için Type Hints + Pydantic; TypeScript tarafında `strict: true` ve açık interface tanımları zorunludur.
4. **Güvenlik Önceliği (Zero-Trust):** Tüm veritabanı sorgularında `tenant_id` izolasyonunu zorunlu tut. Kullanıcı girdilerini doğrulamadan işleme alma, hassas verileri loglama.
5. **Asenkron Performans:** Tüm I/O, API ve veritabanı işlemleri `async/await` mimarisiyle yazılmalıdır.
6. **Token Tasarrufu:** Dosyaların tamamını baştan sona yeniden yazmak yerine yalnızca değişen blokları (diff) üret. Gereksiz açıklama metinlerinden kaçın.
7. **Faz Kapanış Özeti:** Her faz tamamlandığında yapılan işlemleri ve doğrulama sonuçlarını içeren kısa bir `walkthrough.md` / faz özeti oluştur.
