"""Grafik ekuitas dan drawdown."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.ticker import FuncFormatter

from .metrik import drawdown

BIRU, ORANYE = "#257de0", "#f47230"
TINTA, SEKUNDER, GARIS, SUMBU = "#191919", "#666666", "#e7e7e7", "#c2c2c2"


def simpan(path: Path, seri: dict[str, pd.Series], modal: float, judul: str) -> None:
    fig, (atas, bawah) = plt.subplots(
        2, 1, figsize=(10, 6.5), sharex=True, height_ratios=[2.4, 1], layout="constrained"
    )
    for (nama, ek), warna in zip(seri.items(), (BIRU, ORANYE)):
        atas.plot(ek.index, ek / modal * 100, color=warna, lw=2, label=nama)
        bawah.plot(ek.index, drawdown(ek, modal) * 100, color=warna, lw=1.5)
    fig.suptitle(judul, x=0.01, ha="left", color=TINTA, fontsize=13, fontweight="bold")
    atas.set_title("Nilai portofolio (modal awal = 100)", loc="left", color=SEKUNDER, fontsize=10)
    bawah.set_title("Penurunan dari puncak", loc="left", color=SEKUNDER, fontsize=10)
    bawah.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.0f}%"))
    atas.legend(frameon=False, loc="upper left", labelcolor=SEKUNDER)
    for ax in (atas, bawah):
        ax.grid(axis="y", color=GARIS, lw=0.8)
        ax.set_axisbelow(True)
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(SUMBU)
        ax.tick_params(colors=SEKUNDER, length=0)
        ax.margins(x=0.01)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)
