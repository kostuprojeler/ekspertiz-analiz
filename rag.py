"""Türkçe mevzuat derlemi üzerinde hafif, çevrimdışı çalışabilen BM25/TF-IDF RAG getiricisi.

Neden bu tasarım?
- Streamlit Community Cloud gibi sıfır maliyetli ortamlarda ağır GPU/PyTorch modelleri olmadan
  milisaniyeler içinde soğuk başlangıç yapar.
- Tamamen çevrimdışı ve deterministiktir; CI testlerinde ağ erişimi gerektirmez.
- İsteğe bağlı olarak EMBED_MODEL ayarlandığında OpenAI uyumlu gömme uç noktasıyla
  hibrit/vektör arama desteğine genișletilebilir.
"""
from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

VARSAYILAN_DERLEM_YOLU = Path(__file__).resolve().parent / "data" / "mevzuat" / "mevzuat_derlemi.json"

TR_STOPWORDS = {
    "ve", "veya", "ile", "bir", "bu", "şu", "o", "da", "de", "ki", "için",
    "olarak", "gibi", "ise", "ama", "fakat", "ancak", "olan", "olup", "eden",
    "edilen", "üzere", "kadar", "sonra", "önce", "daha", "çok", "her", "tüm",
    "ya", "ne", "mi", "mı", "mu", "mü", "tarafından", "halinde", "durumunda",
    "araç", "aracı", "aracın", "sürücü", "sürücüsü", "kaza", "trafik",
}


def tr_normalizasyon(metin: str) -> str:
    """Türkçe büyük/küçük harf (İ/i, I/ı) duyarlı küçük harfe çevirme."""
    ceviri = str.maketrans({"İ": "i", "I": "ı", "Ş": "ş", "Ğ": "ğ", "Ü": "ü", "Ö": "ö", "Ç": "ç"})
    return metin.translate(ceviri).lower()


def _asciify(metin: str) -> str:
    """Türkçe karakter varyasyonlarını eşleştirmek için diakritik sadeleştirme."""
    ceviri = str.maketrans({"ı": "i", "ş": "s", "ğ": "g", "ü": "u", "ö": "o", "ç": "c"})
    return metin.translate(ceviri)


def tokenize(metin: str) -> list[str]:
    """Basit Türkçe kelime + kök-önek (prefix) bölücü."""
    norm = tr_normalizasyon(metin)
    ham_kelimeler = re.findall(r"[a-zçğıöşü0-9]+", norm)
    tokens: list[str] = []
    for k in ham_kelimeler:
        if len(k) < 2 or k in TR_STOPWORDS:
            continue
        asc = _asciify(k)
        tokens.append(asc)
        # Türkçe sondan eklemeli yapı için 5 karakterlik gövde öneği (ör. "kavşaklarda" -> "kavsa")
        if len(asc) >= 6:
            tokens.append(asc[:5])
    return tokens


@dataclass(frozen=True)
class MevzuatParca:
    kod: str
    baslik: str
    kaynak: str
    metin: str
    anahtar_kelimeler: tuple[str, ...]
    tipik_kusur_notu: str
    skor: float = 0.0

    def prompt_ozeti(self) -> str:
        return (
            f"[{self.kod}] {self.baslik}\n"
            f"Kaynak: {self.kaynak}\n"
            f"İçerik: {self.metin}\n"
            f"Değerlendirme Notu: {self.tipik_kusur_notu}"
        )


