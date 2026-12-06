# Kullanım Senaryosu (ilk sürüm)

**Problem:** Hasar eksperleri ve dosya inceleyenler, kaza tutanağı ve ekspertiz raporlarındaki bilgileri elle ayıklayıp mevzuatla karşılaştırıyor; bu yavaş ve hataya açık.

**Kullanıcı:** Sigorta şirketi hasar departmanı çalışanı (karar verici insan).

**Sistem ne yapar:** Belgeden plaka, taraflar, hasar kalemleri ve tutarları çıkarır; ilgili mevzuat maddelerini kaynak göstererek bulur; kusur oranı **önerisi** ve tazminat **ön hesabı** üretir.

**Sistem ne yapmaz:** Ödeme kararı vermez, kusuru kesinleştirmez. Nihai karar insandadır.

**Veri:** Yalnızca Faker ile üretilmiş sentetik tutanak ve raporlar. Gerçek isim, TCKN, telefon, IBAN yok.

**Risk:** Yüksek riskli finansal alan → insan onayı zorunlu, atıfsız öneri reddedilir, tutar kodla hesaplanır.

**Başarı ölçütü:** Alan çıkarımı doğruluğu, kusur önerisinin referans tabloyla uyumu, atıf doğruluğu, istek başı maliyet.

_TODO: ilk 5 eval vakası, derlem listesi, görev dağılımı._
