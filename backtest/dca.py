"""Simulasi menabung saham rutin tiap bulan (dollar-cost averaging)."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from .mesin import LOT, Biaya, fraksi


@dataclass
class HasilDCA:
    nilai: pd.Series  # saham + kas per hari
    setoran: pd.Series  # setoran per tanggal
    beli: pd.Series  # rupiah pembelian per saham, termasuk komisi
    lembar: pd.Series
    kas: float
    biaya: float


def siapkan(data: dict[str, pd.DataFrame]) -> dict[str, pd.DataFrame]:
    """Susun semua saham pada satu kalender; hari tanpa data berarti tanpa transaksi."""
    def kolom(k):
        return pd.DataFrame({n: df[k] for n, df in data.items()}).sort_index()

    return {"open": kolom("open"), "close": kolom("close").ffill(),
            "volume": kolom("volume").fillna(0.0), "dividend": kolom("dividend").fillna(0.0)}


def hari_setor(kalender: pd.DatetimeIndex) -> pd.DatetimeIndex:
    """Hari bursa pertama di tiap bulan."""
    return kalender[~kalender.to_period("M").duplicated()]


def jalankan(panel: dict[str, pd.DataFrame], setoran: float, biaya: Biaya = Biaya(),
             mulai=None, akhir=None) -> HasilDCA:
    """Setor lalu beli di pembukaan hari bursa pertama tiap bulan, tanpa menjual.

    Lot dibeli satu per satu untuk saham dengan total pembelian terkecil. Jika kas
    belum cukup untuk saham itu, sisanya ditabung, bukan dialihkan ke saham lain.
    """
    if setoran <= 0:
        raise ValueError("setoran harus lebih dari 0")
    p = {k: v.loc[mulai:akhir] for k, v in panel.items()}
    kalender = p["close"].index
    if kalender.empty:
        raise ValueError("tidak ada data pada periode yang diminta")
    buka, tutup, volume, dividen = (p[k].to_numpy() for k in ("open", "close", "volume", "dividend"))
    setor = set(hari_setor(kalender))
    n = tutup.shape[1]
    kas = total_biaya = 0.0
    lembar, beli = np.zeros(n), np.zeros(n)
    nilai = []

    for i, t in enumerate(kalender):
        kas += float(lembar @ dividen[i]) * (1 - biaya.pajak_dividen)
        if t in setor:
            kas += setoran
            bisa = np.flatnonzero(volume[i] > 0)
            harga = {j: buka[i, j] + biaya.slip_tick * fraksi(buka[i, j]) for j in bisa}
            while len(bisa):
                j = bisa[np.argmin(beli[bisa])]
                ongkos = harga[j] * LOT * biaya.beli
                total = harga[j] * LOT + ongkos
                if total > kas:
                    break
                kas -= total
                beli[j] += total
                lembar[j] += LOT
                total_biaya += ongkos
        nilai.append(kas + float(lembar @ np.nan_to_num(tutup[i])))

    kode = p["close"].columns
    return HasilDCA(
        pd.Series(nilai, index=kalender),
        pd.Series(float(setoran), index=hari_setor(kalender)),
        pd.Series(beli, index=kode), pd.Series(lembar, index=kode), kas, total_biaya,
    )


def deposito(setoran: pd.Series, kalender: pd.DatetimeIndex, bunga: float, pajak: float = 0.20) -> pd.Series:
    """Nilai setoran yang sama di deposito; bunga bersih digulung harian."""
    harian = (1 + bunga * (1 - pajak)) ** (1 / 365.25)
    hari = np.asarray((kalender - kalender[0]).days, dtype=float)
    faktor = harian ** hari
    masuk = setoran.reindex(kalender).fillna(0.0).to_numpy()
    return pd.Series(np.cumsum(masuk / faktor) * faktor, index=kalender)


def irr(setoran: pd.Series, akhir: pd.Timestamp, nilai: float) -> float:
    """Imbal hasil tahunan yang memperhitungkan tanggal tiap setoran."""
    tahun = np.asarray((akhir - setoran.index).days, dtype=float) / 365.25
    if tahun.max() <= 0:
        return float("nan")
    bawah, atas = -0.999, 10.0
    for _ in range(100):
        r = (bawah + atas) / 2
        if (setoran.to_numpy() * (1 + r) ** tahun).sum() > nilai:
            atas = r
        else:
            bawah = r
    return (bawah + atas) / 2


def bergulir(panel, setoran: float, tahun: int, bunga: float, biaya: Biaya = Biaya(),
             mulai=None, akhir=None) -> pd.DataFrame:
    """Ulangi simulasi `tahun` tahun untuk tiap bulan mulai yang mungkin."""
    kalender = panel["close"].loc[mulai:akhir].index
    baris = []
    for t in hari_setor(kalender):
        selesai = t + pd.DateOffset(years=tahun) - pd.Timedelta(days=1)
        if selesai > kalender[-1]:
            break
        h = jalankan(panel, setoran, biaya, t, selesai)
        d = deposito(h.setoran, h.nilai.index, bunga)
        baris.append({"mulai": t, "irr": irr(h.setoran, h.nilai.index[-1], h.nilai.iloc[-1]),
                      "untung": h.nilai.iloc[-1] / h.setoran.sum() - 1,
                      "menang": h.nilai.iloc[-1] > d.iloc[-1]})
    return pd.DataFrame(baris, columns=["mulai", "irr", "untung", "menang"])
