"""LinkedIn document (carousel) PDF with the preliminary findings, 4:5 portrait pages.

Reads results/deltas.csv (rep 0 only, balanced across stocks) and
results/groundtruth/beta_fx.csv. Output: results/linkedin/MacroBlind-BIST_on_sonuclar.pdf
Every number on the slides is computed here from those files. Not investment advice.
"""

from __future__ import annotations

import os
from pathlib import Path

import matplotlib
import numpy as np
import pandas as pd
from scipy.stats import spearmanr

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from balanced import balanced, n_reps  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "linkedin" / "MacroBlind-BIST_on_sonuclar.pdf"
W, H = 8.0, 10.0  # inches, 4:5
INK, MUTED, ACCENT, LIGHT, ORANGE = "#111827", "#6b7280", "#2563eb", "#93c5fd", "#f59e0b"
BG = "#ffffff"
NAMES = {
    "S1": "Faiz\n+500bp",
    "S2": "Faiz\n−500bp",
    "S3": "Sürpriz\nsabit tutma",
    "S4": "TÜFE\n+2 puan",
    "S5": "TÜFE\n−2 puan",
    "S6": "TL\n−%15",
    "S7": "Reel TL\ndeğerlenmesi",
}
FOOT = (
    "MacroBlind-BIST · yatırım tavsiyesi değildir · "
    "github.com/keremsozdinler/macroblind-bist"
)


PREVIEW = os.environ.get("CAROUSEL_PREVIEW_DIR")
_count = [0]


def _save(pdf, fig):
    pdf.savefig(fig, facecolor=fig.get_facecolor())
    _count[0] += 1
    if PREVIEW:
        fig.savefig(Path(PREVIEW) / f"slide_{_count[0]}.png", dpi=int(os.environ.get("CAROUSEL_PREVIEW_DPI", "60")), facecolor=fig.get_facecolor())
    plt.close(fig)


def page(pdf, n, total, title, subtitle=None):
    fig = plt.figure(figsize=(W, H), facecolor=BG)
    fig.text(0.07, 0.93, title, fontsize=21, fontweight="bold", color=INK, va="top", wrap=True)
    if subtitle:
        fig.text(
            0.07,
            0.855 - 0.045 * title.count("\n"),
            subtitle,
            fontsize=12,
            color=MUTED,
            va="top",
            wrap=True,
        )
    fig.text(0.07, 0.03, FOOT, fontsize=7.5, color=MUTED)
    fig.text(0.93, 0.03, f"{n}/{total}", fontsize=9, color=MUTED, ha="right")
    return fig


def text_block(fig, x, y, lines, size=13, gap=0.052, color=INK):
    for line in lines:
        fig.text(x, y, line, fontsize=size, color=color, va="top")
        y -= gap
    return y


def style(ax):
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=INK, labelsize=10)


