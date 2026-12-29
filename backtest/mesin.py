"""Mesin simulasi: sinyal saat penutupan, eksekusi di pembukaan berikutnya."""

import math
from dataclasses import dataclass

import pandas as pd

LOT = 100


@dataclass(frozen=True)
class Biaya:
    beli: float = 0.0015  # komisi broker
    jual: float = 0.0025  # komisi + PPh final 0,1%
    slip_tick: int = 1  # fraksi harga yang merugikan di tiap transaksi
    pajak_dividen: float = 0.10


@dataclass
class Hasil:
    ekuitas: pd.Series
    dipegang: pd.Series
    transaksi: pd.DataFrame


def fraksi(harga: float) -> int:
    """Fraksi harga (tick) BEI."""
    for batas, tick in ((200, 1), (500, 2), (2000, 5), (5000, 10)):
        if harga < batas:
            return tick
    return 25


KOLOM = [
    "kode", "tgl_beli", "harga_beli", "tgl_jual", "harga_jual",
    "lembar", "dividen", "biaya", "laba", "laba_pct", "status",
]


def jalankan(
    df: pd.DataFrame,
    target: pd.Series,
    modal: float,
    biaya: Biaya = Biaya(),
    kode: str = "",
    mulai=None,
    akhir=None,
) -> Hasil:
    """Simulasikan satu saham, selalu memakai seluruh kas saat membeli.

    Indikator dihitung dari data lengkap, lalu simulasi dibatasi mulai..akhir,
    sehingga masa pemanasan indikator tidak memakan periode uji.
    """
    perintah = target.reindex(df.index).astype(bool).shift(1, fill_value=False).loc[mulai:akhir]
    df = df.loc[mulai:akhir]
    if df.empty:
        raise ValueError(f"{kode}: tidak ada data pada periode yang diminta")

    kas, lembar = float(modal), 0
    posisi: dict = {}
    ekuitas, dipegang, transaksi = [], [], []

    def tutup(tgl, harga, ongkos, status):
        modal_beli = posisi["lembar"] * posisi["harga_beli"]
        total_biaya = posisi["biaya"] + ongkos
        laba = posisi["lembar"] * harga - modal_beli + posisi["dividen"] - total_biaya
        transaksi.append({
            **posisi, "tgl_jual": tgl, "harga_jual": harga, "biaya": total_biaya,
            "laba": laba, "laba_pct": laba / (modal_beli + posisi["biaya"]), "status": status,
        })

    for bar, mau in zip(df.itertuples(), perintah):
        # Hak dividen dimiliki pemegang sebelum ex-date, jadi dihitung sebelum transaksi.
        if lembar and bar.dividend:
            bersih = lembar * bar.dividend * (1 - biaya.pajak_dividen)
            kas += bersih
            posisi["dividen"] += bersih

        # Tanpa volume (suspensi) tidak ada eksekusi; perintah dicoba lagi esoknya.
        if bar.volume > 0:
            slip = biaya.slip_tick * fraksi(bar.open)
            if mau and not lembar:
                harga = bar.open + slip
                n = math.floor(kas / (harga * (1 + biaya.beli) * LOT)) * LOT
                if n:
                    ongkos = n * harga * biaya.beli
                    kas -= n * harga + ongkos
                    lembar = n
                    posisi = {"kode": kode, "tgl_beli": bar.Index, "harga_beli": harga,
                              "lembar": n, "dividen": 0.0, "biaya": ongkos}
            elif lembar and not mau:
                harga = max(bar.open - slip, 1)
                ongkos = lembar * harga * biaya.jual
                kas += lembar * harga - ongkos
                tutup(bar.Index, harga, ongkos, "selesai")
                lembar = 0

        ekuitas.append(kas + lembar * bar.close)
        dipegang.append(lembar > 0)

    if lembar:
        tutup(df.index[-1], df["close"].iloc[-1], 0.0, "terbuka")

    return Hasil(
        pd.Series(ekuitas, index=df.index),
        pd.Series(dipegang, index=df.index),
        pd.DataFrame(transaksi, columns=KOLOM),
    )


def gabung(hasil: list[Hasil], modal_per_saham: float) -> Hasil:
    """Jumlahkan beberapa saham; tiap saham punya jatah modal sendiri."""
    ek = pd.concat([h.ekuitas for h in hasil], axis=1).ffill().fillna(modal_per_saham)
    pg = pd.concat([h.dipegang.astype(float) for h in hasil], axis=1).ffill().fillna(0.0)
    tr = [h.transaksi for h in hasil if len(h.transaksi)]
    return Hasil(
        ek.sum(axis=1),
        pg.mean(axis=1),
        pd.concat(tr, ignore_index=True) if tr else pd.DataFrame(columns=KOLOM),
    )
