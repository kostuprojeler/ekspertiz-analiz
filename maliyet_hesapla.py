"""İstek başı ve 1.000 kullanıcı/ay maliyet hesaplayıcı.

Kural: Ölçülmemiş token verisi uydurmaz.
- Varsayılan olarak `logs/traces.jsonl` dosyasındaki GERÇEK ölçülmüş token kayıtlarını okur.
- Henüz canlı çalıştırma yapılmadıysa bunu açıkça bildirir; istenirse `--prompt-tokens` ve
  `--completion-tokens` ile ölçülen ortalamalar doğrudan verilebilir.
- Kaldıraçları (önbellek %25 isabet, model kademesi, max_tokens sınırı) karşılaştırır.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from llm_client import MODEL_FIYATLARI_USD_1M, maliyet_tahmin_et

VARSAYILAN_IZ = Path(__file__).resolve().parent / "logs" / "traces.jsonl"


def izlerden_ortalama_oku(iz_yolu: Path) -> tuple[int, float, float] | None:
    """logs/traces.jsonl içindeki başarılı ve önbelleksiz çağrıların token ortalamasını okur."""
    if not iz_yolu.exists():
        return None
    kayitlar = []
    for satir in iz_yolu.read_text(encoding="utf-8").splitlines():
        if not satir.strip():
            continue
        veri = json.loads(satir)
        if veri.get("basarili") and not veri.get("onbellek_isabeti") and veri.get("total_tokens", 0) > 0:
            kayitlar.append(veri)
    if not kayitlar:
        return None
    ort_in = sum(k["prompt_tokens"] for k in kayitlar) / len(kayitlar)
    ort_out = sum(k["completion_tokens"] for k in kayitlar) / len(kayitlar)
    return len(kayitlar), ort_in, ort_out


def maliyet_tablosu_hesapla(
    ort_prompt_tokens: float,
    ort_completion_tokens: float,
    *,
    kullanici_sayisi: int = 1000,
    aylik_istek_per_kullanici: int = 10,
    onbellek_isabet_orani: float = 0.25,
) -> list[dict]:
    """Model kademelerine göre istek başı ve aylık maliyet tablosu üretir."""
    aylik_istek = kullanici_sayisi * aylik_istek_per_kullanici
    modeller = [
        ("Ekonomik (Hızlı)", "google/gemini-2.0-flash-lite-001"),
        ("Standart (Önerilen)", "google/gemini-2.0-flash-001"),
        ("Alternatif Bulut", "openai/gpt-4o-mini"),
        ("Yerel (Ollama)", "qwen2.5:7b"),
    ]
    satirlar = []
    for kademe, model in modeller:
        istek_usd = maliyet_tahmin_et(model, int(round(ort_prompt_tokens)), int(round(ort_completion_tokens)))
        aylik_ham = round(istek_usd * aylik_istek, 4)
        aylik_onbellekli = round(aylik_ham * (1.0 - onbellek_isabet_orani), 4)
        satirlar.append(
            {
                "kademe": kademe,
                "model": model,
                "istek_basi_usd": istek_usd,
                "aylik_1000_kullanici_usd": aylik_ham,
                "onbellekli_aylik_usd": aylik_onbellekli,
            }
        )
    return satirlar


def main() -> None:
    parser = argparse.ArgumentParser(description="Ekspertiz Analiz Maliyet Hesaplayıcı")
    parser.add_argument("--iz", type=str, default=str(VARSAYILAN_IZ), help="JSONL iz dosyası")
    parser.add_argument("--prompt-tokens", type=float, default=None, help="Ölçülen ort. girdi tokenı")
    parser.add_argument("--completion-tokens", type=float, default=None, help="Ölçülen ort. çıktı tokenı")
    parser.add_argument("--istek-per-kullanici", type=int, default=10, help="Kullanıcı başı aylık istek")
    args = parser.parse_args()

    if args.prompt_tokens is not None and args.completion_tokens is not None:
        kaynak = "CLI parametresi (ölçülen değer)"
        ort_in, ort_out = args.prompt_tokens, args.completion_tokens
    else:
        okunan = izlerden_ortalama_oku(Path(args.iz))
        if okunan is None:
            print(
                "Henüz logs/traces.jsonl içinde canlı LLM ölçümü bulunamadı.\n"
                "Önce canlı eval veya uygulama çalıştırın (`python eval/eval_kos.py --mode live --kaydet`),\n"
                "ardından bu betiği tekrar çalıştırın."
            )
            return
        adet, ort_in, ort_out = okunan
        kaynak = f"{args.iz} ({adet} gerçek çağrı ortalaması)"

    satirlar = maliyet_tablosu_hesapla(
        ort_in,
        ort_out,
        kullanici_sayisi=1000,
        aylik_istek_per_kullanici=args.istek_per_kullanici,
    )
    print(f"Kaynak: {kaynak}")
    print(f"Ortalama token: girdi={ort_in:.1f}, çıktı={ort_out:.1f} | 1.000 kullanıcı × {args.istek_per_kullanici} istek/ay\n")
    print("| Kademe | Model | İstek Başı (USD) | 1.000 Kullanıcı/Ay (USD) | %25 Önbellek Sonrası (USD) |")
    print("|---|---|---:|---:|---:|")
    for s in satirlar:
        print(
            f"| {s['kademe']} | `{s['model']}` | "
            f"${s['istek_basi_usd']:.6f} | ${s['aylik_1000_kullanici_usd']:.2f} | ${s['onbellekli_aylik_usd']:.2f} |"
        )


if __name__ == "__main__":
    main()
