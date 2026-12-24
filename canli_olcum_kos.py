"""Tek komutla canlı eval + hakem kalibrasyonu + gerçek token maliyet raporu çalıştırıcı.

Kullanım (.env doldurulduktan sonra):
  python canli_olcum_kos.py
"""
from __future__ import annotations

import subprocess
import sys


def _kos(komut: list[str]) -> None:
    print(f"\n>>> Çalıştırılıyor: {' '.join(komut)}")
    sonuc = subprocess.run(komut, check=False)
    if sonuc.returncode != 0:
        raise SystemExit(sonuc.returncode)


def main() -> None:
    py = sys.executable
    # OpenRouter ücretsiz 50 istek/gün sınırına sığması için:
    # 35 eval vakası + 10 hakem kalibrasyonu = 45 istek (20/dk sınırı için 3.2 sn bekleme)
    _kos([py, "eval/eval_kos.py", "--mode", "live", "--bekle", "3.2", "--kaydet"])
    _kos([py, "eval/hakem_kalibrasyon.py", "--mode", "live", "--kaydet"])
    _kos([py, "maliyet_hesapla.py"])
    print("\nTamamlandı. Çıkan gerçek sayıları README.md ve TESLIM.md tablolarına işleyebilirsiniz.")


if __name__ == "__main__":
    main()
