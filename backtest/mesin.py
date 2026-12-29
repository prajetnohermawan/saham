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


@dataclass(frozen=True)
class Batas:
    """Jalan keluar paksa, dicek saat penutupan dan dieksekusi esok harinya."""

    stop_loss: float | None = None  # 0.10 = rugi 10% dari harga beli
    maks_hari: int | None = None  # hari bursa sejak pembelian

    def __post_init__(self):
        if self.stop_loss is not None and not 0 < self.stop_loss < 1:
            raise ValueError("stop loss harus di antara 0% dan 100%")
        if self.maks_hari is not None and self.maks_hari < 1:
            raise ValueError("batas hari harus minimal 1")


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
    "lembar", "dividen", "biaya", "laba", "laba_pct", "status", "alasan",
]


def jumlah_lembar(kas: float, harga: float, biaya: Biaya) -> int:
    """Lembar terbanyak (kelipatan lot) yang terbeli, termasuk komisi."""
    return math.floor(kas / (harga * (1 + biaya.beli) * LOT)) * LOT


def baris_transaksi(posisi: dict, tgl, harga: float, ongkos: float, status: str, alasan: str) -> dict:
    modal_beli = posisi["lembar"] * posisi["harga_beli"]
    total_biaya = posisi["biaya"] + ongkos
    laba = posisi["lembar"] * harga - modal_beli + posisi["dividen"] - total_biaya
    return {
        **posisi, "tgl_jual": tgl, "harga_jual": harga, "biaya": total_biaya, "laba": laba,
        "laba_pct": laba / (modal_beli + posisi["biaya"]), "status": status, "alasan": alasan,
    }


def jalankan(
    df: pd.DataFrame,
    target: pd.Series,
    modal: float,
    biaya: Biaya = Biaya(),
    batas: Batas = Batas(),
    kode: str = "",
    mulai=None,
    akhir=None,
) -> Hasil:
    """Simulasikan satu saham, selalu memakai seluruh kas saat membeli.

    Indikator dihitung dari data lengkap, lalu simulasi dibatasi mulai..akhir,
    sehingga masa pemanasan indikator tidak memakan periode uji.

    Setelah keluar paksa, saham baru dibeli lagi sesudah sinyal lama berakhir
    dan muncul sinyal baru.
    """
    perintah = target.reindex(df.index).astype(bool).shift(1, fill_value=False).loc[mulai:akhir]
    df = df.loc[mulai:akhir]
    if df.empty:
        raise ValueError(f"{kode}: tidak ada data pada periode yang diminta")

    kas, lembar = float(modal), 0
    posisi: dict = {}
    paksa = ""  # alasan keluar paksa yang menunggu eksekusi
    blokir = False  # sinyal yang sedang berjalan sudah dihentikan paksa
    hari = 0
    ekuitas, dipegang, transaksi = [], [], []

    for bar, mau in zip(df.itertuples(), perintah):
        if not mau:
            blokir = False

        # Hak dividen dimiliki pemegang sebelum ex-date, jadi dihitung sebelum transaksi.
        if lembar and bar.dividend:
            bersih = lembar * bar.dividend * (1 - biaya.pajak_dividen)
            kas += bersih
            posisi["dividen"] += bersih

        # Tanpa volume (suspensi) tidak ada eksekusi; perintah dicoba lagi esoknya.
        if bar.volume > 0:
            slip = biaya.slip_tick * fraksi(bar.open)
            if mau and not lembar and not blokir:
                harga = bar.open + slip
                n = jumlah_lembar(kas, harga, biaya)
                if n:
                    ongkos = n * harga * biaya.beli
                    kas -= n * harga + ongkos
                    lembar, hari = n, 0
                    posisi = {"kode": kode, "tgl_beli": bar.Index, "harga_beli": harga,
                              "lembar": n, "dividen": 0.0, "biaya": ongkos}
            elif lembar and (paksa or not mau):
                harga = max(bar.open - slip, 1)
                ongkos = lembar * harga * biaya.jual
                kas += lembar * harga - ongkos
                transaksi.append(
                    baris_transaksi(posisi, bar.Index, harga, ongkos, "selesai", paksa or "sinyal")
                )
                lembar, blokir, paksa = 0, mau, ""

        if lembar and not paksa:
            hari += 1
            nilai = bar.close + posisi["dividen"] / lembar
            if batas.stop_loss and nilai <= posisi["harga_beli"] * (1 - batas.stop_loss):
                paksa = "stop loss"
            elif batas.maks_hari and hari >= batas.maks_hari:
                paksa = "batas hari"

        ekuitas.append(kas + lembar * bar.close)
        dipegang.append(lembar > 0)

    if lembar:
        transaksi.append(
            baris_transaksi(posisi, df.index[-1], df["close"].iloc[-1], 0.0, "terbuka", "")
        )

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
