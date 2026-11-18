"""AI Fatura Denetçisi — Streamlit arayüzü.  Çalıştır: streamlit run app.py"""
from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from denetci.checks import denetle
from denetci.io import pdfleri_oku, tablo_oku
from denetci.llm import acikla

ORNEK = Path(__file__).parent / "ornek_veri"

st.set_page_config(page_title="AI Fatura Denetçisi", page_icon="🧾", layout="wide")
st.title("🧾 AI Fatura Denetçisi")
st.caption("KDV, mükerrer, kalem toplamı, vade ve olağan dışı tutar kontrolleri. "
           "Örnek veriler tamamen SAHTEDİR.")

with st.sidebar:
    st.header("Veri")
    kaynak = st.radio("Kaynak", ["Örnek veri (sahte)", "Dosya yükle"])
    tablo = kalem = None
    pdfler = []
    if kaynak == "Dosya yükle":
        tablo = st.file_uploader("Faturalar (CSV/Excel)", type=["csv", "xlsx"])
        kalem = st.file_uploader("Kalemler (opsiyonel CSV)", type=["csv"])
        pdfler = st.file_uploader("PDF faturalar (opsiyonel)", type=["pdf"],
                                  accept_multiple_files=True)
    llm_ac = st.checkbox("Gemini ile açıkla (GEMINI_API_KEY gerekir)", value=False)


@st.cache_data
def ornek_yukle():
    return tablo_oku(ORNEK / "faturalar.csv"), pd.read_csv(ORNEK / "kalemler.csv")


try:
    if kaynak == "Örnek veri (sahte)":
        df, kalemler = ornek_yukle()
    else:
        parcalar = []
        if tablo is not None:
            parcalar.append(tablo_oku(tablo, tablo.name))
        if pdfler:
            parcalar.append(pdfleri_oku(pdfler))
        if not parcalar:
            st.info("Soldan CSV/Excel veya PDF fatura yükleyin.")
            st.stop()
        df = pd.concat(parcalar, ignore_index=True)
        kalemler = pd.read_csv(kalem) if kalem is not None else None
except ValueError as e:
    st.error(f"Dosya okunamadı: {e}")
    st.stop()

bulgular = denetle(df, kalemler)
riskli = bulgular["fatura_no"].nunique()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Fatura", len(df))
c2.metric("Firma", df["firma"].nunique())
c3.metric("Bulgu", len(bulgular))
c4.metric("Riskli fatura", f"{riskli} (%{100 * riskli / max(len(df), 1):.1f})")

sol, sag = st.columns([1, 2])
with sol:
    st.subheader("Kontrol dağılımı")
    if bulgular.empty:
        st.success("Bulgu yok.")
    else:
        st.bar_chart(bulgular["kontrol"].value_counts())
with sag:
    st.subheader("Bulgular")
    seviyeler = st.multiselect("Seviye", ["yuksek", "orta", "dusuk"],
                               default=["yuksek", "orta", "dusuk"])
    st.dataframe(bulgular[bulgular["seviye"].isin(seviyeler)], use_container_width=True,
                 hide_index=True, height=320)
    st.download_button("Bulguları CSV indir", bulgular.to_csv(index=False).encode("utf-8-sig"),
                       "bulgular.csv", "text/csv")

st.subheader("Özet / açıklama")
if llm_ac:
    with st.spinner("Açıklama hazırlanıyor..."):
        metin, kaynak_ad = acikla(bulgular)
else:
    from denetci.llm import kural_ozeti
    metin, kaynak_ad = kural_ozeti(bulgular), "kural"
st.markdown(metin)
st.caption(f"Kaynak: {'Gemini' if kaynak_ad == 'gemini' else 'kural tabanlı özet'}")

with st.expander("Ham fatura verisi"):
    st.dataframe(df, use_container_width=True, hide_index=True)
