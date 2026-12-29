"""Ukuran kinerja."""

import math

import pandas as pd

from .mesin import Hasil

HARI_BURSA = 242


def drawdown(ekuitas: pd.Series, modal: float) -> pd.Series:
    return ekuitas / ekuitas.cummax().clip(lower=modal) - 1


def hitung(h: Hasil, modal: float, bunga: float = 0.05) -> dict:
    ek = h.ekuitas
    # Hari pertama dihitung terhadap modal awal.
    harian = ek / ek.shift(1, fill_value=modal) - 1
    tahun = max((ek.index[-1] - ek.index[0]).days, 1) / 365.25
    vol = harian.std() * math.sqrt(HARI_BURSA)
    lebih = harian.mean() * HARI_BURSA - bunga
    selesai = h.transaksi[h.transaksi["status"] == "selesai"]
    laba = selesai["laba"].astype(float)
    rugi = -laba[laba < 0].sum()
    return {
        "Nilai akhir": ek.iloc[-1],
        "Imbal hasil total": ek.iloc[-1] / modal - 1,
        "CAGR": (ek.iloc[-1] / modal) ** (1 / tahun) - 1,
        "Volatilitas": vol,
        "Sharpe": lebih / vol if vol > 0 else float("nan"),
        "Drawdown maks": drawdown(ek, modal).min(),
        "Waktu di pasar": h.dipegang.mean(),
        "Transaksi selesai": len(selesai),
        "Rasio menang": (laba > 0).mean() if len(laba) else float("nan"),
        "Profit factor": laba[laba > 0].sum() / rugi if rugi > 0 else float("nan"),
        "Total biaya": h.transaksi["biaya"].astype(float).sum(),
    }