class MevzuatRetriever:
    """BM25 + anahtar kelime eşleşmesi kullanan Türkçe mevzuat getiricisi."""

    def __init__(self, derlem_yolu: Path | str = VARSAYILAN_DERLEM_YOLU) -> None:
        self.derlem_yolu = Path(derlem_yolu)
        with self.derlem_yolu.open("r", encoding="utf-8") as f:
            ham = json.load(f)

        self.parcalar: list[MevzuatParca] = [
            MevzuatParca(
                kod=item["kod"],
                baslik=item["baslik"],
                kaynak=item["kaynak"],
                metin=item["metin"],
                anahtar_kelimeler=tuple(item.get("anahtar_kelimeler", [])),
                tipik_kusur_notu=item.get("tipik_kusur_notu", ""),
            )
            for item in ham
        ]
        self.gecerli_kodlar: dict[str, MevzuatParca] = {
            self._kod_norm(p.kod): p for p in self.parcalar
        }

        # BM25 istatistikleri
        self._doc_tokens: list[list[str]] = []
        self._df: dict[str, int] = {}
        for p in self.parcalar:
            # Anahtar kelimeleri ve başlığı ağırlıklandırmak için 2x ekle
            birlesik = f"{p.kod} {p.baslik} {p.baslik} {' '.join(p.anahtar_kelimeler)} {' '.join(p.anahtar_kelimeler)} {p.metin}"
            toks = tokenize(birlesik)
            self._doc_tokens.append(toks)
            for t in set(toks):
                self._df[t] = self._df.get(t, 0) + 1

        self._n = len(self.parcalar)
        self._avgdl = sum(len(t) for t in self._doc_tokens) / max(self._n, 1)

    @staticmethod
    def _kod_norm(kod: str) -> str:
        return re.sub(r"\s+", " ", tr_normalizasyon(kod)).strip()

    def ara(self, sorgu: str, top_k: int = 4) -> list[MevzuatParca]:
        """Verilen tutanak/rapor metnine en ilgili mevzuat maddelerini döndürür."""
        if not sorgu or not sorgu.strip():
            return []

        sorgu_norm = _asciify(tr_normalizasyon(sorgu))
        sorgu_tokens = tokenize(sorgu)
        k1 = 1.5
        b = 0.75

        skorlu: list[MevzuatParca] = []
        for idx, parca in enumerate(self.parcalar):
            doc_toks = self._doc_tokens[idx]
            dl = len(doc_toks)
            tf_map: dict[str, int] = {}
            for t in doc_toks:
                tf_map[t] = tf_map.get(t, 0) + 1

            skor = 0.0
            for q in sorgu_tokens:
                tf = tf_map.get(q, 0)
                if tf == 0:
                    continue
                df = self._df.get(q, 0)
                idf = math.log(1 + (self._n - df + 0.5) / (df + 0.5))
                skor += idf * (tf * (k1 + 1)) / (tf + k1 * (1 - b + b * dl / max(self._avgdl, 1.0)))

            # İfade düzeyinde doğrudan anahtar kelime bonusu (ör. "arkadan çarpma", "kırmızı ışık")
            for kw in parca.anahtar_kelimeler:
                kw_norm = _asciify(tr_normalizasyon(kw))
                if kw_norm and kw_norm in sorgu_norm:
                    skor += 3.0

            skorlu.append(
                MevzuatParca(
                    kod=parca.kod,
                    baslik=parca.baslik,
                    kaynak=parca.kaynak,
                    metin=parca.metin,
                    anahtar_kelimeler=parca.anahtar_kelimeler,
                    tipik_kusur_notu=parca.tipik_kusur_notu,
                    skor=round(skor, 4),
                )
            )

        skorlu.sort(key=lambda x: x.skor, reverse=True)
        # Pozitif skorlu olanları al; hiç eşleşme yoksa tazminat genel şartlarını döndür
        secilen = [p for p in skorlu if p.skor > 0][:top_k]
        if not secilen:
            return skorlu[: min(2, top_k)]
        return secilen

    def atif_dogrula(self, atiflar: list[str]) -> tuple[list[str], list[str]]:
        """Modelin ürettiği atıfları derlemle karşılaştırır.

        Returns:
            (gecerli_atiflar, gecersiz_atiflar)
        """
        gecerli: list[str] = []
        gecersiz: list[str] = []
        for atif in atiflar:
            norm = self._kod_norm(atif)
            # Tam kod eşleşmesi veya kodun atıf metni içinde geçmesi (ör. "KTK md. 84/d - Arkadan çarpma")
            bulunan = None
            if norm in self.gecerli_kodlar:
                bulunan = self.gecerli_kodlar[norm].kod
            else:
                for kod_norm, parca in self.gecerli_kodlar.items():
                    if kod_norm in norm:
                        bulunan = parca.kod
                        break
            if bulunan:
                if bulunan not in gecerli:
                    gecerli.append(bulunan)
            else:
                gecersiz.append(atif)
        return gecerli, gecersiz