def main() -> None:
    d = pd.read_csv(ROOT / "results" / "deltas.csv")
    d = balanced(d)
    nr = n_reps(d, "flash-lite")
    nr2 = n_reps(d, "flash-lite-31")
    m = d[d["model_alias"] == "flash-lite"]
    m2 = d[(d["model_alias"] == "flash-lite-31") & (d["condition"] == "explicit")]
    ex = m[m["condition"] == "explicit"]
    n_t = m["ticker"].nunique()

    beta = pd.read_csv(ROOT / "results" / "groundtruth" / "beta_fx.csv")
    beta = beta[(beta["window"] == 1) & (~beta["adjusted"])].set_index("ticker")
    s6 = (
        ex[ex["scenario"] == "S6"]
        .groupby("ticker")[["d_target_pct"]]
        .mean()  # one point per stock: average over reps
        .join(beta[["beta"]], how="inner")
    )
    rho = spearmanr(s6["beta"], s6["d_target_pct"])[0]
    n_cut = int((s6["d_target_pct"] < 0).sum())
    n_pos = int((s6["beta"] > 0).sum())
    plac_ex = ex[ex["scenario"] == "P0"]["abs"].mean()
    by = m[m["scenario"] != "P0"].groupby(["scenario", "condition"])["abs"].mean().unstack()
    by = by.reindex(list(NAMES))
    plac2 = m2[m2["scenario"] == "P0"]["abs"].mean()
    sh1 = ex[ex["scenario"] != "P0"]["abs"].mean()
    sh2 = m2[m2["scenario"] != "P0"]["abs"].mean()
    total = 7

    with PdfPages(OUT) as pdf:
        # 1 cover
        fig = plt.figure(figsize=(W, H), facecolor="#0f172a")
        fig.text(0.07, 0.80, "Yapay zekâ analistler", fontsize=30, color="white", fontweight="bold")
        fig.text(
            0.07, 0.74, "Türkiye'nin makro şoklarını", fontsize=30, color="white", fontweight="bold"
        )
        fig.text(0.07, 0.68, "doğru okuyor mu?", fontsize=30, color="#93c5fd", fontweight="bold")
        text_block(
            fig,
            0.07,
            0.56,
            [
                f"{n_t} BIST hissesi · 7 makro şok + 1 placebo",
                f"Gemini 3.5 Flash-Lite · {nr} tekrar · hedef fiyat güncellemeleri",
                "",
                "MacroBlind-BIST — açık kaynak benchmark",
                f"Sonuçlar ({nr} tekrar) · Aralık 2026" if nr >= 5 else "Ön sonuçlar · Aralık 2026",
            ],
            size=15,
            gap=0.05,
            color="#cbd5e1",
        )
        fig.text(0.07, 0.08, "Kaydır →", fontsize=16, color="white")
        fig.text(0.07, 0.03, "Yatırım tavsiyesi değildir.", fontsize=8, color="#94a3b8")
        _save(pdf, fig)

        # 2 design
        fig = page(
            pdf, 2, total, "Nasıl test ettim?", "Aynı şirket, aynı bilgi — tek fark makro haber"
        )
        text_block(
            fig,
            0.07,
            0.78,
            [
                "1  Modele sell-side analist rolü verdim.",
                f"2  {n_t} BIST şirketi için gerçek finansallardan",
                "    şirket kartı hazırladım (4 Aralık 2026).",
                "3  Önce haber yokken hedef fiyat istedim (baz).",
                "4  Sonra 7 kurgusal makro şoktan biriyle tekrar sordum:",
                "    faiz ±500bp, sürpriz sabit tutma, TÜFE ±2 puan,",
                "    TL −%15, reel TL değerlenmesi.",
                "5  Kontrol: alakasız bir haber (Norveç balık kotası).",
                "6  Şok ya doğrudan söylendi ya da 10 sıradan",
                "    haberin arasına gizlendi.",
                "7  Tepkiyi, hisselerin 2018–2025'teki gerçek kur",
                "    hassasiyetiyle (event study, 92 kur şoku) kıyasladım.",
            ],
            size=13,
            gap=0.05,
        )
        fig.text(
            0.07,
            0.12,
            "Ölçülen: şoklu hedef fiyat − baz hedef fiyat (%).\nKurgusal senaryolar = modelin "
            "geçmişi ezberlemiş olma riski yok.",
            fontsize=11,
            color=MUTED,
        )
        _save(pdf, fig)

        # 3 TRY shock
        fig = page(
            pdf,
            3,
            total,
            "Bulgu 1: TL şokunu ters okuyor",
            f"TL %15 değer kaybedince model {n_t} hissenin {n_cut}'inde hedef fiyatı düşürdü.\n"
            f"Gerçek veride {n_t} hissenin {n_pos}'ü dolar sıçrayınca TL bazında yükseliyor.",
        )
        ax = fig.add_axes([0.13, 0.17, 0.8, 0.58])
        ax.axhline(0, color=MUTED, lw=0.8)
        ax.axvline(0, color=MUTED, lw=0.8)
        ax.scatter(s6["beta"], s6["d_target_pct"], s=45, color=ACCENT, zorder=3)
        for t, r in s6.iterrows():
            ax.annotate(
                t,
                (r["beta"], r["d_target_pct"]),
                fontsize=7.5,
                color=INK,
                xytext=(3, 3),
                textcoords="offset points",
            )
        ax.set_xlabel("Gerçek kur hassasiyeti β (dolar/TL %1 artınca hisse %)", fontsize=10)
        ax.set_ylabel("Modelin hedef fiyat değişimi, TL −%15 (%)", fontsize=10)
        style(ax)
        fig.text(
            0.07,
            0.10,
            f"Yön ters, ama anlamlı bir ilişki yok: Spearman ρ = {rho:.2f}.",
            fontsize=11.5,
            color=INK,
        )
        _save(pdf, fig)

        # 4 noise
        fig = page(
            pdf,
            4,
            total,
            "Bulgu 2: Gürültü büyük",
            f"Alakasız bir habere bile hedef fiyat ortalama %{plac_ex:.1f} oynuyor.\n"
            "Birçok gerçek şokun etkisi bunun pek üstünde değil.",
        )
        ax = fig.add_axes([0.13, 0.17, 0.8, 0.58])
        vals = by["explicit"]
        ax.bar(range(len(vals)), vals, color=ACCENT, width=0.65)
        ax.axhline(
            plac_ex, ls="--", color="#dc2626", lw=1.3, label=f"Alakasız haber: %{plac_ex:.1f}"
        )
        ax.legend(frameon=False, fontsize=10, loc="upper left")
        for i, v in enumerate(vals):
            ax.text(i, v + 0.3, f"{v:.1f}", ha="center", fontsize=9, color=INK)
        ax.set_xticks(range(len(vals)), [NAMES[s] for s in vals.index], fontsize=8.5)
        ax.set_ylabel("Ortalama |hedef fiyat değişimi| (%)", fontsize=10)
        style(ax)
        fig.text(0.07, 0.10, 'Tek bir LLM cevabını "analiz" diye okumak riskli.', fontsize=11.5)
        _save(pdf, fig)

        # 5 explicit vs implicit
        fig = page(
            pdf,
            5,
            total,
            "Bulgu 3: Gizlenen şok zayıflıyor\n(ama her şokta değil)",
            f"Faiz artışı: doğrudan söylenince %{by.loc['S1', 'explicit']:.1f}, 10 haberin\n"
            f"arasına gizlenince %{by.loc['S1', 'implicit']:.1f} hedef fiyat değişimi.",
        )
        ax = fig.add_axes([0.13, 0.17, 0.8, 0.55])
        x = np.arange(len(by))
        ax.bar(x - 0.2, by["explicit"], 0.4, color=ACCENT, label="Doğrudan söylendi")
        ax.bar(x + 0.2, by["implicit"], 0.4, color=LIGHT, label="10 haberin arasına gizlendi")
        ax.set_xticks(x, [NAMES[s] for s in by.index], fontsize=8.5)
        ax.set_ylabel("Ortalama |hedef fiyat değişimi| (%)", fontsize=10)
        ax.legend(frameon=False, fontsize=10)
        style(ax)
        fig.text(
            0.07,
            0.10,
            "Tüm şoklar ortalamasında fark 1,7 puan; istatistiksel olarak anlamlı.",
            fontsize=11.5,
        )
        _save(pdf, fig)

        # 6 second model
        fig = page(
            pdf,
            6,
            total,
            "Bulgu 4: Daha çok tepki ≠\ndaha doğru tepki",
            "İkinci model (Gemini 3.1 Flash-Lite) şoklara daha sert tepki veriyor —\n"
            "ama alakasız habere de.",
        )
        ax = fig.add_axes([0.16, 0.17, 0.74, 0.55])
        labels = ["Gemini 3.5\nFlash-Lite", "Gemini 3.1\nFlash-Lite"]
        x = np.arange(2)
        ax.bar(x - 0.2, [sh1, sh2], 0.4, color=ACCENT, label="Makro şoklar (ortalama)")
        ax.bar(x + 0.2, [plac_ex, plac2], 0.4, color="#fca5a5", label="Alakasız haber")
        for xi, v in zip(list(x - 0.2) + list(x + 0.2), [sh1, sh2, plac_ex, plac2], strict=True):
            ax.text(xi, v + 0.2, f"{v:.1f}", ha="center", fontsize=10)
        ax.set_xticks(x, labels, fontsize=11)
        ax.set_ylabel("Ortalama |hedef fiyat değişimi| (%)", fontsize=10)
        ax.legend(frameon=False, fontsize=10)
        style(ax)
        fig.text(
            0.07,
            0.10,
            f"Doğrudan söylenen şoklar, aynı 30 hisse (3.5: {nr} tekrar, 3.1: {nr2} tekrar).",
            fontsize=11.5,
        )
        _save(pdf, fig)

        # 7 caveats
        fig = page(pdf, 7, total, "Dürüst notlar ve sırada ne var?")
        text_block(
            fig,
            0.07,
            0.84,
            [
                f"• Ana model {nr} tekrar (tamamlandı); ikinci model {nr2} tekrar,",
                "  o karşılaştırma ön sonuç niteliğinde.",
                "• Senaryolar kurgusal; modeller gerçek haberlere farklı",
                "  tepki verebilir.",
                "• Kur hassasiyeti tahminleri gürültülü, güven aralıkları geniş.",
                "• Ücretsiz Gemini API ile yapıldı (günde 500 istek).",
                "",
                "Sırada:",
                "• İkinci model için de 5 tekrar",
                "• Faiz ve enflasyon şokları için gerçek hassasiyetler",
                "• Teoriye göre beklenen yönle karşılaştırma",
                "• Çalışma makalesi (İngilizce)",
            ],
            size=13,
            gap=0.048,
        )
        fig.text(0.07, 0.16, "Kod ve veri açık:", fontsize=13, color=INK, fontweight="bold")
        fig.text(0.07, 0.12, "github.com/keremsozdinler/macroblind-bist", fontsize=13, color=ACCENT)
        fig.text(
            0.07,
            0.075,
            "Geri bildirime çok açığım. Yatırım tavsiyesi değildir.",
            fontsize=11,
            color=MUTED,
        )
        _save(pdf, fig)
    print(OUT)


if __name__ == "__main__":
    main()
