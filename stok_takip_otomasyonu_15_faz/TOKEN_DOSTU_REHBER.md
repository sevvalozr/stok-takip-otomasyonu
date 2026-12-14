# Token Dostu (Token-Friendly) Geliştirme Rehberi

Google Antigravity üzerinde çalışırken minimum token tüketimi ve maksimum odaklanma sağlamak için aşağıdaki stratejiler uygulanmalıdır.

## Token Dostu Geliştirme Stratejileri
1. **`.antigravityignore` Kullanımı:** Kök dizine eklenen `.antigravityignore` dosyası sayesinde `node_modules/`, `.venv/`, `__pycache__/`, `.git/`, `dist/`, `build/`, büyük veri setleri (`.csv`, `.xlsx`) ve log dosyaları ajan tarafından taranmaz.
2. **Kısa ve Net Komutlar (Atomic Prompts):** Her faz kendi içinde zaten atomik bir iş paketidir. Ajana yalnızca aktif fazın ilgili `.md` dosyasını (`@fazlar/Faz-01_...md`) verin.
3. **Diff (Fark) Odaklı Düzenleme:** Dosyanın tamamını yeniden yazdırmak yerine sadece değişen fonksiyonların güncellenmesini isteyin.
4. **Sohbet Geçmişini Sıfırlama:** Her yeni faza geçerken yeni bir ajan oturumu (New Session) başlatın ve sadece bir önceki fazın özet dokümanını bağlam olarak ekleyin.
5. **Tip Tanımları ve Şemalarla İletişim:** Veri yapılarını uzun uzun anlatmak yerine Pydantic / TypeScript interface şemalarını referans gösterin.
