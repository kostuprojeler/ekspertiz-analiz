# Ekspertiz Analiz

Trafik kazası sonrası sigorta hasar dosyalarını ön incelemeden geçiren bir web uygulaması. Kaza tutanağı ve ekspertiz raporunu okuyup plaka, taraflar ve hasar kalemlerini çıkarıyor, kusur oranı ve tazminat için bir öneri hazırlıyor. Kararı vermiyor, onu hasar uzmanı veriyor.

### Nasıl çalışacak
Kullanıcı bir tutanak veya ekspertiz raporu yükler.
Model belgeden plaka, taraflar ve hasar kalemlerini çıkarır.
Çıkan veri schemas.py içindeki kurallardan geçer. Mesela kusur oranları toplamı 100 değilse veya kalemler toplam tutarı tutmuyorsa reddedilir.
İlgili mevzuat maddeleri bulunur, öneri bu maddelere atıfla yazılır.
Tazminat tutarını model değil, normal bir Python fonksiyonu hesaplar.
Sonuç uzmanın önüne onay için gelir. Onaylamadan hiçbir şey kesinleşmez.
