"""Fatura denetim kuralları. Her kontrol bir bulgu listesi döner."""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date

import pandas as pd

GECERLI_KDV = {0.0, 1.0, 10.0, 20.0}
TOLERANS = 0.05  # TL, yuvarlama payı
KOLONLAR = ["fatura_no", "firma", "kontrol", "seviye", "detay"]


@dataclass
class Bulgu:
    fatura_no: str
    firma: str
    kontrol: str
    seviye: str  # "yuksek" | "orta" | "dusuk"
    detay: str


def _b(row, kontrol: str, seviye: str, detay: str) -> Bulgu:
    return Bulgu(str(row["fatura_no"]), str(row["firma"]), kontrol, seviye, detay)


def kdv_kontrol(df: pd.DataFrame) -> list[Bulgu]:
    out = []
    for _, r in df.iterrows():
        oran = float(r["kdv_orani"])
        if oran not in GECERLI_KDV:
            out.append(_b(r, "KDV oranı", "yuksek", f"Geçersiz KDV oranı: %{oran:g}"))
        beklenen = round(float(r["matrah"]) * oran / 100, 2)
        if abs(beklenen - float(r["kdv_tutari"])) > TOLERANS:
            out.append(_b(r, "KDV hesabı", "yuksek",
                          f"KDV {float(r['kdv_tutari']):.2f}, beklenen {beklenen:.2f}"))
        toplam = round(float(r["matrah"]) + float(r["kdv_tutari"]), 2)
        if abs(toplam - float(r["toplam"])) > TOLERANS:
            out.append(_b(r, "Genel toplam", "yuksek",
                          f"Toplam {float(r['toplam']):.2f}, matrah+KDV {toplam:.2f}"))
    return out


def mukerrer_kontrol(df: pd.DataFrame) -> list[Bulgu]:
    out = []
    ayni_no = df[df.duplicated(["firma", "fatura_no"], keep=False)]
    for _, r in ayni_no.iterrows():
        out.append(_b(r, "Mükerrer", "yuksek", "Aynı firmada aynı fatura no birden fazla kez var"))
    ayni_icerik = df[df.duplicated(["firma", "toplam", "tarih"], keep=False)]
    ayni_icerik = ayni_icerik[~ayni_icerik.index.isin(ayni_no.index)]
    for _, r in ayni_icerik.iterrows():
        out.append(_b(r, "Mükerrer", "orta",
                      f"Aynı firma/tarih/tutar ({float(r['toplam']):.2f}) farklı fatura no ile"))
    return out


def kalem_kontrol(df: pd.DataFrame, kalemler: pd.DataFrame | None) -> list[Bulgu]:
    if kalemler is None or kalemler.empty:
        return []
    k = kalemler.assign(fatura_no=kalemler["fatura_no"].astype(str),
                        tutar=kalemler["miktar"] * kalemler["birim_fiyat"])
    toplamlar = k.groupby("fatura_no")["tutar"].sum().round(2)
    out = []
    for _, r in df.iterrows():
        no = str(r["fatura_no"])
        if no not in toplamlar.index:
            continue
        fark = round(float(r["matrah"]) - float(toplamlar[no]), 2)
        if abs(fark) > TOLERANS:
            out.append(_b(r, "Kalem toplamı", "orta",
                          f"Matrah {float(r['matrah']):.2f}, kalem toplamı "
                          f"{float(toplamlar[no]):.2f} (fark {fark:+.2f})"))
    return out


def tarih_kontrol(df: pd.DataFrame, bugun: date | None = None) -> list[Bulgu]:
    bugun_ts = pd.Timestamp(bugun or date.today())
    out = []
    for _, r in df.iterrows():
        t = pd.to_datetime(r["tarih"], errors="coerce")
        v = pd.to_datetime(r["vade"], errors="coerce")
        if pd.isna(t) or pd.isna(v):
            out.append(_b(r, "Tarih", "orta", "Tarih veya vade okunamadı"))
            continue
        if v < t:
            out.append(_b(r, "Vade", "orta", f"Vade ({v.date()}) fatura tarihinden ({t.date()}) önce"))
        elif (v - t).days > 365:
            out.append(_b(r, "Vade", "dusuk", f"Vade {(v - t).days} gün sonra (olağan dışı uzun)"))
        if t > bugun_ts:
            out.append(_b(r, "Tarih", "orta", f"Fatura tarihi ileride: {t.date()}"))
    return out


def _robust(seri: pd.Series) -> tuple[float, float]:
    """Medyan ve MAD (ölçeklenmiş). Aykırı değerlerin kendisi istatistiği bozmaz."""
    med = float(seri.median())
    mad = float((seri - med).abs().median()) * 1.4826
    return med, mad


def zskor_kontrol(df: pd.DataFrame, esik: float = 3.5, min_n: int = 8) -> list[Bulgu]:
    """Firma bazında robust z-skoru (medyan/MAD) ile olağan dışı tutar.

    Firmada min_n'den az fatura varsa genel dağılım kullanılır.
    """
    out = []
    genel = _robust(df["toplam"])
    for _, g in df.groupby("firma"):
        med, mad = _robust(g["toplam"]) if len(g) >= min_n else genel
        if not mad or pd.isna(mad):
            continue
        for _, r in g.iterrows():
            z = (float(r["toplam"]) - med) / mad
            if abs(z) > esik:
                out.append(_b(r, "Olağan dışı tutar", "orta",
                              f"Tutar {float(r['toplam']):.2f}, firma medyanı {med:.2f} (z={z:.1f})"))
    return out


def denetle(df: pd.DataFrame, kalemler: pd.DataFrame | None = None,
            bugun: date | None = None) -> pd.DataFrame:
    bulgular = (kdv_kontrol(df) + mukerrer_kontrol(df) + kalem_kontrol(df, kalemler)
                + tarih_kontrol(df, bugun) + zskor_kontrol(df))
    return pd.DataFrame([asdict(b) for b in bulgular], columns=KOLONLAR)
