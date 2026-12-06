# Sigorta Hasar Dosyası Analizörü

Yüklenen kaza tutanağı ve ekspertiz raporlarından yapılandırılmış veri çıkaran, kusur oranı ve tazminat için **öneri** üreten, kararı **insana bırakan** ön analiz aracı.

> Durum: iskelet (Aralık 2026). Bu README, `week10/proje_readme_sablonu.md` yapısına göre doldurulacak.

## Demo
- URL: _yakında_
- Video (≤ 2 dk): _yakında_

## Kurulum (hedef: 5 dakika)
```bash
git clone <repo>
cd <repo>
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # anahtarları doldur
pytest
```

## Mimari
_Diyagram eklenecek._ Akış: belge yükleme → metin çıkarma → LLM ile alan çıkarımı (Pydantic doğrulama) → mevzuat RAG (kaynak atıflı) → deterministik tazminat hesabı → insan onayı ekranı.

Tasarım ilkesi: LLM **çıkarır ve açıklar**, tutarı **kod hesaplar**, kararı **insan verir**.

## Eval
| Tarih | N vaka | Zorlayıcı | Geçme oranı | Hakem |
|---|---|---|---|---|
| _henüz yok_ | | | | |

## Maliyet
| Kalem | İstek başı | 1.000 kullanıcı/ay |
|---|---|---|
| _maliyet_hesapla.py ile doldurulacak_ | | |

## Güvenlik ve yönetişim
- EU AI Act sınıfı: _gerekçeyle yazılacak_
- KVKK: gerçek veri yok, tüm belgeler Faker ile sentetik
- İnsan onayı: sistem karar vermez, öneri üretir
- Prompt injection: belge içeriği talimat değil veri olarak işlenir

## AI kullanımı
_Hangi araçlar, hangi işler; ajanın en az bir hatası ve düzeltmemiz._

## Sınırlar
_Soğuk başlangıç süresi, desteklenen belge türleri, bilinen hatalar._

## Lisans
MIT
