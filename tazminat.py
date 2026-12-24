"""Deterministik tazminat ön hesaplama modülü.

Tasarım ilkesi:
- LLM belgeden alanları çıkarır ve mevzuat gerekçesini yazar.
- Tazminat tutarını YALNIZCA bu modüldeki deterministik Python kodu hesaplar.
- Finansal hassasiyet için `float` yerine `Decimal` (ROUND_HALF_UP, 2 ondalık) kullanılır.
- Çıktı bir ÖN HESAP/ÖNERİDİR; nihai ödeme kararı hasar uzmanındadır.
"""
from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP

from schemas import HasarAnalizi, TazminatHesabi

IKI_ONDALIK = Decimal("0.01")
VARSAYILAN_ZMSS_LIMITI_TRY = Decimal("200000.00")


def _yuvarla(deger: Decimal) -> Decimal:
    return deger.quantize(IKI_ONDALIK, rounding=ROUND_HALF_UP)


def tazminat_hesapla(
    analiz: HasarAnalizi,
    *,
    police_limiti_try: Decimal = VARSAYILAN_ZMSS_LIMITI_TRY,
    muafiyet_try: Decimal = Decimal("0.00"),
    deger_kaybi_try: Decimal = Decimal("0.00"),
    sovtaj_try: Decimal = Decimal("0.00"),
) -> TazminatHesabi:
    """HasarAnalizi üzerinden sigortalı lehine karşı taraf kusuru oranında ZMSS ön hesabı yapar.

    Formül:
    1. Toplam esas zarar = toplam_hasar_try + deger_kaybi_try
    2. Kusur payına düşen tutar = toplam_esas_zarar * (karsi_taraf_kusur_orani / 100)
    3. Kesintiler sonrası tutar = max(0, kusur_payina_dusen - muafiyet_try - sovtaj_try)
    4. Poliçe tavan kontrolü = min(kesintiler_sonrasi, police_limiti_try)
    """
    if police_limiti_try < 0:
        raise ValueError("Poliçe limiti negatif olamaz")
    if muafiyet_try < 0:
        raise ValueError("Muafiyet tutarı negatif olamaz")
    if deger_kaybi_try < 0:
        raise ValueError("Değer kaybı tutarı negatif olamaz")
    if sovtaj_try < 0:
        raise ValueError("Sovtaj tutarı negatif olamaz")

    sigortali = next((t for t in analiz.taraflar if t.rol == "sigortali"), None)
    karsi_taraf = next((t for t in analiz.taraflar if t.rol == "karsi_taraf"), None)
    if sigortali is None or karsi_taraf is None:
        raise ValueError("Taraflarda hem 'sigortali' hem 'karsi_taraf' bulunmalıdır")

    # Kalem toplamını bağımsız olarak tekrar topla
    toplam_hasar = _yuvarla(sum((k.tutar_try for k in analiz.kalemler), Decimal("0.00")))
    deger_kaybi = _yuvarla(Decimal(deger_kaybi_try))
    muafiyet = _yuvarla(Decimal(muafiyet_try))
    sovtaj = _yuvarla(Decimal(sovtaj_try))
    limit = _yuvarla(Decimal(police_limiti_try))

    esas_zarar = _yuvarla(toplam_hasar + deger_kaybi)
    oran = Decimal(karsi_taraf.kusur_orani) / Decimal("100")
    kusur_payi = _yuvarla(esas_zarar * oran)

    kesinti_sonrasi = _yuvarla(kusur_payi - muafiyet - sovtaj)
    if kesinti_sonrasi < Decimal("0.00"):
        kesinti_sonrasi = Decimal("0.00")

    limit_asildi = kesinti_sonrasi > limit
    onerilen = limit if limit_asildi else kesinti_sonrasi

    adimlar = [
        f"1. Kalemler toplamı (onarım hasarı): {toplam_hasar:,.2f} TL",
        f"2. Eklenen değer kaybı: {deger_kaybi:,.2f} TL → Esas zarar: {esas_zarar:,.2f} TL",
        (
            f"3. Kusur oranı uygulaması (Karşı taraf %{karsi_taraf.kusur_orani}, "
            f"Sigortalı %{sigortali.kusur_orani}): {esas_zarar:,.2f} × %{karsi_taraf.kusur_orani} = {kusur_payi:,.2f} TL"
        ),
        f"4. Kesintiler (Muafiyet: {muafiyet:,.2f} TL, Sovtaj: {sovtaj:,.2f} TL) sonrası: {kesinti_sonrasi:,.2f} TL",
        (
            f"5. Poliçe limiti ({limit:,.2f} TL) kontrolü: "
            + (f"Limit aşıldı, tavan uygulandı → {onerilen:,.2f} TL" if limit_asildi else f"Limit dahilinde → {onerilen:,.2f} TL")
        ),
    ]

    return TazminatHesabi(
        dosya_no=analiz.dosya_no,
        toplam_hasar_try=toplam_hasar,
        deger_kaybi_try=deger_kaybi,
        sigortali_kusur_orani=sigortali.kusur_orani,
        karsi_taraf_kusur_orani=karsi_taraf.kusur_orani,
        kusur_payina_dusen_try=kusur_payi,
        muafiyet_try=muafiyet,
        sovtaj_try=sovtaj,
        police_limiti_try=limit,
        limit_asildi=limit_asildi,
        onerilen_tazminat_try=onerilen,
        hesaplama_adimlari=adimlar,
        insan_onayi_gerekli=True,
    )
