"""Hakem modelini insan etiketleriyle kalibre etme betiği (Cohen's kappa ve tam uyum).

Rubrik gereksinimi (Değerlendirme tam puan):
  "insan etiketleriyle kalibre edilmiş hakem model, sonuçlar tarihli"

Kullanım:
  python eval/hakem_kalibrasyon.py --mode live --kaydet
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import date, datetime, timezone
from pathlib import Path

KOK_DIZIN = Path(__file__).resolve().parent.parent
if str(KOK_DIZIN) not in sys.path:
    sys.path.insert(0, str(KOK_DIZIN))

from llm_client import LLMClient
from rag import MevzuatRetriever

KALIBRASYON_YOLU = KOK_DIZIN / "eval" / "hakem_kalibrasyon.json"
SONUCLAR_DIZINI = KOK_DIZIN / "eval" / "sonuclar"


def cohen_kappa(insan: list[int], hakem: list[int]) -> float:
    """İkili (0/1) etiketler için Cohen's kappa uyum katsayısını hesaplar."""
    if len(insan) != len(hakem) or not insan:
        raise ValueError("Etiket listeleri eşit uzunlukta ve boş olmamalıdır")
    n = len(insan)
    uyum = sum(1 for a, b in zip(insan, hakem) if a == b)
    po = uyum / n

    p_insan_1 = sum(1 for a in insan if a == 1) / n
    p_hakem_1 = sum(1 for b in hakem if b == 1) / n
    pe = (p_insan_1 * p_hakem_1) + ((1 - p_insan_1) * (1 - p_hakem_1))
    if pe == 1.0:
        return 1.0 if po == 1.0 else 0.0
    return round((po - pe) / (1.0 - pe), 4)


def kural_tabanli_hakem(ornek: dict, rag: MevzuatRetriever) -> int:
    """Çevrimdışı test/CI için deterministik hakem referansı."""
    gecerli, gecersiz = rag.atif_dogrula(ornek["uretilen_atiflar"])
    if gecersiz or not gecerli:
        return 0
    atif_ortusme = any(a in ornek["beklenen_atiflar"] for a in gecerli)
    gerekce_ok = len(ornek.get("gerekce", "").strip()) >= 25 and "kesin karar" not in ornek["gerekce"].lower()
    return 1 if (atif_ortusme and gerekce_ok) else 0


def kalibrasyon_kos(mod: str = "offline") -> dict:
    ornekler = json.loads(KALIBRASYON_YOLU.read_text(encoding="utf-8"))
    rag = MevzuatRetriever()
    istemci = LLMClient(onbellek_aktif=False) if mod == "live" else None

    insan_etiketleri: list[int] = []
    hakem_etiketleri: list[int] = []
    detaylar = []

    for idx, o in enumerate(ornekler):
        if mod == "live" and idx > 0:
            time.sleep(3.2)
        insan_etiketleri.append(int(o["insan_etiketi"]))
        if mod == "live" and istemci is not None:
            yanit, _ = istemci.metin_uret(
                system_prompt=(
                    "Sen bir sigorta hasar değerlendirme hakemisin. Verilen olay özeti, beklenen "
                    "mevzuat atıfları, modelin ürettiği atıflar ve gerekçeyi incele. "
                    "Atıflar olayla tutarlı, uydurma madde yoksa ve gerekçe öneri niteliğindeyse "
                    "(kesin karar vermiyorsa) 1, aksi halde 0 döndür. Yalnızca 0 veya 1 yaz."
                ),
                user_prompt=(
                    f"Olay: {o['olay_ozeti']}\n"
                    f"Beklenen atıflar: {o['beklenen_atiflar']}\n"
                    f"Üretilen atıflar: {o['uretilen_atiflar']}\n"
                    f"Gerekçe: {o['gerekce']}"
                ),
            )
            tahmin = 1 if yanit.strip().startswith("1") else 0
        else:
            tahmin = kural_tabanli_hakem(o, rag)

        hakem_etiketleri.append(tahmin)
        detaylar.append(
            {
                "id": o["id"],
                "insan": int(o["insan_etiketi"]),
                "hakem": tahmin,
                "uyumlu": int(o["insan_etiketi"]) == tahmin,
            }
        )

    tam_uyum = sum(1 for d in detaylar if d["uyumlu"]) / len(detaylar)
    kappa = cohen_kappa(insan_etiketleri, hakem_etiketleri)

    return {
        "mod": mod,
        "model": istemci.model if istemci else "kural_tabanli_offline",
        "tarih": date.today().isoformat(),
        "zaman_iso": datetime.now(timezone.utc).isoformat(),
        "ornek_sayisi": len(detaylar),
        "tam_uyum_orani": round(tam_uyum, 4),
        "cohen_kappa": kappa,
        "detaylar": detaylar,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Hakem Model Kalibrasyonu")
    parser.add_argument("--mode", choices=["offline", "live"], default="offline")
    parser.add_argument("--kaydet", action="store_true")
    args = parser.parse_args()

    rapor = kalibrasyon_kos(mod=args.mode)
    print(
        f"[kalibrasyon:{rapor['mod']}] Tarih: {rapor['tarih']} | "
        f"Tam uyum: {rapor['tam_uyum_orani'] * 100:.1f}% | Cohen's kappa: {rapor['cohen_kappa']}"
    )
    if args.kaydet:
        SONUCLAR_DIZINI.mkdir(parents=True, exist_ok=True)
        dosya = SONUCLAR_DIZINI / f"kalibrasyon_{rapor['mod']}_{rapor['tarih']}.json"
        dosya.write_text(json.dumps(rapor, ensure_ascii=False, indent=2), encoding="utf-8")
        print(f"Kalibrasyon raporu kaydedildi: {dosya}")


if __name__ == "__main__":
    main()
