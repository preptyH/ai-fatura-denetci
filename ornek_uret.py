"""SAHTE örnek veri üretir: 20 firma, ~500 fatura (CSV + Excel), kalemler, birkaç PDF.

Tüm firma adları, VKN'ler ve tutarlar rastgele üretilmiştir; gerçek kişi/kurumla ilgisi yoktur.
Bilerek hatalar eklenir; beklenen hatalar ornek_veri/beklenen_hatalar.csv dosyasına yazılır.
"""
from __future__ import annotations

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from fpdf import FPDF

KOK = Path(__file__).parent / "ornek_veri"
ONEK = ["Anka", "Mavi", "Yildiz", "Demir", "Ege", "Toros", "Kuzey", "Pusula", "Gunes", "Lale",
        "Kartal", "Ceviz", "Bulut", "Inci", "Safir", "Zirve", "Liman", "Nehir", "Orman", "Atlas"]
SEKTOR = ["Gida", "Lojistik", "Yazilim", "Insaat", "Tekstil", "Enerji", "Medikal", "Otomotiv"]
URUN = ["Danismanlik", "Malzeme", "Nakliye", "Bakim", "Lisans", "Kira", "Yedek parca", "Hizmet"]


def uret(seed: int = 42, n_firma: int = 20, hedef: int = 500, kok: Path = KOK) -> dict:
    rnd = random.Random(seed)
    kok.mkdir(parents=True, exist_ok=True)
    firmalar = [f"{ONEK[i]} {rnd.choice(SEKTOR)} A.S. (SAHTE)" for i in range(n_firma)]
    olcek = {f: rnd.uniform(2_000, 60_000) for f in firmalar}
    baslangic = date(2025, 1, 1)
    faturalar, kalemler, beklenen = [], [], []

    for i in range(hedef):
        firma = rnd.choice(firmalar)
        no = f"SHT2025{i + 1:06d}"
        tarih = baslangic + timedelta(days=rnd.randint(0, 300))
        vade = tarih + timedelta(days=rnd.choice([0, 15, 30, 45, 60, 90]))
        oran = rnd.choices([20, 10, 1, 0], weights=[70, 18, 10, 2])[0]
        satirlar = []
        for _ in range(rnd.randint(1, 4)):
            miktar = rnd.randint(1, 10)
            bf = round(olcek[firma] / 5 * rnd.uniform(0.5, 1.5), 2)
            satirlar.append({"fatura_no": no, "aciklama": rnd.choice(URUN),
                             "miktar": miktar, "birim_fiyat": bf})
        matrah = round(sum(s["miktar"] * s["birim_fiyat"] for s in satirlar), 2)
        kdv = round(matrah * oran / 100, 2)
        faturalar.append({"fatura_no": no, "firma": firma, "tarih": tarih.isoformat(),
                          "vade": vade.isoformat(), "matrah": matrah, "kdv_orani": float(oran),
                          "kdv_tutari": kdv, "toplam": round(matrah + kdv, 2)})
        kalemler.extend(satirlar)

    def hata(idx: int, tur: str):
        beklenen.append({"fatura_no": faturalar[idx]["fatura_no"], "hata": tur})

    idxler = rnd.sample(range(hedef), 40)
    for j, idx in enumerate(idxler):
        f = faturalar[idx]
        tur = j % 6
        if tur == 0:  # yanlış KDV oranı
            f["kdv_orani"] = 18.0
            f["kdv_tutari"] = round(f["matrah"] * 0.18, 2)
            f["toplam"] = round(f["matrah"] + f["kdv_tutari"], 2)
            hata(idx, "KDV oranı")
        elif tur == 1:  # KDV hesap hatası
            f["kdv_tutari"] = round(f["kdv_tutari"] + 137.5, 2)
            f["toplam"] = round(f["matrah"] + f["kdv_tutari"], 2)
            hata(idx, "KDV hesabı")
        elif tur == 2:  # kalem toplamı farkı
            f["matrah"] = round(f["matrah"] + 250, 2)
            f["kdv_tutari"] = round(f["matrah"] * f["kdv_orani"] / 100, 2)
            f["toplam"] = round(f["matrah"] + f["kdv_tutari"], 2)
            hata(idx, "Kalem toplamı")
        elif tur == 3:  # vade < tarih
            f["vade"] = (date.fromisoformat(f["tarih"]) - timedelta(days=10)).isoformat()
            hata(idx, "Vade")
        elif tur == 4:  # olağan dışı tutar
            for s in kalemler:
                if s["fatura_no"] == f["fatura_no"]:
                    s["birim_fiyat"] = round(olcek[f["firma"]] * rnd.uniform(40, 60), 2)
            f["matrah"] = round(sum(s["miktar"] * s["birim_fiyat"] for s in kalemler
                                    if s["fatura_no"] == f["fatura_no"]), 2)
            f["kdv_tutari"] = round(f["matrah"] * f["kdv_orani"] / 100, 2)
            f["toplam"] = round(f["matrah"] + f["kdv_tutari"], 2)
            hata(idx, "Olağan dışı tutar")
        else:  # mükerrer: aynı fatura tekrar girilmiş
            faturalar.append(dict(f))
            hata(idx, "Mükerrer")

    df = pd.DataFrame(faturalar)
    kl = pd.DataFrame(kalemler)
    df.to_csv(kok / "faturalar.csv", index=False)
    df.to_excel(kok / "faturalar.xlsx", index=False)
    kl.to_csv(kok / "kalemler.csv", index=False)
    pd.DataFrame(beklenen).to_csv(kok / "beklenen_hatalar.csv", index=False)

    pdf_dir = kok / "pdf"
    pdf_dir.mkdir(exist_ok=True)
    for f in [faturalar[i] for i in idxler[:3]] + faturalar[:2]:
        pdf_yaz(f, pdf_dir / f"{f['fatura_no']}.pdf")
    return {"fatura": len(df), "kalem": len(kl), "hata": len(beklenen)}


def pdf_yaz(f: dict, yol: Path) -> None:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, "E-FATURA (SAHTE ORNEK)", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=12)
    for etiket, deger in [("Fatura No", f["fatura_no"]), ("Firma", f["firma"]),
                          ("Tarih", f["tarih"]), ("Vade", f["vade"]),
                          ("Matrah", f"{f['matrah']:.2f}"), ("KDV Orani", f"%{f['kdv_orani']:g}"),
                          ("KDV Tutari", f"{f['kdv_tutari']:.2f}"),
                          ("Genel Toplam", f"{f['toplam']:.2f}")]:
        pdf.cell(0, 8, f"{etiket}: {deger}", new_x="LMARGIN", new_y="NEXT")
    pdf.output(str(yol))


if __name__ == "__main__":
    print(uret())
