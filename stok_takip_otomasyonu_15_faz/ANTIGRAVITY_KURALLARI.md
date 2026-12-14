# Antigravity Geliştirme Kuralları (`.antigravity/rules.md`)

Bu proje, **Google Antigravity** (agentic IDE) ortamında geliştirilmek üzere tasarlanmıştır. Maksimum verimlilik ve sıfır güvenlik açığı için kök dizindeki `.antigravity/rules.md` dosyası doğrudan IDE tarafından okunacak şekilde yapılandırılmıştır.

## Antigravity Temel Kuralları
1. **Plan-Önce (Plan-First) Yaklaşımı:** Kod üretmeden önce ajandan `implementation_plan.md` oluşturmasını isteyin. Onay vermeden kod yazımına geçilmesine izin vermeyin.
2. **Modüler Dosya Yapısı:** Tek bir dosyada 300 satırı aşan kod yazmaktan kaçının. Her servis, bileşen ve yardımcı fonksiyon kendi sorumluluğuna uygun ayrı dosyalarda tutulmalıdır.
3. **Artifact (Çıktı) Tabanlı İlerleme:** Her faz sonunda ajandan çalışan kodla birlikte kısa bir doğrulama özeti (`walkthrough.md`) ve test kanıtı isteyin.
4. **Bağlam Sınırlandırma (Context Scoping):** Ajana tüm projeyi taratmak yerine `@dosya_adi` veya `@klasor_adi` etiketleriyle yalnızca ilgili dosyaları bağlam olarak verin.
