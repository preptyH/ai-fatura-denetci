# 🧾 AI Fatura Denetçisi / AI Invoice Auditor

[![CI](https://github.com/preptyH/ai-fatura-denetci/actions/workflows/ci.yml/badge.svg)](https://github.com/preptyH/ai-fatura-denetci/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

## English

**What it solves:** accounting teams receive hundreds of invoices (CSV / Excel / text PDF) and spot-check them by hand.
This tool audits a whole list automatically and flags: wrong VAT rate or VAT amount, totals that do not add up,
duplicate invoices, line items that do not sum to the net amount, impossible due dates and unusually large amounts
(per-supplier robust z-score using median/MAD, so outliers cannot hide by inflating their own statistics).
Optionally a Gemini model explains the findings in plain language; without an API key it falls back to a rule-based summary.

**Run it:** `pip install -r requirements.txt`, then `streamlit run app.py` (sample data is included; `python ornek_uret.py` regenerates it).
**Tests:** `pytest -q` — 25 tests, including an end-to-end check that every deliberately planted error in the sample data is caught.
**Architecture:** `app.py` (Streamlit UI) → `denetci/io.py` (CSV/Excel/PDF loading and validation) → `denetci/checks.py`
(pure rule functions, one per control) → optional `denetci/llm.py` (Gemini explanation, never required).
All sample data is synthetic (company names carry a "(SAHTE)" marker).
**Limits:** a rule-based pre-audit, not a substitute for a professional auditor; VAT rates follow current Turkish rates (`GECERLI_KDV` in `denetci/checks.py`).

## Türkçe

**Ne çözer:** Muhasebe ekipleri yüzlerce faturayı elle örnekleme ile kontrol eder; bu araç listeyi bütünüyle denetleyip KDV, toplam, mükerrer, kalem, vade ve olağan dışı tutar hatalarını yakalar.
**Mimari:** `app.py` (Streamlit arayüz) → `denetci/io.py` (okuma/doğrulama) → `denetci/checks.py` (kontrol başına saf fonksiyon) → opsiyonel `denetci/llm.py` (Gemini açıklaması).

Fatura listelerini (CSV / Excel / PDF) otomatik denetleyen, Python + Streamlit ile yazılmış küçük bir araç.
İsteğe bağlı olarak bulguları **Gemini** ile Türkçe yorumlar; API anahtarı yoksa kural tabanlı özetle çalışmaya devam eder.

> ⚠️ **Örnek veriler sahtedir.** `ornek_veri/` altındaki tüm firma adları, fatura numaraları ve tutarlar
> rastgele üretilmiştir (firma adlarında "(SAHTE)" ibaresi vardır). Gerçek kişi veya kurumlarla ilgisi yoktur.

![Ekran görüntüsü](docs/ekran.png)

## Kontroller

| Kontrol | Ne yakalar | Seviye |
|---|---|---|
| KDV oranı | Geçerli oranlar dışında oran (geçerli: %0, %1, %10, %20) | yüksek |
| KDV hesabı | `kdv_tutari ≠ matrah × oran` (±0,05 TL tolerans) | yüksek |
| Genel toplam | `toplam ≠ matrah + kdv_tutari` | yüksek |
| Mükerrer | Aynı firmada aynı fatura no; ya da aynı firma + tarih + tutar farklı no ile | yüksek / orta |
| Kalem toplamı | Kalemlerin `miktar × birim_fiyat` toplamı ≠ matrah | orta |
| Vade / tarih | Vade fatura tarihinden önce, vade > 365 gün, ileri tarihli fatura, okunamayan tarih | orta / düşük |
| Olağan dışı tutar | Firma bazında **robust z-skoru** (medyan/MAD) > 3,5 | orta |

Olağan dışı tutar için ortalama/standart sapma yerine medyan/MAD kullanılır; böylece aykırı faturalar
kendi istatistiklerini şişirip gözden kaçmaz. Firmada 8'den az fatura varsa genel dağılım kullanılır.

## Kurulum

```bash
git clone https://github.com/preptyH/ai-fatura-denetci
cd ai-fatura-denetci
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## Kullanım

```bash
python ornek_uret.py        # (opsiyonel) sahte örnek veriyi yeniden üretir
streamlit run app.py        # http://localhost:8501
```

Soldaki menüden **Örnek veri** ya da **Dosya yükle** seçin. Bulgular tablo halinde gösterilir ve CSV olarak indirilebilir.

### Gemini açıklaması (opsiyonel)

```bash
# Windows PowerShell
$env:GEMINI_API_KEY = "anahtariniz"
# macOS/Linux
export GEMINI_API_KEY="anahtariniz"
```

Arayüzde "Gemini ile açıkla" kutusunu işaretleyin. Model `GEMINI_MODEL` ile değiştirilebilir
(varsayılan `gemini-2.5-flash`). Anahtar yoksa ya da istek hata verirse uygulama kural tabanlı özete düşer.
Gemini'ye bulgu tablosunun ilk 40 satırı gönderilir; gerçek veriyle kullanırken bunu göz önünde bulundurun.

## Dosya biçimi

**Faturalar (CSV/Excel)** — zorunlu kolonlar:
`fatura_no, firma, tarih, vade, matrah, kdv_orani, kdv_tutari, toplam` (tarihler `YYYY-AA-GG`).

**Kalemler (opsiyonel CSV):** `fatura_no, aciklama, miktar, birim_fiyat`

**PDF:** Metin tabanlı, `Fatura No:`, `Firma:`, `Tarih:`, `Vade:`, `Matrah:`, `KDV Orani:`, `KDV Tutari:`,
`Genel Toplam:` etiketlerini içeren faturalar okunur (bkz. `ornek_veri/pdf/`). Taranmış (görüntü) PDF desteklenmez.

## Örnek veri

`python ornek_uret.py` → 20 sahte firma, ~500 fatura, ~1200 kalem, 5 PDF.
40 faturaya bilerek hata eklenir; liste `ornek_veri/beklenen_hatalar.csv` içindedir.

## Testler

```bash
pytest -q
```

25 test: her kontrolün pozitif/negatif durumları, yuvarlama toleransı, PDF yaz-oku, LLM'siz ve LLM hata
durumunda çalışmaya devam etme, ve üretilen örnek verideki **tüm ekilmiş hataların yakalandığı** uçtan uca test.

## Sınırlar

- Kural tabanlı bir ön denetimdir, mali müşavir/denetçi incelemesinin yerini tutmaz.
- Rastgele veride z-skoru birkaç doğal yanlış pozitif üretebilir (500 faturada genellikle 0-3).
- KDV oranları Türkiye'deki güncel oranlara göre ayarlıdır (`denetci/checks.py` → `GECERLI_KDV`).

## Lisans

MIT
