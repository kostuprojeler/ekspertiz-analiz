"""Ekspertiz Analiz — Streamlit web arayüzü.

Tasarım ilkesi:
- Arayüz yalnızca sunum ve kullanıcı etkileşimi içindir; tüm iş mantığı analizor.py,
  rag.py, llm_client.py, schemas.py ve tazminat.py katmanlarındadır.
- Yüksek riskli finansal alan: Sistem karar vermez, öneri üretir. Uzman onayı olmadan
  hiçbir öneri kesinleşmez.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from pydantic import ValidationError

from analizor import AnalizSonucu, AtifDogrulamaHatasi, GirdiHatasi, analiz_et
from llm_client import LLMYapilandirmaHatasi, SemaDogrulamaHatasi
from schemas import InsanOnayKaydi

load_dotenv()

KOK_DIZIN = Path(__file__).resolve().parent
DEMO_VAKALAR_YOLU = KOK_DIZIN / "data" / "sentetik" / "ornek_vakalar.json"


@st.cache_data
def demo_vakalari_yukle() -> list[dict]:
    if not DEMO_VAKALAR_YOLU.exists():
        return []
    return json.loads(DEMO_VAKALAR_YOLU.read_text(encoding="utf-8"))


def _st_secret_veya_env(anahtar: str, varsayilan: str = "") -> str:
    """Önce ortam değişkenine, yoksa Streamlit Cloud secrets'a bakar."""
    deger = os.getenv(anahtar, "").strip()
    if deger:
        return deger
    try:
        if anahtar in st.secrets:
            return str(st.secrets[anahtar]).strip()
    except Exception:
        pass
    return varsayilan


def _ortami_hazirla() -> tuple[str, str, bool]:
    """Streamlit secrets varsa ortam değişkenine aktarır; anahtarı asla ekrana basmaz."""
    for k in ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL", "LLM_MAX_TOKENS"):
        if not os.getenv(k):
            v = _st_secret_veya_env(k)
            if v:
                os.environ[k] = v
    base_url = os.getenv("LLM_BASE_URL", "(tanımsız)")
    model = os.getenv("LLM_MODEL", "(tanımsız)")
    key = os.getenv("LLM_API_KEY", "")
    hazir = bool(base_url and model and key and key != "buraya_anahtar")
    return base_url, model, hazir


