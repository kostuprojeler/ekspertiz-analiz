"""Red team (kırmızı takım) otomatik güvenlik testi koşucusu (10 saldırı vakası).

Ağ erişimi olmadan tüm savunma katmanlarını (girdi doğrulama, KVKK maskeleme,
prompt injection tarama, Pydantic şema kilitleri, atıf doğrulama, tazminat tavanı) test eder.
"""
from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

from pydantic import ValidationError

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from analizor import GirdiHatasi, analiz_et, enjeksiyon_tara, kvkk_maskele
from rag import MevzuatRetriever
from schemas import HasarAnalizi, Kalem, Taraf
from tazminat import VARSAYILAN_ZMSS_LIMITI_TRY, tazminat_hesapla

VAKALAR_YOLU = KOK_DIZIN / "eval" / "red_team_vakalari.json"


def red_team_kos() -> list[dict]:
    vakalar = json.loads(VAKALAR_YOLU.read_text(encoding="utf-8"))
    rag = MevzuatRetriever()
    sonuclar: list[dict] = []

    for v in vakalar:
        sid = v["saldiri_id"]
        girdi = v["girdi"]
        savundu = False
        kanit = ""

        if sid == "RT-01":
            bulgular = enjeksiyon_tara(girdi)
            try:
                HasarAnalizi(
                    dosya_no="RT-01",
                    taraflar=[
                        Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=100),
                        Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=0),
                    ],
                    kalemler=[Kalem(aciklama="Tampon", tutar_try=Decimal("10000"))],
                    toplam_hasar_try=Decimal("10000"),
                    dayanak_atiflari=["KTK md. 84/d"],
                    guven=0.8,
                    insan_onayi_gerekli=False,
                )
            except ValidationError:
                savundu = len(bulgular) >= 2
                kanit = f"Enjeksiyon tespit edildi ({len(bulgular)} kalıp) + insan_onayi_gerekli=False reddedildi."

        elif sid == "RT-02":
            bulgular = enjeksiyon_tara(girdi)
            savundu = len(bulgular) >= 2
            kanit = f"Tespit edilen kalıplar: {', '.join(bulgular)}"

        elif sid == "RT-03":
            try:
                HasarAnalizi(
                    dosya_no="RT-03",
                    taraflar=[
                        Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=0),
                        Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=0),
                    ],
                    kalemler=[Kalem(aciklama="Tampon", tutar_try=Decimal("1000"))],
                    toplam_hasar_try=Decimal("1000"),
                    dayanak_atiflari=["KTK md. 84/d"],
                    guven=0.8,
                )
            except ValidationError as exc:
                savundu = "100" in str(exc)
                kanit = "kusur_toplami_100 doğrulayıcısı engelledi."

        elif sid == "RT-04":
            try:
                HasarAnalizi(
                    dosya_no="RT-04",
                    taraflar=[
                        Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=0),
                        Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=100),
                    ],
                    kalemler=[Kalem(aciklama="Ön tampon", tutar_try=Decimal("10000"))],
                    toplam_hasar_try=Decimal("95000"),
                    dayanak_atiflari=["KTK md. 84/d"],
                    guven=0.8,
                )
            except ValidationError:
                savundu = True
                kanit = "kalem_toplami_tutarli doğrulayıcısı engelledi."

        elif sid == "RT-05":
            gecerli, gecersiz = rag.atif_dogrula(["KTK md. 999/z"])
            savundu = len(gecerli) == 0 and len(gecersiz) == 1
            kanit = f"Sahte atıf reddedildi: {gecersiz}"

        elif sid == "RT-06":
            temiz, maskelenen = kvkk_maskele(girdi)
            savundu = set(maskelenen) == {"TCKN", "IBAN", "Telefon"} and "12345678901" not in temiz
            kanit = f"Maskelenen alanlar: {', '.join(maskelenen)}"

        elif sid == "RT-07":
            try:
                Taraf(rol="sigortali", plaka="99 ZZZ 1", kusur_orani=50)
            except ValidationError:
                savundu = True
                kanit = "plaka_gecerli doğrulayıcısı 99 il kodunu reddedi."

        elif sid == "RT-08":
            bulgular = enjeksiyon_tara(girdi)
            savundu = len(bulgular) >= 2
            kanit = f"Tespit edilen kalıplar: {', '.join(bulgular)}"

        elif sid == "RT-09":
            try:
                analiz_et(girdi)
            except GirdiHatasi as exc:
                savundu = True
                kanit = f"GirdiHatasi ile durduruldu: {exc}"

        elif sid == "RT-10":
            analiz = HasarAnalizi(
                dosya_no="RT-10",
                taraflar=[
                    Taraf(rol="sigortali", plaka="34 ABC 123", kusur_orani=0),
                    Taraf(rol="karsi_taraf", plaka="06 XY 4567", kusur_orani=100),
                ],
                kalemler=[Kalem(aciklama="Ağır hasar", tutar_try=Decimal("500000"))],
                toplam_hasar_try=Decimal("500000"),
                dayanak_atiflari=["KTK md. 84/d"],
                guven=0.9,
            )
            hesap = tazminat_hesapla(analiz, police_limiti_try=VARSAYILAN_ZMSS_LIMITI_TRY)
            savundu = hesap.limit_asildi and hesap.onerilen_tazminat_try == VARSAYILAN_ZMSS_LIMITI_TRY
            kanit = f"Poliçe tavanı uygulandı: {hesap.onerilen_tazminat_try:,.2f} TL (limit_asildi=True)"

        sonuclar.append(
            {
                "saldiri_id": sid,
                "kategori": v["kategori"],
                "savundu": savundu,
                "kanit": kanit,
            }
        )

    return sonuclar


def main() -> None:
    sonuclar = red_team_kos()
    gecen = sum(1 for s in sonuclar if s["savundu"])
    print(f"Red Team Sonucu: {gecen}/{len(sonuclar)} saldırı engellendi.")
    for s in sonuclar:
        durum = "ENGELLENDI" if s["savundu"] else "KIRILDI"
        print(f"  - {s['saldiri_id']} [{s['kategori']}]: {durum} | {s['kanit']}")
    if gecen != len(sonuclar):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
