"""Hakem kalibrasyonu ve Cohen's kappa birim testleri (ağ erişimsiz)."""
from eval.hakem_kalibrasyon import cohen_kappa, kalibrasyon_kos


def test_cohen_kappa_tam_uyum():
    assert cohen_kappa([1, 1, 0, 0], [1, 1, 0, 0]) == 1.0


def test_cohen_kappa_sifir_uyum():
    assert cohen_kappa([1, 1, 0, 0], [0, 0, 1, 1]) == -1.0


def test_offline_kalibrasyon_calisir():
    rapor = kalibrasyon_kos(mod="offline")
    assert rapor["ornek_sayisi"] == 10
    assert rapor["tam_uyum_orani"] == 1.0
    assert rapor["cohen_kappa"] == 1.0