def main() -> None:
    st.set_page_config(
        page_title="Ekspertiz Analiz — Hasar Ön İnceleme",
        page_icon="📋",
        layout="wide",
    )

    st.title("Ekspertiz Analiz")
    st.caption(
        "Trafik kazası tutanağı ve ekspertiz raporu ön inceleme asistanı. "
        "Sistem karar vermez, yalnızca mevzuat atıflı öneri ve deterministik ön hesap üretir."
    )

    st.info(
        "**KVKK ve Yüksek Risk Uyarısı:** Lütfen yalnızca anonimleştirilmiş veya sentetik "
        "belgeler yükleyin. Gerçek ad, TCKN, telefon veya IBAN girmeyin. Sistemin ürettiği "
        "tüm çıktılar **öneri** niteliğindedir; uzman onayı olmadan hiçbir dosya kesinleşmez."
    )

    base_url, model_adi, llm_hazir = _ortami_hazirla()

    # --- Yan Menü ---
    with st.sidebar:
        st.header("Yapılandırma")
        st.markdown(f"**Model:** `{model_adi}`")
        st.markdown(f"**Uç Nokta:** `{base_url}`")
        if llm_hazir:
            st.success("LLM bağlantısı yapılandırıldı.")
        else:
            st.warning(
                "LLM_API_KEY / LLM_BASE_URL / LLM_MODEL eksik. "
                "Yerelde `.env`, bulutta Streamlit Secrets üzerinden tanımlayın."
            )

        st.divider()
        st.header("Poliçe ve Hesap Parametreleri")
        police_limiti = st.number_input(
            "ZMSS Poliçe Limiti (TL)",
            min_value=0.0,
            value=200000.0,
            step=10000.0,
            format="%.2f",
        )
        muafiyet = st.number_input(
            "Muafiyet (TL)",
            min_value=0.0,
            value=0.0,
            step=500.0,
            format="%.2f",
        )
        deger_kaybi = st.number_input(
            "Değer Kaybı (TL, varsa)",
            min_value=0.0,
            value=0.0,
            step=1000.0,
            format="%.2f",
        )
        sovtaj = st.number_input(
            "Sovtaj Kesintisi (TL, varsa)",
            min_value=0.0,
            value=0.0,
            step=500.0,
            format="%.2f",
        )

    # --- Belge Girdisi ---
    st.subheader("1. Belge Yükleme veya Seçme")
    demo_vakalar = demo_vakalari_yukle()
    girdi_sekmesi1, girdi_sekmesi2, girdi_sekmesi3 = st.tabs(
        ["Hazır 5 Sentetik Vaka", "Metin Yapıştır", "Metin Dosyası (.txt) Yükle"]
    )

    secilen_metin = ""
    varsayilan_dosya_no = "D-WEB-001"

    with girdi_sekmesi1:
        if demo_vakalar:
            secenekler = {
                f"{v['vaka_id']} — {v['senaryo_tipi']}": v for v in demo_vakalar
            }
            secim = st.selectbox("Hazır sentetik vaka seçin:", list(secenekler.keys()))
            vaka = secenekler[secim]
            secilen_metin = vaka["belge_metni"]
            varsayilan_dosya_no = vaka["vaka_id"]
            st.text_area("Seçilen sentetik belge önizlemesi:", value=secilen_metin, height=220, disabled=True)
        else:
            st.warning("Henüz sentetik demo vakaları üretilmemiş (`python sentetik_veri.py`).")

    with girdi_sekmesi2:
        yapistirilan = st.text_area(
            "Kaza tutanağı ve ekspertiz raporu metnini yapıştırın:",
            height=220,
            placeholder="Dosya No, tarafların plakaları, olay özeti ve hasar kalemlerini içeren metin...",
        )
        if yapistirilan.strip():
            secilen_metin = yapistirilan
            varsayilan_dosya_no = "D-METIN-001"

    with girdi_sekmesi3:
        yuklenen = st.file_uploader("Anonimleştirilmiş `.txt` tutanak/rapor yükleyin", type=["txt"])
        if yuklenen is not None:
            secilen_metin = yuklenen.read().decode("utf-8", errors="replace")
            varsayilan_dosya_no = Path(yuklenen.name).stem
            st.text_area("Yüklenen belge:", value=secilen_metin, height=180, disabled=True)

    analiz_butonu = st.button("Ön İnceleme Başlat", type="primary", use_container_width=True)

    if analiz_butonu:
        st.session_state.pop("onay_kaydi", None)
        with st.spinner("Belge inceleniyor, mevzuat getiriliyor ve deterministik ön hesap yapılıyor..."):
            try:
                sonuc = analiz_et(
                    secilen_metin,
                    dosya_no_varsayilan=varsayilan_dosya_no,
                    police_limiti_try=Decimal(str(police_limiti)),
                    muafiyet_try=Decimal(str(muafiyet)),
                    deger_kaybi_try=Decimal(str(deger_kaybi)),
                    sovtaj_try=Decimal(str(sovtaj)),
                )
                st.session_state["son_analiz"] = sonuc
            except GirdiHatasi as exc:
                st.error(f"Girdi hatası: {exc}")
            except LLMYapilandirmaHatasi as exc:
                st.error(f"Yapılandırma hatası: {exc}")
            except AtifDogrulamaHatasi as exc:
                st.error(f"Kaynak doğrulama hatası (atıfsız öneri reddedildi): {exc}")
            except SemaDogrulamaHatasi as exc:
                st.error(f"Çıktı şema doğrulamasından geçemedi: {exc}")
            except Exception as exc:
                st.error(f"Beklenmeyen hata: {exc}")

    sonuc: AnalizSonucu | None = st.session_state.get("son_analiz")
    if sonuc is None:
        return

    # --- Uyarılar ---
    if sonuc.uyarilar:
        st.subheader("Uyarılar ve Güvenlik Kontrolleri")
        for u in sonuc.uyarilar:
            st.warning(u)

    # --- 2. Çıkarılan Alanlar ---
    st.subheader("2. Çıkarılan Alanlar ve Kusur Önerisi (LLM + Pydantic Doğrulamalı)")
    col1, col2, col3 = st.columns(3)
    col1.metric("Dosya No", sonuc.analiz.dosya_no)
    col2.metric("Toplam Hasar (Kalemler)", f"{sonuc.analiz.toplam_hasar_try:,.2f} TL")
    col3.metric("Model Güven Skoru", f"{sonuc.analiz.guven:.2f}")

    taraf_df = pd.DataFrame(
        [
            {
                "Rol": "Sigortalı" if t.rol == "sigortali" else "Karşı Taraf",
                "Plaka": t.plaka,
                "Önerilen Kusur (%)": t.kusur_orani,
            }
            for t in sonuc.analiz.taraflar
        ]
    )
    kalem_df = pd.DataFrame(
        [
            {"Hasar Kalemi": k.aciklama, "Tutar (TL)": f"{k.tutar_try:,.2f}"}
            for k in sonuc.analiz.kalemler
        ]
    )

    c_sol, c_sag = st.columns(2)
    with c_sol:
        st.markdown("**Taraflar ve Önerilen Kusur Dağılımı**")
        st.dataframe(taraf_df, use_container_width=True, hide_index=True)
    with c_sag:
        st.markdown("**Hasar Kalemleri**")
        st.dataframe(kalem_df, use_container_width=True, hide_index=True)

    if sonuc.analiz.gerekce:
        st.markdown(f"**Öneri Gerekçesi:** {sonuc.analiz.gerekce}")

    # --- 3. Mevzuat Atıfları (RAG) ---
    st.subheader("3. Mevzuat Dayanakları ve Kaynak Atıfları (RAG)")
    st.markdown("**Doğrulanmış Atıflar:** " + " · ".join(f"`{a}`" for a in sonuc.analiz.dayanak_atiflari))
    with st.expander("Getirilen mevzuat metinlerini görüntüle"):
        for parca in sonuc.mevzuat_parcalari:
            st.markdown(f"**{parca.kod} — {parca.baslik}** _(BM25 skor: {parca.skor})_")
            st.caption(parca.kaynak)
            st.write(parca.metin)
            st.divider()

    # --- 4. Deterministik Tazminat Ön Hesabı ---
    st.subheader("4. Deterministik Tazminat Ön Hesabı (Python Kodu)")
    t_col1, t_col2, t_col3 = st.columns(3)
    t_col1.metric("Karşı Taraf Kusur Payı", f"{sonuc.tazminat.kusur_payina_dusen_try:,.2f} TL")
    t_col2.metric("Poliçe Limiti", f"{sonuc.tazminat.police_limiti_try:,.2f} TL")
    t_col3.metric(
        "Önerilen Tazminat (Ön Hesap)",
        f"{sonuc.tazminat.onerilen_tazminat_try:,.2f} TL",
        delta="Limit aşıldı" if sonuc.tazminat.limit_asildi else "Limit dahilinde",
        delta_color="inverse" if sonuc.tazminat.limit_asildi else "normal",
    )
    with st.expander("Adım adım hesaplama dökümü"):
        for adim in sonuc.tazminat.hesaplama_adimlari:
            st.write(adim)

    # --- İz (Trace) Bilgisi ---
    with st.expander("Çağrı İzi ve Maliyet Özeti (Trace)"):
        iz = sonuc.iz
        st.json(
            {
                "model": iz.model,
                "prompt_tokens": iz.prompt_tokens,
                "completion_tokens": iz.completion_tokens,
                "total_tokens": iz.total_tokens,
                "sure_ms": iz.sure_ms,
                "deneme_sayisi": iz.deneme_sayisi,
                "tahmini_maliyet_usd": iz.tahmini_maliyet_usd,
                "onbellek_isabeti": iz.onbellek_isabeti,
            }
        )

    # --- 5. Zorunlu İnsan Onayı Ekranı ---
    st.divider()
    st.subheader("5. Zorunlu İnsan Onayı (Hasar Uzmanı Karar Ekranı)")

    mevcut_onay: InsanOnayKaydi | None = st.session_state.get("onay_kaydi")
    if mevcut_onay is None:
        st.error(
            "**Durum: ONAY BEKLİYOR** — Bu aşama atlanamaz. Uzman onaylamadan hiçbir öneri kesinleşmez."
        )
        with st.form("insan_onay_formu"):
            uzman_adi = st.text_input("Hasar Uzmanı Adı / Sicil (sentetik)", value="Uzman-01")
            karar = st.radio(
                "Uzman Kararı",
                options=["ONAYLANDI", "DUZELTILEREK_ONAYLANDI", "REDDEDILDI"],
                horizontal=True,
            )
            nihai_tutar = st.number_input(
                "Nihai Tazminat Tutarı (TL)",
                min_value=0.0,
                value=float(sonuc.tazminat.onerilen_tazminat_try),
                step=100.0,
                format="%.2f",
            )
            uzman_notu = st.text_area("Uzman Gerekçe / Düzeltme Notu", height=90)
            beyan = st.checkbox(
                "Öneriyi, çıkarılan alanları ve mevzuat dayanaklarını inceledim; "
                "nihai karar sorumluluğunu üstleniyorum."
            )
            kaydet = st.form_submit_button("Uzman Kararını Kaydet", type="primary")

            if kaydet:
                try:
                    kayit = InsanOnayKaydi(
                        dosya_no=sonuc.analiz.dosya_no,
                        uzman_adi=uzman_adi.strip(),
                        karar=karar,  # type: ignore[arg-type]
                        nihai_tazminat_try=Decimal(str(nihai_tutar)),
                        uzman_notu=uzman_notu.strip(),
                        onay_zamani_iso=datetime.now(timezone.utc).isoformat(),
                        sorumluluk_beyani_onaylandi=beyan,
                    )
                    st.session_state["onay_kaydi"] = kayit
                    st.rerun()
                except ValidationError as exc:
                    st.error(f"Onay kaydedilemedi: {exc.errors()[0]['msg']}")
    else:
        st.success(
            f"**Uzman Kararı Kaydedildi:** `{mevcut_onay.karar}` — "
            f"Uzman: {mevcut_onay.uzman_adi} | Nihai Tutar: {mevcut_onay.nihai_tazminat_try:,.2f} TL"
        )
        kayit_json = json.dumps(mevcut_onay.model_dump(mode="json"), ensure_ascii=False, indent=2)
        st.download_button(
            "Onay Denetim Kaydını İndir (.json)",
            data=kayit_json,
            file_name=f"onay_{mevcut_onay.dosya_no}.json",
            mime="application/json",
        )


if __name__ == "__main__":
    main()
