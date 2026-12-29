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
        _rapikan(ax)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def simpan_dca(path: Path, saham: pd.Series, deposito: pd.Series, setoran: pd.Series, judul: str) -> None:
    fig, ax = plt.subplots(figsize=(10, 5), layout="constrained")
    ax.plot(saham.index, saham / 1e6, color=BIRU, lw=2, label="Saham")
    ax.plot(deposito.index, deposito / 1e6, color=ORANYE, lw=2, label="Deposito")
    ax.plot(setoran.index, setoran / 1e6, color=SEKUNDER, lw=1.5, ls="--", label="Total setoran")
    fig.suptitle(judul, x=0.01, ha="left", color=TINTA, fontsize=13, fontweight="bold")
    ax.set_title("Nilai tabungan (juta rupiah)", loc="left", color=SEKUNDER, fontsize=10)
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}".replace(",", ".")))
    ax.legend(frameon=False, loc="upper left", labelcolor=SEKUNDER)
    _rapikan(ax)
    ax.set_ylim(bottom=0)
    fig.savefig(path, dpi=160, facecolor="white")
    plt.close(fig)


def _rapikan(ax) -> None:
    ax.grid(axis="y", color=GARIS, lw=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(SUMBU)
    ax.tick_params(colors=SEKUNDER, length=0)
    ax.margins(x=0.01)
