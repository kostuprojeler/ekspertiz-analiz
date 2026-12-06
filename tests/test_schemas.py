from decimal import Decimal

import pytest
from pydantic import ValidationError

from schemas import HasarAnalizi, Kalem, Taraf


def _ok(**kw):
    base = dict(
        dosya_no="D-001",
        taraflar=[
            Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=25),
            Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=75),
        ],
        kalemler=[Kalem(aciklama="Ön tampon", tutar_try=Decimal("1000"))],
        toplam_hasar_try=Decimal("1000"),
        dayanak_atiflari=["KTK md. 56"],
        guven=0.8,
    )
    base.update(kw)
    return HasarAnalizi(**base)


def test_gecerli_dosya():
    assert _ok().insan_onayi_gerekli is True


def test_kusur_toplami_100_degilse_hata():
    with pytest.raises(ValidationError):
        _ok(taraflar=[
            Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=50),
            Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=60),
        ])


def test_gecersiz_plaka():
    with pytest.raises(ValidationError):
        Taraf(rol="sigortali", plaka="99 ZZZ 1", kusur_orani=10)


def test_kalem_toplami_uyusmuyor():
    with pytest.raises(ValidationError):
        _ok(toplam_hasar_try=Decimal("999"))


def test_insan_onayi_kapatilamaz():
    with pytest.raises(ValidationError):
        _ok(insan_onayi_gerekli=False)


def test_atifsiz_oneri_reddedilir():
    with pytest.raises(ValidationError):
        _ok(dayanak_atiflari=[])
