"""Mengunduh dan membaca data harga harian.

Format CSV: date,open,high,low,close,volume[,dividend]
Harga harus sudah disesuaikan untuk stock split, tetapi TIDAK untuk dividen;
dividen dicatat per lembar di kolom `dividend` pada tanggal ex-date.
"""

import json
import sys
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd

HARGA = ["open", "high", "low", "close"]


def validasi(df: pd.DataFrame, nama: str) -> pd.DataFrame:
    kurang = [k for k in [*HARGA, "volume"] if k not in df.columns]
    if kurang:
        raise ValueError(f"{nama}: kolom tidak ada: {', '.join(kurang)}")
    if "dividend" not in df.columns:
        df = df.assign(dividend=0.0)
    df = df[[*HARGA, "volume", "dividend"]].astype(float)
    df["dividend"] = df["dividend"].fillna(0.0)
    if df.empty:
        raise ValueError(f"{nama}: data kosong")
    if df.index.has_duplicates:
        raise ValueError(f"{nama}: ada tanggal ganda")
    df = df.sort_index()
    buruk = (
        df[HARGA].isna().any(axis=1)
        | (df[HARGA] <= 0).any(axis=1)
        | (df["high"] < df["low"])
    )
    if buruk.any():
        raise ValueError(f"{nama}: harga tidak valid pada {df.index[buruk][0].date()}")
    return df


def baca_csv(path: Path) -> pd.DataFrame:
    df = pd.read_csv(path)
    df.columns = [k.strip().lower() for k in df.columns]
    if "date" not in df.columns:
        raise ValueError(f"{path}: kolom tidak ada: date")
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    return validasi(df.set_index("date"), str(path))


def urai_yahoo(isi: dict, nama: str) -> pd.DataFrame:
    hasil = isi["chart"]["result"][0]
    zona = hasil["meta"]["exchangeTimezoneName"]

    def tanggal(detik):
        return pd.to_datetime(detik, unit="s", utc=True).tz_convert(zona).tz_localize(None).normalize()

    df = pd.DataFrame(
        hasil["indicators"]["quote"][0], index=tanggal(np.array(hasil["timestamp"]))
    )
    df.index.name = "date"
    # Sesi tanpa data, dan baris live hari ini yang kadang dikirim dua kali.
    df = df.dropna(subset=HARGA)
    df = df[~df.index.duplicated(keep="last")]
    rusak = (df[HARGA] <= 0).any(axis=1) | (df["high"] < df["low"])
    if rusak.any():
        contoh = ", ".join(str(t.date()) for t in df.index[rusak][:5])
        print(f"{nama}: {rusak.sum()} baris rusak dari Yahoo dibuang ({contoh})", file=sys.stderr)
        df = df[~rusak]
    # Hari libur diisi Yahoo dengan volume 0 dan harga datar; bukan sesi bursa.
    df = df[~((df["volume"] == 0) & (df["high"] == df["low"]))]
    df["dividend"] = 0.0
    for d in hasil.get("events", {}).get("dividends", {}).values():
        # Jika ex-date tidak ada di data, bukukan pada hari bursa berikutnya.
        i = df.index.searchsorted(tanggal(d["date"]))
        if i < len(df):
            df.iloc[i, df.columns.get_loc("dividend")] += d["amount"]
    return validasi(df, nama)


def unduh(kode: str, folder: Path) -> Path:
    """Unduh seluruh riwayat harian satu saham BEI dari Yahoo Finance."""
    url = (
        f"https://query1.finance.yahoo.com/v8/finance/chart/{kode}.JK"
        "?period1=0&period2=9999999999&interval=1d&events=div%2Csplit"
    )
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        df = urai_yahoo(json.load(r), kode)
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{kode}.csv"
    df.to_csv(path, date_format="%Y-%m-%d")
    return path
