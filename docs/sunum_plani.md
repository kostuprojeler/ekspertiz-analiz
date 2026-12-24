# Sunum ve Demo Videosu Planı — Ekspertiz Analiz

## 1. Demo Videosu Akışı (≤ 2 Dakika, Şartname Zamanlaması)

- **00:00 – 00:15 (15 sn) — Problem:**
  Sigorta hasar uzmanları kaza tutanakları ve ekspertiz raporlarındaki plaka, taraf ve hasar kalemlerini elle ayıklayıp KTK maddeleriyle karşılaştırıyor. Bu yavaş ve hataya açık. Yüksek riskli finansal alan olduğu için karar otomasyonu değil, insan onaylı bir ön inceleme asistanı yaptık.
- **00:15 – 01:00 (45 sn) — Canlı Demo:**
  1. Streamlit Cloud URL'sini gizli pencereden aç.
  2. Hazır 5 sentetik vakadan birini seç (`DEMO-001`), "Ön İnceleme Başlat" butonuna tıkla.
  3. Çıkarılan plaka/kusur/kalem tablosunu (Pydantic doğrulamalı), getirilen KTK madde atıflarını (RAG) ve Python koduyla yapılan adım adım tazminat ön hesabını göster.
  4. Alttaki **Zorunlu İnsan Onayı** ekranında onay kutusunu işaretlemeden kaydedilemediğini, onaylayınca JSON denetim kaydı indirildiğini göster.
- **01:00 – 01:20 (20 sn) — Eval + Red Team + Maliyet:**
  35 vakalık Faker sentetik eval setini (10'u zorlayıcı), 10 saldırılık red team paketini (`RT-02` regex hatasını nasıl yakalayıp düzelttiğimizi) ve `maliyet_hesapla.py` ile ölçülen istek başı / 1.000 kullanıcı-ay maliyet tablosunu göster.
- **01:20 – 01:30 (10 sn) — Sınırlar:**
  Şimdilik düz metin destekliyor (PDF/OCR yok), yalnızca 2 taraflı kazaları kapsıyor ve Streamlit ücretsiz katmanda soğuk başlangıç (~15–30 sn) yaşanabiliyor.

---

## 2. 3 Dakikalık Sunum + 2 Dakikalık Soru-Cevap Hazırlığı

### Sık Gelebilecek Soru-Cevap Notları
- **"Neden tazminatı LLM hesaplamıyor?"** → LLM aritmetikte halüsinasyon yapabilir; tutarı `tazminat.py` içinde `Decimal` ile deterministik hesaplıyoruz, LLM yalnızca alan çıkarıp mevzuat gerekçesi yazıyor.
- **"Atıfsız veya uydurma kanun maddesi gelirse ne olur?"** → `rag.atif_dogrula()` derlemde olmayan maddeleri eler; geçerli atıf kalmazsa `AtifDogrulamaHatasi` ile öneri reddedilir.
- **"İnsan onayı nasıl garanti ediliyor?"** → Hem `schemas.py` içinde `insan_onayi_gerekli=False` reddediliyor hem `app.py` içinde `InsanOnayKaydi` sorumluluk beyanı işaretlenmeden karar kaydı oluşturulamıyor.
- **"KVKK ve EU AI Act açısından durum ne?"** → Repoda gerçek kişisel veri yok (Faker sentetik); çalışma anında TCKN/IBAN/telefon maskeleniyor. EU AI Act'te ihtiyatlı yaklaşımla Sınırlı/Yüksek Risk sınırında değerlendirilip Omnibus sonrası tarihler (Madde 50: 2 Ağustos 2026, Ek III: 2 Aralık 2027) gözetilerek yüksek risk kontrolleri uygulanıyor.
- **"Hangi dosyayı kim anlatabilir?"** → Her iki üye de `schemas.py`, `llm_client.py`, `rag.py`, `tazminat.py`, `analizor.py`, `app.py`, `eval/` dosyalarının sorumluluğunu ve akışını anlatabilmelidir.
