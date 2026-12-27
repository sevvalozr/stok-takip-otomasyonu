# Faz 01: Proje İskeleti ve Antigravity Konfigürasyonu

**Hedef:** Token dostu, modüler proje dizin yapısını kurmak ve Antigravity ajan kurallarını tanımlamak.
**Bağlam Kuralı:** Ajana sadece kök dizini verin; henüz iş mantığı kodu yazdırmayın.

---

## TODO Listesi
- [x] `backend/` (FastAPI - Python) ve `frontend/` (Next.js + TypeScript) ana klasörlerini birbirinden izole şekilde oluştur.
- [x] Hazır `.antigravityignore` ve `.antigravity/rules.md` dosyalarını proje kök dizininde doğrula.
- [x] Ortam değişkenleri için `.env.example` şablonunu oluştur; gerçek `.env` dosyasını `.gitignore` ve `.antigravityignore` içine al.
- [x] Backend için `pyproject.toml` / `requirements.txt`, Frontend için `package.json` temel bağımlılıklarını kur.
- [x] **Faz Doğrulama:** Klasör yapısının ve ignore kurallarının çalıştığını doğrula (`faz01_ozet.md` oluştur).
