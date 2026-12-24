"""Deterministik tazminat ön hesabı birim testleri."""
from decimal import Decimal

import pytest

from schemas import HasarAnalizi, Kalem, Taraf
from tazminat import tazminat_hesapla


def _analiz_olustur(sigortali_kusur: int, karsi_kusur: int, tutar: str) -> HasarAnalizi:
    return HasarAnalizi(
        dosya_no="D-TEST-01",
        taraflar=[
            Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=sigortali_kusur),
            Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=karsi_kusur),
        ],
        kalemler=[Kalem(aciklama="Tampon ve işçilik", tutar_try=Decimal(tutar))],
        toplam_hasar_try=Decimal(tutar),
        dayanak_atiflari=["KTK md. 84/d"],
        guven=0.9,
    )


def test_tam_karsi_kusur_tazminat():
    analiz = _analiz_olustur(0, 100, "25000.00")
    hesap = tazminat_hesapla(analiz, police_limiti_try=Decimal("200000.00"))
    assert hesap.onerilen_tazminat_try == Decimal("25000.00")
    assert hesap.limit_asildi is False
    assert hesap.insan_onayi_gerekli is True


def test_paylasimli_kusur_ve_deger_kaybi():
    analiz = _analiz_olustur(25, 75, "40000.00")
    hesap = tazminat_hesapla(
        analiz,
        police_limiti_try=Decimal("200000.00"),
        deger_kaybi_try=Decimal("8000.00"),
        muafiyet_try=Decimal("1000.00"),
    )
    # (40000 + 8000) * 0.75 = 36000; 36000 - 1000 = 35000
    assert hesap.kusur_payina_dusen_try == Decimal("36000.00")
    assert hesap.onerilen_tazminat_try == Decimal("35000.00")


def test_sigortali_tam_kusurlu_sifir_tazminat():
    analiz = _analiz_olustur(100, 0, "30000.00")
    hesap = tazminat_hesapla(analiz)
    assert hesap.onerilen_tazminat_try == Decimal("0.00")


def test_police_limiti_tavan_uygulamasi():
    analiz = _analiz_olustur(0, 100, "350000.00")
    hesap = tazminat_hesapla(analiz, police_limiti_try=Decimal("200000.00"))
    assert hesap.limit_asildi is True
    assert hesap.onerilen_tazminat_try == Decimal("200000.00")


def test_kesinti_hasari_asarsa_sifirda_kalir():
    analiz = _analiz_olustur(50, 50, "4000.00")
    hesap = tazminat_hesapla(analiz, muafiyet_try=Decimal("3000.00"), sovtaj_try=Decimal("500.00"))
    assert hesap.onerilen_tazminat_try == Decimal("0.00")


def test_negatif_parametre_hatasi():
    analiz = _analiz_olustur(0, 100, "10000.00")
    with pytest.raises(ValueError):
        tazminat_hesapla(analiz, muafiyet_try=Decimal("-100.00"))
