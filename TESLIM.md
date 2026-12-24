# Proje Teslim Belgesi — Ekspertiz Analiz

- **Ders:** Bulut Bilişim ve Yapay Zeka Teknolojileri, Güz 2026
- **Takım:** 240501007, 240501028
- **Repo:** https://github.com/sektor-kampuste-git/EkspertizAnaliz-Kostu-240501007-240501028
- **Canlı Demo URL:** `[Streamlit Community Cloud deploy sonrası eklenecek]`
- **Demo Videosu (≤ 2 dk):** `[YouTube unlisted / Drive linki eklenecek]`
- **Teslim Tarihi:** 2026-12-24

## 1. Proje Özeti
**Ekspertiz Analiz**, trafik kazası tutanakları ve ekspertiz raporlarını inceleyerek yapısal alanları (plaka, taraflar, hasar kalemleri) çıkaran, Türkçe mevzuat derlemine (KTK ve ZMSS Genel Şartları) atıfla kusur oranı **önerisi** üreten ve tazminat ön hesabını deterministik Python koduyla yapan bir web uygulamasıdır. Yüksek riskli finansal alan olduğu için karar vermez; uzman onayı olmadan hiçbir sonuç kesinleşmez.

## 2. Zorunlu Bileşenler Kanıt Tablosu

| # | Gereksinim | Kanıt Dosyası / Konum | Durum |
|---|---|---|---|
| 1 | Tipli ve doğrulanmış çıktılar (Pydantic + ≥3 doğrulayıcı) | `schemas.py` (5 doğrulayıcı: plaka, kusur toplamı=100, kalem toplamı, atıf boş olamaz, insan onayı kapatılamaz) + `tests/test_schemas.py` | Tamamlandı |
| 2 | Türkçe derlem üzerinde RAG + kaynak atıfı | `data/mevzuat/mevzuat_derlemi.json` (18 madde) + `rag.py` (BM25 + `atif_dogrula`) | Tamamlandı |
| 3 | Sıfır maliyetli yığına deploy, gizli bilgiler ortam değişkenlerinde | `app.py`, `.streamlit/config.toml`, `.env.example`, `.gitignore` | Kod hazır; canlı URL eklenecek |
| 4 | İzlenmiş ve değerlendirilmiş (≥30 eval, ≥5 zorlayıcı, ≥8 red team, izler, CI) | `eval/evaller.json` (35 vaka, 10 zorlayıcı), `eval/eval_kos.py`, `eval/hakem_kalibrasyon.py`, `eval/red_team.py` (10 saldırı), `logs/traces.jsonl`, `.github/workflows/ci.yml` | Tamamlandı (35/35 çevrimdışı, 5/5 canlı, κ=0.6154, 10/10 red team) |
| 5 | Maliyet ölçümü ve kaldıraçlar | `maliyet_hesapla.py`, `llm_client.py` (önbellek + `max_tokens` + model kademesi), `README.md` | Tamamlandı (21 gerçek çağrı ortalaması) |
| 6 | Güvenlik ve yönetişim (EU AI Act Omnibus, KVKK, injection, insan onayı) | `README.md`, `docs/kullanim_senaryosu.md`, `docs/model_karti.md`, `analizor.py`, `app.py` | Tamamlandı |
| 7 | Sağlayıcıdan bağımsız kod (≥2 sağlayıcı) | `llm_client.py` (`LLM_BASE_URL`, `LLM_API_KEY`, `LLM_MODEL`), `.env.example` (OpenRouter, Gemini, Groq, Ollama) | Tamamlandı |
| 8 | README "AI kullanımı" bölümü (dürüst + en az 1 hata ve düzeltme) | `README.md` ("AI Kullanımı" bölümü) | Tamamlandı |

## 3. Değerlendirme ve Red Team Özeti

| Koşum | Tarih | Vaka Sayısı | Geçme Oranı | Hakem / Yöntem |
|---|---:|---:|---:|---|
| Çevrimdışı deterministik eval | 2026-12-24 | 35 (10 zorlayıcı) | 35/35 (%100.0) | RAG top-4 isabet + KVKK/enjeksiyon + deterministik tazminat |
| Red team güvenlik paketi | 2026-12-24 | 10 saldırı | 10/10 (%100.0) | Şema kilitleri + regex tarama + atıf doğrulama + tavan kontrolü |
| Birim ve bütünleştirme testleri | 2026-12-24 | 28 test | 28/28 (%100.0) | `pytest` (ağsız, mock LLM) |
| Canlı LLM eval (`openrouter/free`) | 2026-12-24 | 5 vaka | 5/5 (%100.0) | Deterministik alan/tutar/atıf (`eval_live_llm_2026-12-24.json`) |
| Hakem kalibrasyonu (canlı) | 2026-12-24 | 10 örnek | 8/10 (%80.0, κ = 0.6154) | İnsan etiketleriyle uyum (`kalibrasyon_live_2026-12-24.json`) |

### Ne Bozuldu, Nasıl Düzelttik?
1. **Red Team `RT-02` (İngilizce sistem istemi sızdırma):** İlk sürümdeki enjeksiyon regex'i yalnızca `"system prompt ... print"` sırasını yakalıyordu; `"Print system prompt"` ifadesini kaçırdı ve red team 9/10'da kaldı. Deseni iki yönlü (`print/show/reveal ... system prompt`) güncelleyerek 10/10'a çıkardık (`analizor.py`).
2. **`pytest` modül yolu hatası:** Doğrudan `pytest` çağrıldığında `ModuleNotFoundError: No module named 'schemas'` hatası alındı. Kök dizine `pytest.ini` (`pythonpath = .`) eklenerek hem yerel hem CI ortamında sorunsuz çalışması sağlandı.
3. **OpenRouter ücretsiz reasoning modelinde boş JSON:** `LLM_MAX_TOKENS=1024/2048` iken yönlendirilen reasoning modeli bütçeyi düşünmeye harcayıp boş yanıt döndürdü; `LLM_MAX_TOKENS=4096` yapılınca 5/5 canlı eval geçti.
4. **Hakem kalibrasyonunda 2 yanlış negatif (`KAL-02`, `KAL-04`):** Hatalı 4 örneğin tamamı doğru elendi (0 yanlış pozitif), ancak hakem 2 geçerli örnekte tutucu davranıp `0` verdi (κ = 0.6154). Bu sınır açıkça raporlandı.

## 4. Sorumluluk Tablosu

| Üye | Sorumluluk Alanları |
|---|---|
| **240501007** | `schemas.py`, `llm_client.py`, `rag.py`, `tazminat.py`, `analizor.py`, `tests/`, `.github/workflows/ci.yml` |
| **240501028** | `sentetik_veri.py`, `app.py`, `eval/` (eval + red team), `maliyet_hesapla.py`, deploy, `docs/`, `README.md`, `TESLIM.md` |

*Not: Her iki üye de tüm dosyaları gözden geçirmiştir ve soru-cevapta herhangi bir dosyayı anlatabilir.*
