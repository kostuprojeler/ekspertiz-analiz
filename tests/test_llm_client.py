"""Sağlayıcıdan bağımsız LLM istemcisi testleri (mock OpenAI, ağ erişimsiz)."""
from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from llm_client import LLMClient, LLMYapilandirmaHatasi, SemaDogrulamaHatasi
from schemas import HasarAnalizi


class _SahteCompletions:
    def __init__(self, yanitlar: list[str]) -> None:
        self._yanitlar = list(yanitlar)
        self.cagri_sayisi = 0

    def create(self, **kwargs):
        icerik = self._yanitlar[min(self.cagri_sayisi, len(self._yanitlar) - 1)]
        self.cagri_sayisi += 1
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=icerik))],
            usage=SimpleNamespace(prompt_tokens=120, completion_tokens=80),
        )


class _SahteOpenAI:
    def __init__(self, yanitlar: list[str]) -> None:
        self.completions = _SahteCompletions(yanitlar)
        self.chat = SimpleNamespace(completions=self.completions)


GECERLI_JSON = json.dumps(
    {
        "dosya_no": "D-MOCK-1",
        "taraflar": [
            {"rol": "sigortali", "plaka": "34 ABC 123", "kusur_orani": 0},
            {"rol": "karsi_taraf", "plaka": "06 XY 4567", "kusur_orani": 100},
        ],
        "kalemler": [{"aciklama": "Arka tampon", "tutar_try": "12000.00"}],
        "toplam_hasar_try": "12000.00",
        "dayanak_atiflari": ["KTK md. 84/d"],
        "gerekce": "Arkadan çarpma asli kusurdur.",
        "guven": 0.91,
        "insan_onayi_gerekli": True,
    }
)


def test_hatali_semada_yeniden_deneme_ve_duzeltme(tmp_path):
    # İlk yanıt kusur toplamı 110 (geçersiz), ikinci yanıt geçerli
    bozuk = GECERLI_JSON.replace('"kusur_orani": 0', '"kusur_orani": 10')
    sahte = _SahteOpenAI([bozuk, GECERLI_JSON])

    istemci = LLMClient(
        base_url="https://mock.local/v1",
        api_key="test-key",
        model="google/gemini-2.0-flash-001",
        max_retries=2,
        trace_yolu=tmp_path / "traces.jsonl",
        client=sahte,
    )
    sonuc, iz = istemci.yapisal_uret(system_prompt="sys", user_prompt="usr", schema=HasarAnalizi)
    assert sonuc.dosya_no == "D-MOCK-1"
    assert iz.deneme_sayisi == 2
    assert iz.prompt_tokens == 240
    assert iz.basarili is True
    assert (tmp_path / "traces.jsonl").exists()


def test_max_retries_asinca_hata_verir(tmp_path):
    sahte = _SahteOpenAI(["gecerli json degil"])
    istemci = LLMClient(
        base_url="https://mock.local/v1",
        api_key="test-key",
        model="google/gemini-2.0-flash-001",
        max_retries=1,
        trace_yolu=tmp_path / "traces.jsonl",
        client=sahte,
    )
    with pytest.raises(SemaDogrulamaHatasi):
        istemci.yapisal_uret(system_prompt="sys", user_prompt="usr", schema=HasarAnalizi)
    assert sahte.completions.cagri_sayisi == 2


def test_onbellek_isabeti_ikinci_cagriyı_sifir_maliyetle_doner(tmp_path):
    sahte = _SahteOpenAI([GECERLI_JSON])
    istemci = LLMClient(
        base_url="https://mock.local/v1",
        api_key="test-key",
        model="google/gemini-2.0-flash-001",
        trace_yolu=tmp_path / "traces.jsonl",
        onbellek_aktif=True,
        client=sahte,
    )
    _, iz1 = istemci.yapisal_uret(system_prompt="sys", user_prompt="usr", schema=HasarAnalizi)
    _, iz2 = istemci.yapisal_uret(system_prompt="sys", user_prompt="usr", schema=HasarAnalizi)
    assert iz1.onbellek_isabeti is False
    assert iz2.onbellek_isabeti is True
    assert iz2.tahmini_maliyet_usd == 0.0
    assert sahte.completions.cagri_sayisi == 1


def test_eksik_ortam_degiskeni_hatasi(monkeypatch):
    monkeypatch.delenv("LLM_BASE_URL", raising=False)
    monkeypatch.delenv("LLM_API_KEY", raising=False)
    monkeypatch.delenv("LLM_MODEL", raising=False)
    with pytest.raises(LLMYapilandirmaHatasi):
        LLMClient()
