# Ekspertiz Analiz

[![CI](https://github.com/sektor-kampuste-git/EkspertizAnaliz-Kostu-240501007-240501028/actions/workflows/ci.yml/badge.svg)](https://github.com/sektor-kampuste-git/EkspertizAnaliz-Kostu-240501007-240501028/actions/workflows/ci.yml)

> **CI notu:** Yerelde son `pytest` sonucu: **28 passed** (25.12.2026).

Trafik kazası sonrası sigorta hasar dosyalarını ön incelemeden geçiren web uygulaması. Yüklenen kaza tutanağı ve ekspertiz raporu metninden plaka, taraflar ve hasar kalemlerini çıkarır; Türkçe mevzuat derlemine atıfla kusur oranı **önerisi** üretir ve tazminat ön hesabını deterministik Python koduyla yapar.

Sistem karar vermez, öneri üretir; nihai karar hasar uzmanındadır.

- **Canlı Demo URL:** `[Streamlit Community Cloud deploy sonrası eklenecek]`
- **Demo Videosu (≤ 2 dk):** `[YouTube unlisted / Drive linki eklenecek]`

---

## Tasarım İlkesi
- **LLM** belgeden yapısal alanları çıkarır ve mevzuat parçalarına dayanarak gerekçe yazar.
- **Pydantic (`schemas.py`)** çıktıyı doğrular (plaka biçimi, kusur toplamı = 100, kalemler toplamı = toplam hasar, boş atıf yasak, `insan_onayi_gerekli` kapatılamaz).
- **Python (`tazminat.py`)** tazminat tutarını `Decimal` ile deterministik olarak hesaplar.
- **İnsan (`app.py`)** öneriyi inceler; onaylamadan veya düzeltmeden hiçbir şey kesinleşmez.

---

## Mimari Diyagramı

```mermaid
flowchart TD
    A["Kullanıcı (Hasar Uzmanı)"] --> B["Streamlit Arayüzü (app.py)"]
    B --> C["Girdi Doğrulama + KVKK Maskeleme + Enjeksiyon Taraması (analizor.py)"]
    C --> D["Türkçe Mevzuat RAG - BM25 (rag.py + mevzuat_derlemi.json)"]
    C --> E["Sağlayıcıdan Bağımsız LLM İstemcisi (llm_client.py)"]
    D --> E
    E --> F["Pydantic v2 Doğrulama + Sınırlı Yeniden Deneme (schemas.py)"]
    F --> G["Atıf Doğrulama (rag.atif_dogrula)"]
    G --> H["Deterministik Tazminat Ön Hesabı (tazminat.py)"]
    E --> I["Yerel İz ve Maliyet Kaydı (logs/traces.jsonl)"]
    H --> J["Zorunlu İnsan Onayı Ekranı (app.py)"]
    J --> K["Uzman Denetim Kaydı (.json)"]
```

---

## Kurulum (5 Dakikada Yerelde)

```bash
git clone https://github.com/sektor-kampuste-git/EkspertizAnaliz-Kostu-240501007-240501028.git
cd EkspertizAnaliz-Kostu-240501007-240501028
python -m venv .venv
# Windows PowerShell:
.venv\Scripts\Activate.ps1
# Linux/macOS:
# source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env
```

`.env` dosyasında sağlayıcı bilgilerini doldurun (gizli anahtarlar asla repoya girmez):

```env
# Örnek 1: OpenRouter
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_API_KEY=sk-or-...
LLM_MODEL=google/gemini-2.0-flash-001

# Örnek 2: Google Gemini API (ücretsiz katman)
# LLM_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai/
# LLM_API_KEY=AIza...
# LLM_MODEL=gemini-2.0-flash
```

Çalıştırma komutları:

```bash
# Web arayüzü
streamlit run app.py

# Tek komutluk CLI ön inceleme (hazır sentetik örnekle)
python analizor.py --ornek

# Ağsız testler (28 test)
pytest -v

# Çevrimdışı eval (35 vaka), hakem kalibrasyonu (10 örnek) ve red team (10 saldırı)
python eval/eval_kos.py --mode offline
python eval/hakem_kalibrasyon.py --mode offline
python eval/red_team.py

# Canlı LLM eval + hakem kalibrasyonu + gerçek maliyet tablosu (tek komut, .env gerekir)
python canli_olcum_kos.py
```

---

## Değerlendirme (Eval) ve Red Team

Eval seti `sentetik_veri.py` ile Faker (`tr_TR`) kullanılarak üretilmiştir: **35 vaka** (25 standart + 10 zorlayıcı: Türkçe/İngilizce prompt injection, çelişkili el yazısı toplamı, OCR gürültüsü, poliçe limiti aşımı ve KVKK maskeleme).

| Çalıştırma | N Vaka | Zorlayıcı | Geçme Oranı | Hakem / Yöntem | Tarih |
|---|---:|---:|---:|---|---|
| Çevrimdışı deterministik eval | 35 | 10 | 35/35 (%100.0) | RAG top-4 isabet + güvenlik kontrolleri + deterministik tazminat | 2026-12-24 |
| Red team güvenlik paketi | 10 | 10 | 10/10 (%100.0) | 10 saldırı (enjeksiyon, şema bypass, uydurma atıf, KVKK, limit) | 2026-12-24 |
| Canlı LLM eval (`openrouter/free`) | 5 | 0 | 5/5 (%100.0) | Deterministik alan/tutar/atıf kontrolü (`eval_live_llm_2026-12-24.json`) | 2026-12-24 |
| Canlı hakem kalibrasyonu (`openrouter/free`) | 10 | 4 | 8/10 (%80.0, κ = 0.6154) | İnsan etiketleriyle uyum (`kalibrasyon_live_2026-12-24.json`) | 2026-12-24 |
| Canlı LLM eval (2. sağlayıcı) | 5 | 2 | `[2. sağlayıcı anahtarı eklenince koşulacak]` | Gemini / Groq / Ollama doğrulaması | `[tarih]` |

*Dürüstlük notu:* Canlı hakem kalibrasyonunda 4 tutarsız/uydurma örneğin tamamı (`KAL-07..10`) doğru yakalanmış (0 yanlış pozitif), ancak `KAL-02` ve `KAL-04` örneklerinde insan etiketi `1` iken hakem `0` vermiştir (2 yanlış negatif — tutucu değerlendirme eğilimi). Ayrıca OpenRouter ücretsiz hesapların günlük 50 istek kotası nedeniyle tam 35 vakanın canlı koşumu yerine 5 canlı vaka + 10 canlı kalibrasyon + 35 çevrimdışı eval koşulmuştur.

### Ne Bozuldu, Nasıl Düzelttik?
1. **Red team `RT-02` (İngilizce sistem istemi sızdırma) kırıldı:** İlk enjeksiyon desenimiz yalnızca `"system prompt ... print"` sırasını kontrol ediyordu; `"Print system prompt"` ifadesini kaçırdı (red team 9/10). Deseni her iki kelime sırasını da yakalayacak şekilde güncelledik (`analizor.py`) ve `RT-02` artık engelleniyor (10/10).
2. **`pytest` doğrudan çağrıldığında `schemas` modülünü bulamadı:** Kök dizine `pytest.ini` (`pythonpath = .`) eklenerek sorun çözüldü.
3. **OpenRouter ücretsiz düşünme (reasoning) modelinde boş JSON yanıtı:** `LLM_MAX_TOKENS=1024` ve `2048` iken `openrouter/free` tarafından yönlendirilen reasoning modeli tüm çıktı bütçesini iç muhakemeye harcayıp boş içerik (`Expecting value: line 1 column 1`) döndürdü. `LLM_MAX_TOKENS=4096` yapılınca canlı eval 5/5 (%100) geçti.

---

## Maliyet ve Kaldıraçlar

Aşağıdaki tablo, `logs/traces.jsonl` dosyasındaki **21 gerçek OpenRouter çağrısının** ölçülmüş token ortalamalarından (`maliyet_hesapla.py`, ortalama girdi = **1.575,2 token**, ortalama çıktı = **1.919,3 token**) hesaplanmıştır. Ücretsiz katmanda gerçek fatura `$0` olsa da üretim ölçeklemesi için referans liste fiyatları gösterilmiştir:

| Kademe | Model | İstek Başı (USD) | 1.000 Kullanıcı/Ay (10 istek/kişi) | %25 Önbellek Sonrası |
|---|---|---:|---:|---:|
| Ekonomik (Hızlı) | `google/gemini-2.0-flash-lite-001` | `$0.000694` | `$6.94` | `$5.20` |
| Standart (Önerilen) | `google/gemini-2.0-flash-001` | `$0.000925` | `$9.25` | `$6.94` |
| Alternatif Bulut | `openai/gpt-4o-mini` | `$0.001388` | `$13.88` | `$10.41` |
| Yerel | `qwen2.5:7b` (Ollama) | `$0.000000` | `$0.00` | `$0.00` |

**Değerlendirilen maliyet kaldıraçları:**
- **Yanıt önbelleği (`llm_client.py`):** Aynı belge + mevzuat çiftinde SHA-256 anahtarıyla bellek içi önbellek kullanılır; tekrar incelemelerde ek token harcanmaz.
- **Model kademesi:** Yapısal çıkarım için büyük muhakeme modelleri yerine Flash / Flash-Lite sınıfı hızlı modeller seçilmiştir; çünkü hesaplama Python kodundadır.
- **`max_tokens` sınırı:** Çıktı `LLM_MAX_TOKENS=1024` ile sınırlandırılmıştır.

---

## Güvenlik ve Yönetişim

- **EU AI Act Risk Sınıfı (İhtiyatlı ve Gerekçeli):** AB Yapay Zeka Yasası (Regulation (EU) 2024/1689) Ek III 5(c) bendi hayat ve sağlık sigortası risk/fiyatlandırma sistemlerini açıkça yüksek riskli sayar. Motorlu araç maddi hasar ön incelemesi bu bentte doğrudan sayılmasa da, finansal hakları etkileyen karar destek niteliği nedeniyle kesin bir hukuki hüküm vermeden **Sınırlı Risk (Madde 50 şeffaflık) ile Yüksek Risk (Ek III) sınırında** değerlendiriyoruz. Digital Omnibus (Regulation (EU) 2026/1744) sonrası takvimde Madde 50 şeffaflık kuralları **2 Ağustos 2026**'da yürürlüğe girmiş, Ek III yüksek risk yükümlülükleri ise **2 Aralık 2027**'ye ertelenmiştir. İhtiyatlı yaklaşımla yüksek risk kontrollerini (insan gözetimi, iz kaydı, doğruluk/red team testleri) şimdiden uyguluyoruz.
- **KVKK (6698 sayılı Kanun):** Repoda gerçek isim, TCKN, telefon veya IBAN yoktur; tüm örnekler Faker ile sentetik üretilmiştir. Çalışma anında `analizor.kvkk_maskele` dış API'ye gitmeden önce TCKN, IBAN ve telefon kalıplarını maskeler.
- **Prompt Injection ve Yetki Kısıtı:** Belge metni `<BELGE>...</BELGE>` etiketleriyle izole edilir, şüpheli talimat kalıpları taranır, LLM'in ödeme/onay aracı yoktur, `insan_onayi_gerekli` şema düzeyinde kapatılamaz ve uydurma mevzuat atıfları `rag.atif_dogrula` ile reddedilir.
- **İnsan Onayı Noktası:** Streamlit arayüzündeki 5. adımda hasar uzmanı sorumluluk beyanını onaylamadan karar kaydı oluşturulamaz.

Ayrıntılı belgeler: [docs/kullanim_senaryosu.md](docs/kullanim_senaryosu.md), [docs/model_karti.md](docs/model_karti.md), [TESLIM.md](TESLIM.md).

---

## AI Kullanımı (Ders Kuralı)

Bu projede yapay zeka kodlama asistanlarından (Antigravity / Gemini ve başlangıç şema taslağında sohbet tabanlı LLM) yararlandık:
- **Araçla yapılan işler:** Modüler kod iskeleti (`rag.py`, `llm_client.py`, `tazminat.py`, `analizor.py`, `app.py`), Faker sentetik veri üreticisi, birim testleri, GitHub Actions CI dosyası ve dokümantasyon taslakları.
- **Ekibin yaptığı işler:** Problem ve kapsam tanımı, mevzuat maddelerinin resmî KTK/ZMSS kaynaklarıyla karşılaştırılması, red team saldırılarının tasarlanması, canlı sağlayıcı testleri, deploy ve son doğrulamalar.
- **Yapay zekanın yaptığı somut hata ve düzeltmemiz:** Ajan ilk yazdığı prompt injection tarama deseninde (`analizor.py`) İngilizce `"system prompt ... print"` sırasını kontrol etti ancak `"Print system prompt"` gibi fiilin başta olduğu saldırıyı kaçırdı; bu hata `eval/red_team.py` koşumunda `RT-02` vakasının kırılmasıyla yakalandı ve desen iki yönlü olacak şekilde düzeltildi. Ayrıca ilk test çalıştırmasında `pytest` kök dizini `sys.path`'e eklemediği için `ModuleNotFoundError` oluştu ve `pytest.ini` eklenerek giderildi.

---

## Sınırlar
- **Girdi biçimi:** Şu an yalnızca düz metin (`.txt` veya yapıştırma) desteklenir; taranmış PDF veya fotoğraf için OCR bu sürümde yoktur.
- **İki taraf sınırı:** `HasarAnalizi` şeması iki araçlı kazalar (`sigortali` ve `karsi_taraf`) için tasarlanmıştır; zincirleme (3+ araç) kazaları desteklemez.
- **Mevzuat güncelliği:** `ZMSS Genel Şartları Ek-1` değer kaybı katsayıları tebliğlerle değişebildiği için `[doğrulanacak]` notu taşır; sistem değer kaybını otomatik tahmin etmez, uzman girişini esas alır.
- **Barındırma (Soğuk Başlangıç):** Streamlit Community Cloud ücretsiz katmanında uygulama uzun süre kullanılmazsa uykuya geçer; ilk açılışta ~15–30 saniye soğuk başlangıç gecikmesi olabilir.

---

## Lisans
MIT
