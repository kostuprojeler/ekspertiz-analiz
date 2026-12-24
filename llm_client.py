"""Sağlayıcıdan bağımsız OpenAI uyumlu LLM istemcisi.

Özellikler:
- LLM_BASE_URL, LLM_API_KEY, LLM_MODEL ortam değişkenlerinden okur.
- OpenRouter, Gemini (OpenAI uyumlu uç nokta), Groq, Ollama ile kod değişmeden çalışır.
- Pydantic şema doğrulaması başarısız olursa hata mesajını modele geri vererek sınırlı sayıda
  yeniden dener (varsayılan max_retries=2).
- Her çağrının token kullanımını, süresini ve tahmini maliyetini yerel JSONL iz dosyasına
  (logs/traces.jsonl) yazar. Gizli anahtarlar asla loglanmaz.
- İsteğe bağlı bellek içi yanıt önbelleği (maliyet kaldıracı).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypeVar

from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, ValidationError

load_dotenv()

T = TypeVar("T", bound=BaseModel)

# 1M token başına tahmini USD fiyat tablosu (input, output)
# Not: Ücretsiz katmanlarda gerçek fatura $0 olsa da maliyet analizi için referans liste fiyatları tutulur.
MODEL_FIYATLARI_USD_1M: dict[str, tuple[float, float]] = {
    "google/gemini-2.0-flash-001": (0.10, 0.40),
    "google/gemini-2.0-flash-lite-001": (0.075, 0.30),
    "gemini-2.0-flash": (0.10, 0.40),
    "gemini-2.0-flash-lite": (0.075, 0.30),
    "openai/gpt-4o-mini": (0.15, 0.60),
    "gpt-4o-mini": (0.15, 0.60),
    "llama-3.3-70b-versatile": (0.59, 0.79),
    "meta-llama/llama-3.3-70b-instruct": (0.12, 0.30),
    "qwen2.5:7b": (0.00, 0.00),
}


@dataclass
class CagiriIzi:
    """Tek bir LLM çağrısının (yeniden denemeler dahil) iz ve maliyet kaydı."""

    zaman_iso: str
    saglayici_url: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    sure_ms: int
    deneme_sayisi: int
    tahmini_maliyet_usd: float
    onbellek_isabeti: bool
    basarili: bool
    hata: str | None = None


class LLMYapilandirmaHatasi(RuntimeError):
    """Eksik ortam değişkeni veya yapılandırma hatası."""


class SemaDogrulamaHatasi(RuntimeError):
    """Yeniden denemelerden sonra bile Pydantic doğrulamasından geçemeyen yanıt."""

    def __init__(self, mesaj: str, iz: CagiriIzi, son_ham_yanit: str = "") -> None:
        super().__init__(mesaj)
        self.iz = iz
        self.son_ham_yanit = son_ham_yanit


def _json_cikar(ham_metin: str) -> str:
    """Model yanıtından markdown kod bloğu veya çevre metin varsa JSON nesnesini ayıklar."""
    metin = ham_metin.strip()
    blok = re.search(r"```(?:json)?\s*(\{.*\})\s*```", metin, flags=re.DOTALL)
    if blok:
        return blok.group(1).strip()
    ilk = metin.find("{")
    son = metin.rfind("}")
    if ilk != -1 and son != -1 and son > ilk:
        return metin[ilk : son + 1].strip()
    return metin


def maliyet_tahmin_et(model: str, prompt_tokens: int, completion_tokens: int) -> float:
    """1M token referans fiyatlarından tahmini USD maliyeti hesaplar."""
    fiyat = MODEL_FIYATLARI_USD_1M.get(model)
    if fiyat is None:
        # Kısmi eşleşme (ör. ":free" sonekli OpenRouter modelleri)
        temiz = model.removesuffix(":free")
        fiyat = MODEL_FIYATLARI_USD_1M.get(temiz, (0.15, 0.60))
    in_usd, out_usd = fiyat
    tutar = (prompt_tokens / 1_000_000) * in_usd + (completion_tokens / 1_000_000) * out_usd
    return round(tutar, 8)


class LLMClient:
    """OpenAI uyumlu sağlayıcıdan bağımsız LLM istemcisi."""

    def __init__(
        self,
        *,
        base_url: str | None = None,
        api_key: str | None = None,
        model: str | None = None,
        max_tokens: int | None = None,
        temperature: float = 0.1,
        max_retries: int = 2,
        trace_yolu: Path | str | None = None,
        onbellek_aktif: bool = True,
        client: Any | None = None,
    ) -> None:
        self.base_url = (base_url or os.getenv("LLM_BASE_URL", "")).strip()
        self.api_key = (api_key or os.getenv("LLM_API_KEY", "")).strip()
        self.model = (model or os.getenv("LLM_MODEL", "")).strip()
        self.max_tokens = max_tokens or int(os.getenv("LLM_MAX_TOKENS", "1024"))
        self.temperature = temperature
        self.max_retries = max(0, max_retries)
        self.onbellek_aktif = onbellek_aktif
        self._onbellek: dict[str, tuple[BaseModel, CagiriIzi]] = {}

        varsayilan_iz = Path(__file__).resolve().parent / "logs" / "traces.jsonl"
        self.trace_yolu = Path(trace_yolu) if trace_yolu is not None else Path(
            os.getenv("TRACE_LOG_PATH", str(varsayilan_iz))
        )

        if client is not None:
            self._client = client
        else:
            if not self.base_url or not self.api_key or not self.model:
                raise LLMYapilandirmaHatasi(
                    "LLM_BASE_URL, LLM_API_KEY ve LLM_MODEL ortam değişkenleri ayarlanmalıdır. "
                    "Örnek için .env.example dosyasına bakın."
                )
            if self.api_key == "buraya_anahtar":
                raise LLMYapilandirmaHatasi(
                    "LLM_API_KEY hâlâ örnek değer ('buraya_anahtar') içeriyor. "
                    "Lütfen .env dosyasına geçerli API anahtarınızı girin."
                )
            self._client = OpenAI(base_url=self.base_url, api_key=self.api_key)

    def _onbellek_anahtari(self, system_prompt: str, user_prompt: str, schema_adi: str) -> str:
        ham = f"{self.model}|{schema_adi}|{system_prompt}|{user_prompt}".encode("utf-8")
        return hashlib.sha256(ham).hexdigest()

    def _izi_kaydet(self, iz: CagiriIzi) -> None:
        try:
            self.trace_yolu.parent.mkdir(parents=True, exist_ok=True)
            with self.trace_yolu.open("a", encoding="utf-8") as f:
                f.write(json.dumps(asdict(iz), ensure_ascii=False) + "\n")
        except OSError:
            # Salt okunur ortamlarda (bazı bulut konteynerleri) log yazılamazsa uygulamayı düşürme
            pass

    def yapisal_uret(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        schema: type[T],
    ) -> tuple[T, CagiriIzi]:
        """LLM'den JSON yanıt alır ve verilen Pydantic şemasıyla doğrular.

        Doğrulama başarısız olursa hata mesajını modele geri vererek en fazla `max_retries`
        kez yeniden dener.
        """
        anahtar = self._onbellek_anahtari(system_prompt, user_prompt, schema.__name__)
        if self.onbellek_aktif and anahtar in self._onbellek:
            kayitli_nesne, kayitli_iz = self._onbellek[anahtar]
            cache_izi = CagiriIzi(
                zaman_iso=datetime.now(timezone.utc).isoformat(),
                saglayici_url=self.base_url,
                model=self.model,
                prompt_tokens=0,
                completion_tokens=0,
                total_tokens=0,
                sure_ms=0,
                deneme_sayisi=0,
                tahmini_maliyet_usd=0.0,
                onbellek_isabeti=True,
                basarili=True,
            )
            self._izi_kaydet(cache_izi)
            return kayitli_nesne, cache_izi  # type: ignore[return-value]

        mesajlar: list[dict[str, str]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ]

        baslangic = time.perf_counter()
        toplam_in = 0
        toplam_out = 0
        son_hata = ""
        son_ham = ""

        ek_parametreler: dict[str, Any] = {}
        if "openrouter.ai" in self.base_url:
            ek_parametreler["extra_body"] = {"reasoning": {"effort": "low"}}

        for deneme in range(1, self.max_retries + 2):
            yanit = self._client.chat.completions.create(
                model=self.model,
                messages=mesajlar,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                **ek_parametreler,
            )

            usage = getattr(yanit, "usage", None)
            if usage is not None:
                toplam_in += int(getattr(usage, "prompt_tokens", 0) or 0)
                toplam_out += int(getattr(usage, "completion_tokens", 0) or 0)

            son_ham = (yanit.choices[0].message.content or "").strip()
            json_metin = _json_cikar(son_ham)

            try:
                veri = json.loads(json_metin)
                nesne = schema.model_validate(veri)
                sure_ms = int((time.perf_counter() - baslangic) * 1000)
                iz = CagiriIzi(
                    zaman_iso=datetime.now(timezone.utc).isoformat(),
                    saglayici_url=self.base_url,
                    model=self.model,
                    prompt_tokens=toplam_in,
                    completion_tokens=toplam_out,
                    total_tokens=toplam_in + toplam_out,
                    sure_ms=sure_ms,
                    deneme_sayisi=deneme,
                    tahmini_maliyet_usd=maliyet_tahmin_et(self.model, toplam_in, toplam_out),
                    onbellek_isabeti=False,
                    basarili=True,
                )
                self._izi_kaydet(iz)
                if self.onbellek_aktif:
                    self._onbellek[anahtar] = (nesne, iz)
                return nesne, iz
            except (json.JSONDecodeError, ValidationError) as exc:
                son_hata = str(exc)
                if deneme <= self.max_retries:
                    mesajlar.append({"role": "assistant", "content": son_ham})
                    mesajlar.append(
                        {
                            "role": "user",
                            "content": (
                                "Önceki JSON yanıtın şema doğrulamasından geçemedi.\n"
                                f"Hata: {son_hata}\n"
                                "Lütfen yalnızca düzeltilmiş, geçerli tek bir JSON nesnesi döndür."
                            ),
                        }
                    )

        sure_ms = int((time.perf_counter() - baslangic) * 1000)
        hata_izi = CagiriIzi(
            zaman_iso=datetime.now(timezone.utc).isoformat(),
            saglayici_url=self.base_url,
            model=self.model,
            prompt_tokens=toplam_in,
            completion_tokens=toplam_out,
            total_tokens=toplam_in + toplam_out,
            sure_ms=sure_ms,
            deneme_sayisi=self.max_retries + 1,
            tahmini_maliyet_usd=maliyet_tahmin_et(self.model, toplam_in, toplam_out),
            onbellek_isabeti=False,
            basarili=False,
            hata=son_hata[:500],
        )
        self._izi_kaydet(hata_izi)
        raise SemaDogrulamaHatasi(
            f"{self.max_retries + 1} deneme sonunda geçerli {schema.__name__} üretilemedi: {son_hata}",
            iz=hata_izi,
            son_ham_yanit=son_ham,
        )

    def metin_uret(self, *, system_prompt: str, user_prompt: str) -> tuple[str, CagiriIzi]:
        """Hakem değerlendirmesi vb. düz metin/JSON yardımcı çağrılar için."""
        baslangic = time.perf_counter()
        yanit = self._client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        usage = getattr(yanit, "usage", None)
        p_tok = int(getattr(usage, "prompt_tokens", 0) or 0) if usage else 0
        c_tok = int(getattr(usage, "completion_tokens", 0) or 0) if usage else 0
        sure_ms = int((time.perf_counter() - baslangic) * 1000)
        icerik = (yanit.choices[0].message.content or "").strip()
        iz = CagiriIzi(
            zaman_iso=datetime.now(timezone.utc).isoformat(),
            saglayici_url=self.base_url,
            model=self.model,
            prompt_tokens=p_tok,
            completion_tokens=c_tok,
            total_tokens=p_tok + c_tok,
            sure_ms=sure_ms,
            deneme_sayisi=1,
            tahmini_maliyet_usd=maliyet_tahmin_et(self.model, p_tok, c_tok),
            onbellek_isabeti=False,
            basarili=True,
        )
        self._izi_kaydet(iz)
        return icerik, iz
