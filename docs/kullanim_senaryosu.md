# Kullanım Senaryosu — Ekspertiz Analiz

**Problem:** Sigorta şirketlerindeki hasar eksperleri ve dosya inceleme uzmanları, kaza tespit tutanakları ile ekspertiz raporlarındaki plaka, taraf, olay özeti ve hasar kalemlerini elle ayıklayıp Karayolları Trafik Kanunu (KTK) ve ZMSS Genel Şartları ile karşılaştırmaktadır. Bu süreç hem zaman almakta hem de tekrarlı veri girişi nedeniyle hataya açık olmaktadır.

**Hedef Kullanıcı:** Sigorta şirketi hasar departmanı çalışanı / hasar uzmanı (nihai karar verici insan).

**Sistem Ne Yapar?**
1. Yüklenen veya yapıştırılan kaza tutanağı / ekspertiz raporu metnindeki TCKN, IBAN ve telefon kalıplarını dış API'ye gitmeden önce maskeler (KVKK).
2. Belge içindeki olası prompt injection girişimlerini tarar ve uyarı üretir.
3. Türkçe mevzuat derleminden (`data/mevzuat/mevzuat_derlemi.json`) BM25 tabanlı RAG ile ilgili KTK ve ZMSS Genel Şartları maddelerini getirir.
4. LLM aracılığıyla plaka, taraflar, hasar kalemleri, önerilen kusur oranı ve mevzuata dayalı gerekçeyi çıkarır; çıktıyı `schemas.py` içindeki Pydantic v2 doğrulayıcılarından geçirir.
5. Derlemde bulunmayan veya boş mevzuat atıfı içeren önerileri reddeder.
6. Tazminat ön hesabını LLM'e değil, deterministik Python koduna (`tazminat.py`) yaptırır.
7. Tüm öneriyi zorunlu insan onayı ekranında uzmana sunar.

**Sistem Ne Yapmaz?**
- Ödeme kararı vermez, kusur oranını kesinleştirmez.
- Otomatik onay veya banka/ödeme sistemi tetiklemesi yapmaz.
- Gerçek müşteri verisi (gerçek ad, TCKN, telefon, IBAN) saklamaz veya eğitimde kullanmaz.

**Veri ve Derlem:**
- **Sentetik Vaka Verisi:** `sentetik_veri.py` ile Faker (`tr_TR`) kullanılarak üretilen 5 hazır demo vakası (`data/sentetik/ornek_vakalar.json`) ve 35 etiketli eval vakası (`eval/evaller.json`, 25 standart + 10 zorlayıcı).
- **Mevzuat Derlemi:** 2918 sayılı Karayolları Trafik Kanunu (md. 47, 52, 56, 57, 67, 84/a–l) ve Karayolları Motorlu Araçlar ZMSS Genel Şartları (md. A.5, Ek-1) — toplam 18 doğrulanmış parça (`data/mevzuat/mevzuat_derlemi.json`).

**Risk ve Güvenlik Tasarımı:**
- Yüksek riskli finansal karar destek alanı → **"Öneri üretir, insan karar verir"** ilkesi zorunludur.
- `insan_onayi_gerekli` alanı Pydantic şemasında kilitlidir; `False` yapılamaz.
- Atıfsız öneri reddedilir; tutar yalnızca `Decimal` kullanan deterministik Python koduyla hesaplanır.

**Başarı Ölçütleri:**
- Yapısal alan çıkarımı (plaka, dosya no, hasar kalemleri) doğruluğu
- Kusur önerisinin referans etiketlerle uyumu
- RAG mevzuat getirme ve atıf doğruluğu
- Red team saldırılarına (≥10 vaka) karşı dayanıklılık
- İstek başı token/maliyet ve yanıt süresi

**Takım ve Görev Dağılımı (2 Kişi):**
- **240501007:** Şema tasarımı, LLM istemcisi, RAG derlemi, deterministik tazminat hesabı, birim testleri ve CI.
- **240501028:** Sentetik veri üretimi, Streamlit arayüzü ve insan onayı ekranı, eval/red team koşumu, deploy, maliyet analizi ve dokümantasyon.
- *(Her iki üye de tüm dosyaları inceleyip anlatabilecek düzeyde ortak sorumluluk taşır.)*
