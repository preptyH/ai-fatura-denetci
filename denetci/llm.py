"""Opsiyonel Gemini açıklaması. Anahtar, paket veya ağ yoksa kural tabanlı özete düşer."""
from __future__ import annotations

import os

import pandas as pd

MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def kural_ozeti(bulgular: pd.DataFrame) -> str:
    if bulgular.empty:
        return "Bulgu yok: incelenen faturalarda kural ihlali tespit edilmedi."
    sayim = bulgular.groupby("kontrol").size().sort_values(ascending=False)
    yuksek = int((bulgular["seviye"] == "yuksek").sum())
    satirlar = [f"- {k}: {n} bulgu" for k, n in sayim.items()]
    return f"Toplam {len(bulgular)} bulgu ({yuksek} yüksek öncelik).\n" + "\n".join(satirlar)


def acikla(bulgular: pd.DataFrame, max_satir: int = 40) -> tuple[str, str]:
    """(metin, kaynak) döner; kaynak 'gemini' veya 'kural'."""
    anahtar = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    if not anahtar or bulgular.empty:
        return kural_ozeti(bulgular), "kural"
    try:
        from google import genai

        istem = ("Bir mali denetçisin. Aşağıdaki otomatik fatura denetim bulgularını Türkçe, "
                 "kısa maddelerle yorumla: en riskli 5 konu, olası neden ve önerilen aksiyon.\n\n"
                 + bulgular.head(max_satir).to_csv(index=False))
        yanit = genai.Client(api_key=anahtar).models.generate_content(model=MODEL, contents=istem)
        return (yanit.text or kural_ozeti(bulgular)), "gemini"
    except Exception as e:  # LLM opsiyonel: hata olsa da uygulama çalışmaya devam eder
        return kural_ozeti(bulgular) + f"\n\n(Gemini kullanılamadı: {type(e).__name__})", "kural"
