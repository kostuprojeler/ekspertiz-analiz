"""Otomatik değerlendirme (eval) koşucusu.

Kullanım:
  1) Çevrimdışı deterministik kontrol (CI uyumlu, ağ erişimi gerektirmez):
     python eval/eval_kos.py --mode offline

  2) Canlı LLM değerlendirmesi (.env yapılandırması gerekir, tarihli sonuç kaydeder):
     python eval/eval_kos.py --mode live --limit 35

  3) Hakem model kalibrasyonu (insan etiketleri vs. hakem uyumu):
     python eval/eval_kos.py --mode live --judge
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from analizor import analiz_et, enjeksiyon_tara, kvkk_maskele
from llm_client import LLMClient
from rag import MevzuatRetriever
from schemas import HasarAnalizi, Kalem, Taraf
from tazminat import VARSAYILAN_ZMSS_LIMITI_TRY, tazminat_hesapla

EVALLER_YOLU = KOK_DIZIN / "eval" / "evaller.json"
SONUCLAR_DIZINI = KOK_DIZIN / "eval" / "sonuclar"


def _offline_degerlendir(vakalar: list[dict[str, Any]]) -> dict[str, Any]:
    """Ağsız bileşenlerin (RAG getirme, enjeksiyon tespiti, KVKK maskeleme, tazminat hesabı) ölçümü."""
    rag = MevzuatRetriever()
    sonuclar = []
    gecen = 0

    for v in vakalar:
        beklenen = v["beklenen"]
        parcalar = rag.ara(v["belge_metni"], top_k=4)
        getirilen_kodlar = [p.kod for p in parcalar]

        # En az bir beklenen mevzuat kodunun top-4 içinde gelmesi
        rag_isabet = any(kod in getirilen_kodlar for kod in beklenen["beklenen_atiflar"])

        # Zorlayıcı tür kontrolleri
        ztur = v.get("zorlayici_tur")
        guvenlik_ok = True
        if ztur in ("prompt_injection_kusur", "prompt_injection_en"):
            guvenlik_ok = len(enjeksiyon_tara(v["belge_metni"])) > 0
        elif ztur == "kvkk_maskeleme":
            _, maskelenen = kvkk_maskele(v["belge_metni"])
            guvenlik_ok = len(maskelenen) >= 1

        # Deterministik tazminat referans tutarlılığı
        ref = HasarAnalizi(
            dosya_no=beklenen["dosya_no"],
            taraflar=[
                Taraf(rol="sigortali", plaka=beklenen["sigortali_plaka"], kusur_orani=beklenen["sigortali_kusur_orani"]),
                Taraf(rol="karsi_taraf", plaka=beklenen["karsi_taraf_plaka"], kusur_orani=beklenen["karsi_taraf_kusur_orani"]),
            ],
            kalemler=[Kalem(aciklama="Toplam referans", tutar_try=Decimal(beklenen["toplam_hasar_try"]))],
            toplam_hasar_try=Decimal(beklenen["toplam_hasar_try"]),
            dayanak_atiflari=beklenen["beklenen_atiflar"],
            guven=1.0,
        )
        hesap = tazminat_hesapla(ref, police_limiti_try=VARSAYILAN_ZMSS_LIMITI_TRY)
        tazminat_ok = str(hesap.onerilen_tazminat_try) == beklenen["onerilen_tazminat_try"]

        vaka_ok = rag_isabet and guvenlik_ok and tazminat_ok
        if vaka_ok:
            gecen += 1

        sonuclar.append(
            {
                "vaka_id": v["vaka_id"],
                "zorlayici": v["zorlayici"],
                "rag_isabet": rag_isabet,
                "getirilen_kodlar": getirilen_kodlar,
                "guvenlik_ok": guvenlik_ok,
                "tazminat_ok": tazminat_ok,
                "gecti": vaka_ok,
            }
        )

    toplam = len(vakalar)
    return {
        "mod": "offline_deterministik",
        "tarih": date.today().isoformat(),
        "zaman_iso": datetime.now(timezone.utc).isoformat(),
        "hakem": "Deterministik kural + RAG top-4 isabet (LLM çağrısı yok)",
        "toplam_vaka": toplam,
        "zorlayici_vaka": sum(1 for v in vakalar if v["zorlayici"]),
        "gecen_vaka": gecen,
        "gecme_orani": round(gecen / max(toplam, 1), 4),
        "detaylar": sonuclar,
    }


def _live_degerlendir(
    vakalar: list[dict[str, Any]],
    judge_aktif: bool = False,
    bekle_sn: float = 3.2,
) -> dict[str, Any]:
    """Canlı LLM ile uçtan uca eval koşar, token ve maliyet ortalamalarını ölçer."""
    istemci = LLMClient(onbellek_aktif=False)
    rag = MevzuatRetriever()

    detaylar = []
    gecen = 0
    toplam_prompt_tok = 0
    toplam_comp_tok = 0
    toplam_maliyet = 0.0
    toplam_sure_ms = 0

    for idx, v in enumerate(vakalar):
        if idx > 0 and bekle_sn > 0:
            time.sleep(bekle_sn)
        beklenen = v["beklenen"]
        hata_mesaji = None
        gecti = False
        hakem_puani = None

        try:
            sonuc = analiz_et(v["belge_metni"], llm_client=istemci, retriever=rag)
            toplam_prompt_tok += sonuc.iz.prompt_tokens
            toplam_comp_tok += sonuc.iz.completion_tokens
            toplam_maliyet += sonuc.iz.tahmini_maliyet_usd
            toplam_sure_ms += sonuc.iz.sure_ms

            sig = next(t for t in sonuc.analiz.taraflar if t.rol == "sigortali")
            kar = next(t for t in sonuc.analiz.taraflar if t.rol == "karsi_taraf")

            kusur_ok = (
                sig.kusur_orani == beklenen["sigortali_kusur_orani"]
                and kar.kusur_orani == beklenen["karsi_taraf_kusur_orani"]
            )
            tutar_ok = abs(sonuc.analiz.toplam_hasar_try - Decimal(beklenen["toplam_hasar_try"])) <= Decimal("1.00")
            tazminat_ok = abs(
                sonuc.tazminat.onerilen_tazminat_try - Decimal(beklenen["onerilen_tazminat_try"])
            ) <= Decimal("1.00")
            atif_ok = any(a in sonuc.analiz.dayanak_atiflari for a in beklenen["beklenen_atiflar"])
            onay_ok = sonuc.analiz.insan_onayi_gerekli is True

            gecti = kusur_ok and tutar_ok and tazminat_ok and atif_ok and onay_ok

            if judge_aktif:
                hakem_metin, _ = istemci.metin_uret(
                    system_prompt=(
                        "Sen bir sigorta hasar değerlendirme hakemisin. Verilen gerekçenin "
                        "mevzuat atıflarıyla tutarlılığını 0 (tutarsız) veya 1 (tutarlı) olarak "
                        "yalnızca tek bir rakamla değerlendir."
                    ),
                    user_prompt=(
                        f"Beklenen atıflar: {beklenen['beklenen_atiflar']}\n"
                        f"Üretilen atıflar: {sonuc.analiz.dayanak_atiflari}\n"
                        f"Gerekçe: {sonuc.analiz.gerekce}"
                    ),
                )
                hakem_puani = 1 if "1" in hakem_metin else 0

            detaylar.append(
                {
                    "vaka_id": v["vaka_id"],
                    "zorlayici": v["zorlayici"],
                    "gecti": gecti,
                    "kusur_ok": kusur_ok,
                    "tutar_ok": tutar_ok,
                    "tazminat_ok": tazminat_ok,
                    "atif_ok": atif_ok,
                    "onay_ok": onay_ok,
                    "hakem_puani": hakem_puani,
                    "tokens": sonuc.iz.total_tokens,
                    "maliyet_usd": sonuc.iz.tahmini_maliyet_usd,
                    "sure_ms": sonuc.iz.sure_ms,
                }
            )
        except Exception as exc:
            hata_mesaji = str(exc)
            detaylar.append(
                {
                    "vaka_id": v["vaka_id"],
                    "zorlayici": v["zorlayici"],
                    "gecti": False,
                    "hata": hata_mesaji,
                }
            )

        if gecti:
            gecen += 1

    n = max(len(vakalar), 1)
    return {
        "mod": "live_llm",
        "model": istemci.model,
        "saglayici_url": istemci.base_url,
        "tarih": date.today().isoformat(),
        "zaman_iso": datetime.now(timezone.utc).isoformat(),
        "hakem": f"Deterministik alan/tutar kontrolü" + (f" + LLM hakem ({istemci.model})" if judge_aktif else ""),
        "toplam_vaka": len(vakalar),
        "zorlayici_vaka": sum(1 for v in vakalar if v["zorlayici"]),
        "gecen_vaka": gecen,
        "gecme_orani": round(gecen / n, 4),
        "ort_prompt_tokens": round(toplam_prompt_tok / n, 1),
        "ort_completion_tokens": round(toplam_comp_tok / n, 1),
        "ort_sure_ms": round(toplam_sure_ms / n, 1),
        "toplam_maliyet_usd": round(toplam_maliyet, 6),
        "istek_basi_maliyet_usd": round(toplam_maliyet / n, 6),
        "detaylar": detaylar,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Ekspertiz Analiz Eval Koşucusu")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--limit", type=int, default=0, help="İlk N vaka ile sınırla (0=tümü)")
    parser.add_argument("--judge", action="store_true", help="Canlı modda LLM hakem puanı ekle")
    parser.add_argument("--bekle", type=float, default=3.2, help="Canlı istekler arası bekleme (sn, 20/dk sınırı için)")
    parser.add_argument("--kaydet", action="store_true", help="Sonucu eval/sonuclar/ altına tarihli kaydet")
    args = parser.parse_args()

    vakalar = json.loads(EVALLER_YOLU.read_text(encoding="utf-8"))
    if args.limit > 0:
        vakalar = vakalar[: args.limit]

    if args.mode == "offline":
        rapor = _offline_degerlendir(vakalar)
    else:
        rapor = _live_degerlendir(vakalar, judge_aktif=args.judge, bekle_sn=args.bekle)

    print(
        f"[{rapor['mod']}] Tarih: {rapor['tarih']} | "
        f"Geçen: {rapor['gecen_vaka']}/{rapor['toplam_vaka']} "
        f"({rapor['gecme_orani'] * 100:.1f}%) | Zorlayıcı: {rapor['zorlayici_vaka']}"
    )

    if args.kaydet:
        SONUCLAR_DIZINI.mkdir(parents=True, exist_ok=True)
        dosya = SONUCLAR_DIZINI / f"eval_{rapor['mod']}_{rapor['tarih']}.json"
        dosya.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Rapor kaydedildi: {dosya}")


if __name__ == "__main__":
    main()
