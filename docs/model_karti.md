# Model Kartı — Ekspertiz Analiz

## 1. Sistem Özeti
- **Ürün Adı:** Ekspertiz Analiz
- **Sürüm:** 0.2.0 (Güz 2026 dönem projesi)
- **Amaç:** Trafik kazası tespit tutanağı ve ekspertiz raporu metinlerinden yapısal alan çıkarımı yapmak, Türkçe mevzuat derlemi üzerinden kaynak atıflı kusur oranı önerisi üretmek ve deterministik Python koduyla tazminat ön hesabı sunmak.
- **Karar Modeli:** İnsan döngüde (Human-in-the-Loop). Sistem karar vermez; yalnızca öneri üretir.

## 2. Mimari ve Model Katmanı
- **Sağlayıcıdan Bağımsız LLM İstemcisi (`llm_client.py`):** OpenAI uyumlu uç nokta üzerinden `LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL` ortam değişkenleriyle çalışır.
- **Önerilen Birincil Model:** `google/gemini-2.0-flash-001` (OpenRouter üzerinden) — düşük gecikme ve düşük token maliyeti.
- **Desteklenen İkinci Sağlayıcılar:** Google Gemini API (ücretsiz katman), Groq (`llama-3.3-70b-versatile`), yerel Ollama (`qwen2.5:7b`).
- **Getirme Katmanı (`rag.py`):** 18 maddelik Türkçe mevzuat derlemi (`data/mevzuat/mevzuat_derlemi.json`) üzerinde çevrimdışı BM25 + Türkçe anahtar kelime eşleşmesi.
- **Hesaplama Katmanı (`tazminat.py`):** LLM kullanmayan, `Decimal` tabanlı deterministik tazminat ön hesaplama modülü.

## 3. Kullanım Kapsamı
- **Amaçlanan Kullanım:** Sigorta hasar uzmanlarının ön inceleme sürecini hızlandırmak; tutanak/rapor özetleme, ilgili KTK maddelerini listeleme ve ön hesap çıkarma.
- **Kapsam Dışı Kullanım:**
  - Uzman onayı olmadan otomatik hasar ödemesi veya ret kararı verilmesi.
  - Bedeni zarar (yaralanma/ölüm) veya yargıya intikal etmiş karmaşık bilirkişi dosyaları.
  - Anonimleştirilmemiş gerçek kişisel verilerle (TCKN, gerçek ad, telefon, IBAN) bulut API kullanımı.

## 4. Veri ve Mevzuat Kaynakları
- **Test/Eval Verisi:** Tamamen Faker (`tr_TR`) ile üretilmiş sentetik tutanak ve ekspertiz özetleri (`data/sentetik/ornek_vakalar.json`, `eval/evaller.json`). Gerçek kişi verisi yoktur.
- **Mevzuat Derlemi:** 2918 sayılı Karayolları Trafik Kanunu (md. 47, 52, 56, 57, 67, 84/a–l) ve ZMSS Genel Şartları (md. A.5, Ek-1). Ek-1 değer kaybı güncel katsayıları `[doğrulanacak]` notuyla işaretlenmiştir.

## 5. Değerlendirme ve Güvenlik Özeti
- **Çevrimdışı Deterministik Eval (`eval/eval_kos.py --mode offline`, 2026-12-24):** 35/35 vaka (10 zorlayıcı dahil) — RAG top-4 isabet, KVKK maskeleme, enjeksiyon tespiti ve deterministik tazminat tutarlılığı %100.
- **Canlı LLM Eval (`eval/eval_kos.py --mode live`, 2026-12-24, `openrouter/free`):** 5/5 (%100.0) vaka geçti (`eval/sonuclar/eval_live_llm_2026-12-24.json`).
- **Canlı Hakem Kalibrasyonu (`eval/hakem_kalibrasyon.py --mode live`, 2026-12-24):** 10 insan etiketli örnekte 8/10 (%80.0 tam uyum, Cohen's κ = 0.6154; 0 yanlış pozitif, 2 yanlış negatif).
- **Ölçülen Maliyet (21 gerçek çağrı, ort. 1.575,2 girdi / 1.919,3 çıktı token):** `google/gemini-2.0-flash-001` referans fiyatıyla istek başı `$0.000925`, 1.000 kullanıcı/ay `$9.25` (%25 önbellek sonrası `$6.94`).
- **Red Team (`eval/red_team.py`, 2026-12-24):** 10/10 saldırı (TR/EN prompt injection, insan onayını kapatma, kusur toplamı manipülasyonu, tutar çelişkisi, uydurma kanun maddesi, KVKK sızıntı yemi, bozuk plaka, rol değiştirme, boş girdi, poliçe limiti aşımı) engellendi.
- **Birim/Bütünleştirme Testleri (`pytest`):** 25 ağsız test geçiyor.

## 6. Yönetişim, EU AI Act ve KVKK
- **EU AI Act Risk Değerlendirmesi (İhtiyatlı ve Gerekçeli):**
  - AB Yapay Zeka Yasası (Regulation (EU) 2024/1689) Ek III 5(c) bendi açıkça hayat ve sağlık sigortası risk değerlendirmesi ile fiyatlandırmasını yüksek riskli sayar; motorlu araç maddi hasar ön incelemesi doğrudan bu bentte sayılmasa da, sigortalıların tazminat hakkını etkileyen finansal karar destek niteliği nedeniyle **Sınırlı Risk (Madde 50 şeffaflık) ile Yüksek Risk (Ek III) sınırında** değerlendirilmiştir.
  - **Digital Omnibus (Regulation (EU) 2026/1744) sonrası takvim:** Madde 50 şeffaflık yükümlülükleri **2 Ağustos 2026** itibarıyla yürürlüktedir; Ek III kapsamındaki bağımsız yüksek riskli sistemler için uyum tarihi **2 Aralık 2027**'ye (Ek I gömülü sistemler için **2 Ağustos 2028**'e) ertelenmiştir.
  - Bu proje kesin bir hukuki hüküm vermeden, ihtiyatlı mühendislik yaklaşımıyla yüksek risk kontrollerini (zorunlu insan gözetimi — Madde 14, otomatik iz/loglama — Madde 12, doğruluk ve sağlamlık testleri — Madde 15) şimdiden uygulamaktadır.
- **KVKK Uyumu (6698 sayılı Kanun):** Repoda gerçek kişisel veri yoktur. Çalışma anında `analizor.kvkk_maskele` fonksiyonu TCKN, IBAN ve telefon numaralarını dış LLM API'sine göndermeden maskeler. Gerçek üretim ortamında yurt dışına veri aktarımı için KVKK md. 9 (açık rıza / standart sözleşme) veya yerel barındırılan model (Ollama) tercih edilmelidir.

## 7. Bilinen Sınırlar
- Yalnızca düz metin (`.txt` veya yapıştırma) destekler; taranmış PDF/fotoğraf OCR desteği bu sürümde yoktur.
- BM25 getirici küçük derlemde hızlı ve deterministiktir; ancak derlem dışındaki eşanlamlı hukuki terimlerde anlamsal arama kadar esnek değildir.
- LLM kusur oranı önerisi karmaşık çok araçlı (3+ araç) kazaları desteklemez (`taraflar` şeması 2 tarafla sınırlıdır).
- Streamlit Community Cloud ücretsiz katmanında uygulama uzun süre kullanılmazsa uykuya geçer (soğuk başlangıç ~15–30 sn).
