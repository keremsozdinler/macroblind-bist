"""One-image LinkedIn summary of the final MacroBlind-BIST results (Turkish).

Reads results/preliminary/{summary.json, by_scenario.csv, s6_vs_beta.csv} and writes
results/linkedin/MacroBlind-BIST_ozet.png (1080x1350, LinkedIn portrait).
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

INK, MUTED, GRID = "#0f172a", "#64748b", "#e2e8f0"
BLUE, LIGHT, RED = "#2563eb", "#93c5fd", "#dc2626"
LABELS = {"S1": "Faiz\n+500bp", "S2": "Faiz\n−500bp", "S3": "Sabit\ntutma", "S4": "TÜFE\n+2pp",
          "S5": "TÜFE\n−2pp", "S6": "TL\n−%15", "S7": "Reel TL\ndeğerlenme"}


def tr(x: float, nd: int = 1) -> str:
    return f"{x:.{nd}f}".replace(".", ",").replace("-", "−")


def main() -> None:
    s = json.loads((PRE / "summary.json").read_text(encoding="utf-8"))
    sc = pd.read_csv(PRE / "by_scenario.csv")
    s6 = pd.read_csv(PRE / "s6_vs_beta.csv")
    reps, n_t = s["reps"], s["tickers"]
    n_cut = int((s6.d_target_pct < 0).sum())
    n_pos = int((s6.beta > 0).sum())
    lo, hi = s["explicit_minus_implicit_ci95"]
    plac = s["placebo_mean_abs"]["explicit"]

    fig = plt.figure(figsize=(7.2, 9.0), dpi=150, facecolor="white")
    t = fig.text
    t(0.06, 0.955, "Yapay zekâ analistler Türkiye'nin makro", fontsize=17, weight="bold", color=INK)
    t(0.06, 0.925, "şoklarını doğru okuyor mu?", fontsize=17, weight="bold", color=BLUE)
    t(0.06, 0.897, f"MacroBlind-BIST · {n_t} BIST hissesi · 7 makro şok + placebo · {reps} tekrar · "
      f"Gemini 3.5 Flash-Lite", fontsize=8.3, color=MUTED)

    # --- KPI tiles
    tiles = [
        (f"{n_cut}/{n_t}", "TL %15 değer kaybında hedef\nfiyatı DÜŞÜRDÜ — gerçekte\n"
         f"{n_pos}/{n_t} hisse yükseliyor", RED),
        (f"+{tr(s['explicit_minus_implicit'])} puan", "haber açıkça verilince tepki,\n"
         f"gizlenince olandan büyük\n(%95 GA {tr(lo)}–{tr(hi)})", BLUE),
        (f"%{tr(plac)}", "ekonomiyle ilgisiz habere\nbile ortalama hedef\nfiyat değişimi", MUTED),
    ]
    for i, (big, small, col) in enumerate(tiles):
        x = 0.06 + i * 0.30
        ax = fig.add_axes([x, 0.745, 0.28, 0.13])
        ax.set_axis_off()
        ax.add_patch(plt.Rectangle((0, 0), 1, 1, transform=ax.transAxes, color="#f8fafc", zorder=0))
        ax.add_patch(plt.Rectangle((0, 0), 0.025, 1, transform=ax.transAxes, color=col))
        ax.text(0.08, 0.72, big, fontsize=16, weight="bold", color=col, transform=ax.transAxes)
        ax.text(0.08, 0.10, small, fontsize=7.2, color=INK, transform=ax.transAxes, linespacing=1.35)

    # --- Panel 1: S6 vs beta
    t(0.06, 0.705, "1  TL şokunu ters okuyor", fontsize=11.5, weight="bold", color=INK)
    ax1 = fig.add_axes([0.11, 0.425, 0.83, 0.26])
    ax1.axhline(0, color=MUTED, lw=0.8)
    ax1.axvline(0, color=MUTED, lw=0.8)
    ax1.scatter(s6.beta, s6.d_target_pct, s=22, color=BLUE, zorder=3)
    for _, r in s6.iterrows():
        if abs(r.d_target_pct) > 28 or r.beta > 0.2 or r.beta < -0.12 or r.d_target_pct > 5:
            dy = -9 if r.ticker == "SAHOL" else 2
            ax1.annotate(r.ticker, (r.beta, r.d_target_pct), xytext=(3, dy),
                         textcoords="offset points", fontsize=6.3, color=INK)
    ax1.set_xlabel("Gerçek kur hassasiyeti β (2018–2025 event study)", fontsize=7.5, color=MUTED)
    ax1.set_ylabel("Model: hedef fiyat değişimi (%)", fontsize=7.5, color=MUTED)
    ax1.tick_params(labelsize=7, colors=MUTED)
    for sp in ("top", "right"):
        ax1.spines[sp].set_visible(False)
    ax1.text(0.99, 0.97, f"Spearman ρ = {tr(s['s6_spearman_model_vs_beta_fx'], 2)} "
             f"(p≈{tr(s['s6_spearman_p'], 2)})", transform=ax1.transAxes, ha="right", va="top",
             fontsize=7.5, color=INK)
    ax1.text(0.01, 0.04, "Sağ-alt bölge: gerçekte TL düşüşünden\nkazanan, modelde kaybeden hisseler",
             transform=ax1.transAxes, ha="left", fontsize=7, color=RED)

    # --- Panel 2: explicit vs implicit by scenario
    t(0.06, 0.345, "2  Haber gizlenince tepki azalıyor · 3  Placebo gürültüsü yüksek",
      fontsize=11.5, weight="bold", color=INK)
    ax2 = fig.add_axes([0.11, 0.105, 0.83, 0.215])
    sc = sc[sc.scenario.isin(LABELS)]
    x = range(len(sc))
    ax2.bar([i - 0.2 for i in x], sc.explicit, 0.4, color=BLUE, label="Açık haber")
    ax2.bar([i + 0.2 for i in x], sc.implicit, 0.4, color=LIGHT, label="10 nötr başlık arasına gizli")
    ax2.axhline(plac, color=RED, ls="--", lw=1, label=f"Placebo (%{tr(plac)})")
    ax2.set_xticks(list(x))
    ax2.set_xticklabels([LABELS[v] for v in sc.scenario], fontsize=7)
    ax2.set_ylabel("Ort. |hedef fiyat değişimi| (%)", fontsize=7.5, color=MUTED)
    ax2.tick_params(labelsize=7, colors=MUTED)
    ax2.yaxis.grid(True, color=GRID)
    ax2.set_axisbelow(True)
    for sp in ("top", "right"):
        ax2.spines[sp].set_visible(False)
    ax2.legend(fontsize=7, frameon=False, loc="upper left")

    t(0.06, 0.045, f"{s['pairs'] + 300:,} model cevabı".replace(",", ".") +
      " · Senaryolar kurgusal · Yatırım tavsiyesi değildir", fontsize=7, color=MUTED)
    t(0.06, 0.025, "Kod ve veri: github.com/keremsozdinler/macroblind-bist", fontsize=7, color=MUTED)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT, dpi=150, facecolor="white")
    print(OUT)


if __name__ == "__main__":
    main()
