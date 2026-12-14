"""One-image LinkedIn summary of the final MacroBlind-BIST results (1080x1350 PNG).

Reads results/preliminary/{summary.json, s6_vs_beta.csv} written by
scripts/preliminary_analysis.py. Output: results/linkedin/MacroBlind-BIST_ozet.png
"""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PRE = ROOT / "results" / "preliminary"
OUT = ROOT / "results" / "linkedin" / "MacroBlind-BIST_ozet.png"

INK, MUTED, ACCENT, LIGHT, RED = "#111827", "#6b7280", "#2563eb", "#dbeafe", "#dc2626"
NAVY = "#0f172a"


def tr(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}".replace(".", ",")


def main() -> None:
    s = json.loads((PRE / "summary.json").read_text(encoding="utf-8"))
    s6 = pd.read_csv(PRE / "s6_vs_beta.csv")
    n_t = len(s6)
    n_cut = int((s6["d_target_pct"] < 0).sum())
    n_pos = int((s6["beta"] > 0).sum())
    gap = s["explicit_minus_implicit"]
    lo, hi = s["explicit_minus_implicit_ci95"]
    plac = s["placebo_mean_abs"]["explicit"]
    rho = s["s6_spearman_model_vs_beta_fx"]
    n_answers = 2700

    fig = plt.figure(figsize=(8, 10), dpi=135, facecolor="white")

    # header band
    fig.patches.append(plt.Rectangle((0, 0.835), 1, 0.165, transform=fig.transFigure,
                                     color=NAVY, zorder=0))
    fig.text(0.06, 0.955, "Yapay zekâ analistler Türkiye'nin makro şoklarını",
             fontsize=18, fontweight="bold", color="white", va="top")
    fig.text(0.06, 0.912, "doğru okuyor mu?", fontsize=18, fontweight="bold",
             color="#93c5fd", va="top")
    fig.text(0.06, 0.866,
             f"MacroBlind-BIST · Gemini 3.5 Flash-Lite · {n_t} BIST hissesi · "
             f"7 şok + placebo · 5 tekrar · {n_answers:,} cevap".replace(",", "."),
             fontsize=10.5, color="#cbd5e1", va="top")

    # three stat cards
    cards = [
        (f"{n_cut}/{n_t}", "TL %15 değer kaybedince\nhedef fiyatı düşürdü",
         f"Gerçekte {n_pos}/{n_t} hisse kur\nşokunda TL bazında yükseliyor", RED),
        (f"%{tr(plac)}", "alakasız habere (placebo)\nortalama hedef fiyat tepkisi",
         "Tepkinin önemli kısmı\nmodelin kendi gürültüsü", INK),
        (f"−{tr(gap)} puan", "haber 10 başlık arasına\ngizlenince tepki azalıyor",
         f"%95 GA: {tr(lo)}–{tr(hi)} puan\n(istatistiksel olarak anlamlı)", ACCENT),
    ]
    x0, w, gapx = 0.06, 0.28, 0.02
    for i, (big, lab, sub, col) in enumerate(cards):
        x = x0 + i * (w + gapx)
        fig.patches.append(plt.Rectangle((x, 0.62), w, 0.19, transform=fig.transFigure,
                                         facecolor="#f8fafc", edgecolor="#e5e7eb", zorder=0))
        fig.text(x + 0.02, 0.795, big, fontsize=23, fontweight="bold", color=col, va="top")
        fig.text(x + 0.02, 0.735, lab, fontsize=9.5, color=INK, va="top", linespacing=1.3)
        fig.text(x + 0.02, 0.675, sub, fontsize=8.3, color=MUTED, va="top", linespacing=1.3)

    # scatter: model reaction vs real FX beta
    ax = fig.add_axes([0.13, 0.13, 0.81, 0.42])
    ax.axhline(0, color="#9ca3af", lw=0.8)
    ax.axvline(0, color="#9ca3af", lw=0.8)
    ax.axvspan(0, s6["beta"].max() * 1.1, ymin=0, ymax=1, color=LIGHT, alpha=0.35, lw=0)
    ax.scatter(s6["beta"], s6["d_target_pct"], s=38, color=ACCENT, zorder=3)
    for _, r in s6.iterrows():
        ax.annotate(r["ticker"], (r["beta"], r["d_target_pct"]), xytext=(4, 3),
                    textcoords="offset points", fontsize=7, color=INK)
    ax.set_xlim(s6["beta"].min() - 0.02, s6["beta"].max() + 0.03)
    ax.set_xlabel("Gerçek kur hassasiyeti β (2018–2025, 92 kur şoku)", fontsize=9.5)
    ax.set_ylabel("Modelin hedef fiyat değişimi, TL −%15 (%)", fontsize=9.5)
    ax.tick_params(labelsize=8.5)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    fig.text(0.06, 0.585, "TL şokunu ters okuyor", fontsize=14, fontweight="bold",
             color=INK, va="top")
    ax.text(0.99, 0.97, "Mavi alan: kur sıçrayınca\ngerçekte yükselen hisseler",
            transform=ax.transAxes, ha="right", va="top", fontsize=8, color=ACCENT)
    fig.text(0.06, 0.068,
             f"Model tepkisi ile gerçek hassasiyet arasında anlamlı ilişki yok "
             f"(Spearman ρ = {tr(rho, 2).replace('-', '−')}). Senaryolar kurgusal.",
             fontsize=9, color=INK, va="top")
    fig.text(0.06, 0.035,
             "Kod ve veri: github.com/keremsozdinler/macroblind-bist · Yatırım tavsiyesi değildir.",
             fontsize=8.5, color=MUTED, va="top")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=135, facecolor="white")
    print(OUT)


if __name__ == "__main__":
    main()
