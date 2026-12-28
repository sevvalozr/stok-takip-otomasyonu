# Faz 15: Yük Testi, Güvenlik Denetimi ve Canlıya Alım (Go-Live)

**Hedef:** Sistemin yüksek kullanıcı trafiği altında çökmeden çalıştığını kanıtlamak, güvenlik taramalarını tamamlamak ve otomatik yedeklemeli canlı ortamı yayına almak.
**Bağlam Kuralı:** Sadece `docker/`, `.github/workflows/` ve `tests/load/` klasörleriyle çalışın.

---

## TODO Listesi
- [x] **Konteynerizasyon:** Tüm servisler (Frontend, FastAPI Backend, Celery Worker, PostgreSQL, Redis) için çok aşamalı (Multi-stage) üretim `Dockerfile` ve `docker-compose.prod.yml` dosyalarını hazırla.
- [x] **Güvenlik Denetimi:** `pip-audit` ve `npm audit` ile bağımlılık taraması yap; Nginx üzerinde `CSP`, `HSTS`, `X-Frame-Options` güvenlik başlıklarını ve log maskelemeyi (Log Masking) doğrula.
- [x] **Yüksek Trafik Stres Testi:** **k6** veya **Locust** ile 5.000+ eşzamanlı kullanıcı simülasyonu çalıştır; p95 API yanıt süresinin **200ms altında** olduğunu doğrula.
- [x] **CI/CD ve İzleme:** GitHub Actions ile otomatik test/güvenlik hattı kur; canlı hata takibi için **Sentry**, sistem metrikleri için **Prometheus + Grafana** bağla.
- [ ] **Otomatik Yedekleme ve Go-Live:** PostgreSQL için saatlik artımlı ve günlük tam otomatik şifreli yedekleme planını devreye al ve sistemi canlıya al.
  - Yedekleme hazır ve geri yüklemesi denendi. Canlıya alma, sunucu ve alan adı bekliyor: `docs/canliya_alma.md`
