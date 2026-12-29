"""Strategi: menerima data harga, mengembalikan posisi target per hari.

True = ingin memegang saham, False = ingin kas. Nilai hari t hanya boleh
memakai data sampai penutupan hari t; mesin mengeksekusinya esok hari.
"""

import pandas as pd


def beli_tahan(df: pd.DataFrame) -> pd.Series:
    return pd.Series(True, index=df.index)


def sma(df: pd.DataFrame, cepat: int = 20, lambat: int = 100) -> pd.Series:
    """Pegang selama rata-rata cepat di atas rata-rata lambat."""
    if cepat >= lambat:
        raise ValueError("sma: `cepat` harus lebih kecil dari `lambat`")
    c = df["close"]
    return c.rolling(cepat).mean() > c.rolling(lambat).mean()


def breakout(df: pd.DataFrame, masuk: int = 55, keluar: int = 20) -> pd.Series:
    """Beli saat menembus tertinggi N hari, jual saat menembus terendah M hari."""
    beli = df["close"] > df["high"].rolling(masuk).max().shift(1)
    jual = df["close"] < df["low"].rolling(keluar).min().shift(1)
    return _tahan(beli, jual)


def rsi(df: pd.DataFrame, periode: int = 14, bawah: float = 30, atas: float = 55) -> pd.Series:
    """Beli saat RSI (Wilder) jenuh jual, jual setelah pulih."""
    nilai = _nilai_rsi(df["close"], periode)
    return _tahan(nilai < bawah, nilai > atas)


def rsi_tren(
    df: pd.DataFrame, periode: int = 14, bawah: float = 35, atas: float = 65, tren: int = 200
) -> pd.Series:
    """Seperti `rsi`, tetapi hanya membeli saat harga di atas rata-rata `tren` hari.

    Filter hanya menyaring pembelian; posisi yang sudah ada tetap dijual lewat RSI.
    """
    nilai = _nilai_rsi(df["close"], periode)
    naik = df["close"] > df["close"].rolling(tren).mean()
    return _tahan((nilai < bawah) & naik, nilai > atas)


def _nilai_rsi(harga: pd.Series, periode: int) -> pd.Series:
    d = harga.diff()
    opsi = dict(alpha=1 / periode, min_periods=periode, adjust=False)
    naik = d.clip(lower=0).ewm(**opsi).mean()
    turun = (-d.clip(upper=0)).ewm(**opsi).mean()
    return 100 * naik / (naik + turun)


def _tahan(beli: pd.Series, jual: pd.Series) -> pd.Series:
    posisi = pd.Series(float("nan"), index=beli.index)
    posisi[beli] = 1.0
    posisi[jual] = 0.0
    return posisi.ffill().fillna(0.0) == 1.0


STRATEGI = {"sma": sma, "breakout": breakout, "rsi": rsi, "rsi_tren": rsi_tren}
