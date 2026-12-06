"""Hasar dosyası çıktı şemaları ve doğrulayıcılar (Hafta 3 gereksinimi)."""
from __future__ import annotations

import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

PLAKA_RE = re.compile(r"^(0[1-9]|[1-7][0-9]|8[01])\s?[A-Z]{1,3}\s?\d{2,4}$")


class Taraf(BaseModel):
    rol: Literal["sigortali", "karsi_taraf"]
    plaka: str
    kusur_orani: int = Field(ge=0, le=100, description="Yüzde, 0-100")

    @field_validator("plaka")
    @classmethod
    def plaka_gecerli(cls, v: str) -> str:
        v = v.upper().strip()
        if not PLAKA_RE.match(v):
            raise ValueError(f"Geçersiz plaka biçimi: {v}")
        return v


class Kalem(BaseModel):
    aciklama: str
    tutar_try: Decimal = Field(ge=0)


class HasarAnalizi(BaseModel):
    dosya_no: str
    taraflar: list[Taraf] = Field(min_length=2, max_length=2)
    kalemler: list[Kalem]
    toplam_hasar_try: Decimal = Field(ge=0)
    dayanak_atiflari: list[str] = Field(
        min_length=1, description="Mevzuat/şart kaynakları; boşsa öneri geçersiz"
    )
    guven: float = Field(ge=0, le=1)
    insan_onayi_gerekli: bool = True  # yüksek riskli alan: her zaman True

    @model_validator(mode="after")
    def kusur_toplami_100(self) -> "HasarAnalizi":
        if sum(t.kusur_orani for t in self.taraflar) != 100:
            raise ValueError("Kusur oranları toplamı 100 olmalı")
        return self

    @model_validator(mode="after")
    def kalem_toplami_tutarli(self) -> "HasarAnalizi":
        if sum(k.tutar_try for k in self.kalemler) != self.toplam_hasar_try:
            raise ValueError("Kalemler toplamı toplam hasar ile uyuşmuyor")
        return self

    @field_validator("insan_onayi_gerekli")
    @classmethod
    def onay_kapatilamaz(cls, v: bool) -> bool:
        if not v:
            raise ValueError("İnsan onayı kapatılamaz")
        return v
