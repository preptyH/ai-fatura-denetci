"""CSV / Excel / PDF fatura okuma."""
from __future__ import annotations

import re

import pandas as pd
from pypdf import PdfReader

ZORUNLU = ["fatura_no", "firma", "tarih", "vade", "matrah", "kdv_orani", "kdv_tutari", "toplam"]


def tablo_oku(kaynak, ad: str = "") -> pd.DataFrame:
    ad = (ad or str(kaynak)).lower()
    df = pd.read_excel(kaynak) if ad.endswith((".xlsx", ".xls")) else pd.read_csv(kaynak)
    eksik = [c for c in ZORUNLU if c not in df.columns]
    if eksik:
        raise ValueError(f"Eksik kolon(lar): {', '.join(eksik)}")
    df["fatura_no"] = df["fatura_no"].astype(str)
    return df


_ALAN = {
    "fatura_no": r"Fatura No:\s*(\S+)",
    "firma": r"Firma:\s*(.+)",
    "tarih": r"Tarih:\s*(\d{4}-\d{2}-\d{2})",
    "vade": r"Vade:\s*(\d{4}-\d{2}-\d{2})",
    "matrah": r"Matrah:\s*([\d.]+)",
    "kdv_orani": r"KDV Orani:\s*%?([\d.]+)",
    "kdv_tutari": r"KDV Tutari:\s*([\d.]+)",
    "toplam": r"Genel Toplam:\s*([\d.]+)",
}


def pdf_oku(kaynak) -> dict:
    metin = "\n".join(p.extract_text() or "" for p in PdfReader(kaynak).pages)
    kayit = {}
    for alan, desen in _ALAN.items():
        m = re.search(desen, metin)
        if not m:
            raise ValueError(f"PDF'te '{alan}' alanı bulunamadı")
        kayit[alan] = m.group(1).strip()
    for k in ("matrah", "kdv_orani", "kdv_tutari", "toplam"):
        kayit[k] = float(kayit[k])
    return kayit


def pdfleri_oku(kaynaklar) -> pd.DataFrame:
    return pd.DataFrame([pdf_oku(k) for k in kaynaklar], columns=ZORUNLU)
