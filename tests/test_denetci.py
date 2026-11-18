from datetime import date

import pandas as pd
import pytest

from denetci.checks import (denetle, kalem_kontrol, kdv_kontrol, mukerrer_kontrol,
                            tarih_kontrol, zskor_kontrol)
from denetci.io import pdf_oku, tablo_oku
from denetci.llm import acikla
from ornek_uret import pdf_yaz, uret


def fatura(no="F1", firma="A", tarih="2025-01-10", vade="2025-02-10",
           matrah=100.0, oran=20.0, kdv=None, toplam=None):
    kdv = round(matrah * oran / 100, 2) if kdv is None else kdv
    toplam = round(matrah + kdv, 2) if toplam is None else toplam
    return {"fatura_no": no, "firma": firma, "tarih": tarih, "vade": vade, "matrah": matrah,
            "kdv_orani": oran, "kdv_tutari": kdv, "toplam": toplam}


def df_(*rows):
    return pd.DataFrame(list(rows))


def kontroller(bulgular):
    return [b.kontrol for b in bulgular]


def test_temiz_fatura_bulgu_uretmez():
    assert denetle(df_(fatura()), bugun=date(2025, 6, 1)).empty


@pytest.mark.parametrize("oran", [0.0, 1.0, 10.0, 20.0])
def test_gecerli_kdv_oranlari(oran):
    assert kdv_kontrol(df_(fatura(oran=oran))) == []


def test_gecersiz_kdv_orani():
    assert "KDV oranı" in kontroller(kdv_kontrol(df_(fatura(oran=18.0))))


def test_kdv_hesap_hatasi():
    assert "KDV hesabı" in kontroller(kdv_kontrol(df_(fatura(kdv=25.0))))


def test_genel_toplam_hatasi():
    assert kontroller(kdv_kontrol(df_(fatura(toplam=999.0)))) == ["Genel toplam"]


def test_yuvarlama_toleransi():
    assert kdv_kontrol(df_(fatura(kdv=20.03, toplam=120.03))) == []


def test_mukerrer_ayni_no():
    b = mukerrer_kontrol(df_(fatura(), fatura()))
    assert len(b) == 2 and all(x.seviye == "yuksek" for x in b)


def test_mukerrer_farkli_no_ayni_icerik():
    b = mukerrer_kontrol(df_(fatura(no="F1"), fatura(no="F2")))
    assert len(b) == 2 and all(x.seviye == "orta" for x in b)


def test_farkli_firmada_ayni_no_mukerrer_degil():
    assert mukerrer_kontrol(df_(fatura(firma="A"), fatura(firma="B", matrah=50))) == []


def test_kalem_toplami_farki():
    kal = pd.DataFrame([{"fatura_no": "F1", "miktar": 2, "birim_fiyat": 40.0}])
    assert kontroller(kalem_kontrol(df_(fatura()), kal)) == ["Kalem toplamı"]


def test_kalem_toplami_esit():
    kal = pd.DataFrame([{"fatura_no": "F1", "miktar": 2, "birim_fiyat": 50.0}])
    assert kalem_kontrol(df_(fatura()), kal) == []


def test_kalem_yoksa_atlanir():
    assert kalem_kontrol(df_(fatura()), None) == []


def test_vade_tarihten_once():
    assert "Vade" in kontroller(tarih_kontrol(df_(fatura(vade="2025-01-01")), date(2025, 6, 1)))


def test_gelecek_tarih():
    b = tarih_kontrol(df_(fatura(tarih="2030-01-01", vade="2030-02-01")), date(2025, 6, 1))
    assert "Tarih" in kontroller(b)


def test_okunamayan_tarih():
    assert kontroller(tarih_kontrol(df_(fatura(tarih="bozuk")), date(2025, 6, 1))) == ["Tarih"]


def test_zskor_aykiri_tutar():
    rows = [fatura(no=f"F{i}", matrah=100.0 + i) for i in range(20)]
    rows.append(fatura(no="BUYUK", matrah=100_000.0))
    b = zskor_kontrol(df_(*rows))
    assert [x.fatura_no for x in b] == ["BUYUK"]


def test_zskor_sabit_tutarda_bulgu_yok():
    assert zskor_kontrol(df_(*[fatura(no=f"F{i}") for i in range(10)])) == []


def test_llm_anahtarsiz_kurala_duser(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    b = denetle(df_(fatura(oran=18.0)), bugun=date(2025, 6, 1))
    metin, kaynak = acikla(b)
    assert kaynak == "kural" and "bulgu" in metin


def test_llm_hata_verirse_calismaya_devam(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "gecersiz-test-anahtari")
    import google.genai as genai

    def patla(*a, **k):
        raise RuntimeError("ağ yok")
    monkeypatch.setattr(genai, "Client", patla)
    metin, kaynak = acikla(denetle(df_(fatura(oran=18.0)), bugun=date(2025, 6, 1)))
    assert kaynak == "kural" and "Gemini kullanılamadı" in metin


def test_pdf_yaz_oku(tmp_path):
    f = fatura(no="PDF1", firma="Test A.S. (SAHTE)")
    yol = tmp_path / "f.pdf"
    pdf_yaz(f, yol)
    okunan = pdf_oku(yol)
    assert okunan["fatura_no"] == "PDF1" and okunan["toplam"] == pytest.approx(120.0)
    assert okunan["firma"] == "Test A.S. (SAHTE)"


def test_eksik_kolon_hatasi(tmp_path):
    yol = tmp_path / "x.csv"
    pd.DataFrame({"fatura_no": ["1"]}).to_csv(yol, index=False)
    with pytest.raises(ValueError, match="Eksik kolon"):
        tablo_oku(yol)


def test_ornek_veri_ekilen_hatalari_yakalar(tmp_path):
    ozet = uret(seed=7, kok=tmp_path)
    assert ozet["fatura"] >= 500
    df = tablo_oku(tmp_path / "faturalar.xlsx")
    assert df["firma"].nunique() == 20
    bulgular = denetle(df, pd.read_csv(tmp_path / "kalemler.csv"), bugun=date(2026, 1, 1))
    beklenen = pd.read_csv(tmp_path / "beklenen_hatalar.csv")
    yakalanan = set(bulgular["fatura_no"].astype(str))
    kacan = beklenen[~beklenen["fatura_no"].astype(str).isin(yakalanan)]
    assert kacan.empty, kacan
    assert len(list((tmp_path / "pdf").glob("*.pdf"))) == 5
