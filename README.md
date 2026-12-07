[stok_takip_ve_talep_tahmin_otomasyonu.md](https://github.com/user-attachments/files/35978083/stok_takip_ve_talep_tahmin_otomasyonu.md)

# Akıllı Stok Takip ve Talep Tahmin Otomasyonu

## 1. Yönetici Özeti (Executive Summary)

Bu proje; işletmelerin envanter yönetimindeki belirsizlikleri ortadan kaldırmak, geçmiş satış verilerini analiz ederek geleceğe yönelik doğru talep tahminleri (demand forecasting) oluşturmak ve stok yenileme süreçlerini otonom hale getirmek amacıyla geliştirilmiş yeni nesil bir **Stok Takip ve Talep Tahmin Otomasyonu**dur. Sistem, mevcut statik takip süreçlerinin yarattığı maliyetleri ve operasyonel hataları minimize ederek işletmelere veri odaklı karar alma yeteneği kazandırır.

## 2. Problem Tanımı

Günümüzde pek çok işletme (özellikle KOBİ'ler, e-ticaret girişimleri ve perakende zincirleri) envanter yönetimini hala statik tablolar, periyodik sayımlar veya sadece mevcut stok miktarını gösteren temel yazılımlar üzerinden yürütmektedir. Bu yaklaşım beraberinde kritik operasyonel ve finansal sorunlar getirmektedir:

* **Stok Tükenmesi (Stock-out) ve Satış Kaybı:** Talepteki ani artışların veya mevsimsel dalgalanmaların öngörülememesi nedeniyle en çok satan ürünlerin stoklarının tükenmesi, doğrudan ciro ve müşteri kaybına yol açmaktadır.
* **Aşırı Stoklama (Overstocking) ve Sermaye Bağlanması:** "Stoksuz kalmayayım" endişesiyle yapılan plansız alımlar, ürünlerin depoda beklemesine, nakit akışının (işletme sermayesinin) stoğa bağlanmasına ve bozulabilir/modası geçebilir ürünlerde fire (zayiat) oranlarının artmasına neden olmaktadır.
* **Operasyonel Hatalar ve Zaman Kaybı:** Tekrarlayan veri girişleri, sayım uyuşmazlıkları ve parçalı sipariş oluşturma süreçleri personelin zamanını verimsiz kullanmasına ve kritik tedarik kararlarının gecikmesine sebep olmaktadır.
* **Veri Körlüğü:** Geçmiş satış verileri sistemlerde birikse dahi, bu veriler anlamlı içgörülere ve geleceğe dönük aksiyon planlarına dönüştürülememektedir.

## 3. Çözüm Mimarisi

Proje, ham satış verilerini işleyerek otomatik sipariş ve stok optimizasyonu önerilerine dönüştüren modüler ve ölçeklenebilir bir mimari üzerine inşa edilmiştir. Sistem 4 temel katmandan oluşmaktadır:

```text
+-------------------------------------------------------------------+
|                     4. SUNUM VE AKSİYON KATMANI                   |
|  [Yönetici Dashboard]  |  [Akıllı Uyarılar]  |  [Otomatik Sipariş] |
+-------------------------------------------------------------------+
                                  ^
                                  |
+-------------------------------------------------------------------+
|                 3. YAPAY ZEKA VE TAHMİNLEME MOTORU                |
|  [Zaman Serisi Analizi] | [Mevsimsellik Tespiti] | [Güvenlik Stoğu] |
+-------------------------------------------------------------------+
                                  ^
                                  |
+-------------------------------------------------------------------+
|                   2. VERİ İŞLEME VE DEPOLAMA (ETL)                |
|  [Veri Temizleme]      | [İlişkisel Veritabanı] | [Stok Hareketleri] |
+-------------------------------------------------------------------+
                                  ^
                                  |
+-------------------------------------------------------------------+
|                   1. VERİ TOPLAMA VE ENTEGRASYON                  |
|  [ERP / Muhasebe API]  | [E-Ticaret Platformları] | [POS Sistemleri] |
+-------------------------------------------------------------------+
```

### Katmanların Detayları:

1. **Veri Toplama ve Entegrasyon Katmanı:** REST API'ler ve Webhook'lar aracılığıyla işletmenin mevcut POS cihazları, e-ticaret altyapıları (Trendyol, Hepsiburada, Shopify vb.) ve ERP/ön muhasebe yazılımları ile gerçek zamanlı konuşur. Anlık satış, iade ve mal kabul verilerini sisteme aktarır.
2. **Veri İşleme ve Depolama (ETL) Katmanı:** Gelen ham verilerdeki tutarsızlıkları (eksik kayıtlar, aykırı değerler/anomaliler) temizler. Geçmiş satış tarihçesini ürün bazlı (SKU) olarak ilişkisel ve zaman serisi tabanlı veritabanlarında yapılandırır.
3. **Yapay Zeka ve Tahminleme Motoru:**
   * **Talep Tahmini:** Geçmiş satış trendlerini, haftalık/aylık döngüleri ve mevsimsellik etkilerini (örneğin bayramlar, indirim dönemleri) analiz ederek gelecek 7, 30 ve 90 günlük talep projeksiyonları çıkarır.
   * **Dinamik Yeniden Sipariş Noktası (ROP - Reorder Point):** Tedarikçi teslim sürelerini (Lead Time) ve talep değişkenliğini hesaplayarak her ürün için dinamik **Güvenlik Stoğu (Safety Stock)** ve sipariş verilmesi gereken kritik eşik seviyelerini otomatik günceller.
4. **Sunum ve Aksiyon Katmanı (Otomasyon):**
   * Kullanıcılara anlık stok sağlığını, kritik stok uyarılarını ve ölü stok (slow-moving) analizlerini sunan etkileşimli bir kontrol paneli (Dashboard) sağlar.
   * Kritik seviyeye düşen ürünler için tedarikçilere gönderilmeye hazır **otomatik satın alma sipariş taslakları (PO)** oluşturur ve ilgili yöneticilere e-posta/bildirim yoluyla onay sunar.

## 4. Kullanılan Teknolojiler (Tech Stack)

Sistemin yüksek performanslı, ölçeklenebilir ve kesintisiz çalışabilmesi için modern yazılım geliştirme ve veri bilimi teknolojileri tercih edilmiştir:

* **Backend ve API Geliştirme:** Python (FastAPI / Django) veya Node.js — Yüksek eşzamanlılık (concurrency) sağlayan, hızlı ve güvenli RESTful API servisleri.
* **Yapay Zeka ve Veri Bilimi:**
  * *Veri İşleme:* Pandas, NumPy (ETL süreçleri ve veri manipülasyonu).
  * *Tahminleme Modelleri:* Meta Prophet, Statsmodels (ARIMA/SARIMA), Scikit-learn ve XGBoost (Zaman serisi analizi ve çok değişkenli talep tahmini).
* **Veritabanı ve Önbellekleme:**
  * *İlişkisel & Zaman Serisi Veritabanı:* PostgreSQL (TimescaleDB eklentisi ile yüksek hacimli satış ve stok hareketlerinin hızlı sorgulanması).
  * *Önbellekleme ve Kuyruk Yönetimi:* Redis ve Celery (Arka planda çalışan periyodik tahminleme görevleri ve anlık bildirim tetikleyicileri).
* **Frontend (Kullanıcı Arayüzü):** React.js veya Next.js, Tailwind CSS ve Chart.js / Recharts (Etkileşimli grafikler, stok ısı haritaları ve yönetim paneli).
* **Entegrasyon ve Otomasyon:** Webhook dinleyicileri, ERP/Pazaryeri REST API bağlayıcıları ve SMTP / Slack / Telegram bildirim servisleri.
* **DevOps ve Dağıtım (Deployment):** Docker, Docker Compose ve CI/CD süreçleri ile bulut tabanlı (AWS / DigitalOcean) konteyner mimarisi.

## 5. Hedef Kitle

Bu otomasyon sistemi, envanter yönetimi yapan ancak büyük kurumsal ERP sistemlerinin yüksek lisans ve kurulum maliyetlerini karşılamak istemeyen veya mevcut sistemine akıllı tahminleme yeteneği kazandırmak isteyen geniş bir yelpazeye hitap etmektedir:

* **E-Ticaret İşletmeleri ve Pazaryeri Satıcıları:** Çoklu kanallarda satış yapan, stok senkronizasyonu ve kampanya dönemlerindeki talep patlamalarını yönetmekte zorlanan satıcılar.
* **Perakende Mağazalar ve Zincirler:** Hızlı tüketim ürünleri (FMCG), giyim, kozmetik ve elektronik gibi ürün çeşitliliği (SKU sayısı) yüksek olan işletmeler.
* **KOBİ Ölçeğindeki Üreticiler ve Toptancılar:** Hammadde tedariğini üretim planlamasına göre optimize etmek isteyen imalatçılar ve dağıtım ağını yöneten toptancılar.
* **Gıda ve İlaç Sektörü İşletmeleri:** Son kullanma tarihi (SKT) hassasiyeti bulunan, bozulma riski nedeniyle stok devir hızını (inventory turnover) maksimumda tutması gereken işletmeler.

## 6. Kazanımlar ve Beklenen Etkiler

Sistemin işletmelere entegre edilmesiyle birlikte hem operasyonel süreçlerde hem de finansal tablolarda ölçülebilir iyileşmeler hedeflenmektedir:

| Kazanım Alanı | Mevcut Yaklaşımlar | Akıllı Otomasyon Sonrası Beklenen Etki |
| :--- | :--- | :--- |
| **Stok Maliyetleri** | Yüksek depolama ve elde bulundurma maliyeti | Gereksiz stok alımının önlenmesiyle **%15 - %25 maliyet düşüşü** |
| **Satış Kayıpları** | Stok tükenmesi kaynaklı kaçan satış fırsatları | Kritik ürünlerin her zaman rafta olmasıyla **%95+ stok bulunabilirliği** |
| **Operasyonel Verimlilik** | Tekrarlayan sayım ve sipariş hazırlama (Saatler süren iş yükü) | Otomatik veri akışı ve sipariş taslakları ile **%70 zaman tasarrufu** |
| **Nakit Akışı (Cash Flow)** | Hareketsiz ürünlere bağlanan sermaye | Stok devir hızının artmasıyla **daha likit ve sağlıklı işletme sermayesi** |
| **Karar Alma Süreci** | Sezgisel ve geçmişe dönük tahminler | Yapay zeka destekli, **veriye dayalı ve proaktif tedarik yönetimi** |

### Özet Değer Önerisi

Bu proje, işletmeleri **reaktif** (stok bittikten sonra sipariş veren) bir yapıdan çıkarıp **proaktif** (stok bitmeden, gelecek talebi öngörerek tam zamanında ve doğru miktarda tedarik sağlayan) otonom bir yapıya dönüştürür.
