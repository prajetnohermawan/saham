"""Antarmuka baris perintah: python -m backtest {unduh,uji,momentum}."""

import argparse
import math
import sys
from pathlib import Path

import pandas as pd

from . import momentum
from .data import baca_csv, unduh
from .grafik import simpan
from .mesin import Batas, Biaya, gabung, jalankan
from .metrik import hitung
from .strategi import STRATEGI, beli_tahan

BULAT = {"Nilai akhir", "Total biaya", "Transaksi selesai"}
RASIO = {"Sharpe", "Profit factor"}


def tulis(nama: str, nilai: float) -> str:
    if isinstance(nilai, float) and math.isnan(nilai):
        return "-"
    if nama in BULAT:
        return f"{nilai:,.0f}".replace(",", ".")
    return (f"{nilai:.2f}" if nama in RASIO else f"{nilai * 100:.1f}%").replace(".", ",")


def parameter(teks: list[str]) -> dict:
    hasil = {}
    for t in teks:
        k, pisah, v = t.partition("=")
        if not pisah:
            raise ValueError(f"parameter harus berbentuk nama=angka, bukan {t!r}")
        hasil[k] = float(v) if "." in v else int(v)
    return hasil


def baca(a) -> dict[str, pd.DataFrame]:
    data = {}
    for k in dict.fromkeys(k.upper() for k in a.kode):
        path = a.data / f"{k}.csv"
        if not path.exists():
            raise ValueError(f"{path} tidak ada. Jalankan dulu: python -m backtest unduh {k}")
        data[k] = baca_csv(path)
    return data


def buat_biaya(a) -> Biaya:
    return Biaya(a.fee_beli / 100, a.fee_jual / 100, a.slip, a.pajak_dividen / 100)


def uji(a) -> None:
    data = baca(a)
    kode = list(data)
    param = parameter(a.param)
    biaya = buat_biaya(a)
    batas = Batas(None if a.stop_loss is None else a.stop_loss / 100, a.maks_hari)
    jatah = a.modal / len(kode)
    strat, acuan = [], []
    for k, df in data.items():
        opsi = dict(modal=jatah, biaya=biaya, kode=k, mulai=a.mulai, akhir=a.akhir)
        try:
            target = STRATEGI[a.strategi](df, **param)
        except TypeError as e:
            raise ValueError(f"parameter tidak dikenal untuk {a.strategi}: {e}") from None
        strat.append(jalankan(df, target, batas=batas, **opsi))
        acuan.append(jalankan(df, beli_tahan(df), **opsi))
    h = gabung(strat, jatah)
    lapor(a, f"{a.strategi.upper()} pada {', '.join(kode)}", h, gabung(acuan, jatah))
    if a.stop_loss is not None or a.maks_hari is not None:
        alasan = h.transaksi.loc[h.transaksi["status"] == "selesai", "alasan"].value_counts()
        print("\nAlasan jual: " + ", ".join(f"{k} {n}" for k, n in alasan.items()))
    if len(kode) > 1:
        print(f"\n{'Imbal hasil per saham':<20}")
        for k, x, y in zip(kode, strat, acuan):
            r = [tulis("", v.ekuitas.iloc[-1] / jatah - 1) for v in (x, y)]
            print(f"  {k:<18}{r[0]:>16}{r[1]:>16}")


def uji_momentum(a) -> None:
    data = baca(a)
    biaya = buat_biaya(a)
    jatah = a.modal / len(data)
    pilihan = momentum.peringkat(data, a.jumlah, a.lihat, a.lewati)
    h = momentum.jalankan(data, pilihan, a.jumlah, a.modal, biaya, a.mulai, a.akhir)
    acuan = [
        jalankan(df, beli_tahan(df), jatah, biaya, kode=k, mulai=a.mulai, akhir=a.akhir)
        for k, df in data.items()
    ]
    lapor(a, f"Momentum: {a.jumlah} terkuat dari {len(data)} saham", h, gabung(acuan, jatah))
    pilihan = {t: v for t, v in pilihan.items() if t <= h.ekuitas.index[-1]}
    if pilihan:
        t, daftar = max(pilihan.items())
        print(f"\nPeringkat akhir bulan terakhir ({t.date()}): {', '.join(daftar)}")


def lapor(a, judul: str, h, b) -> None:
    m, mb = (hitung(x, a.modal, a.bunga / 100) for x in (h, b))
    awal, akhir = h.ekuitas.index[0].date(), h.ekuitas.index[-1].date()
    print(f"\n{judul}  ({awal} s.d. {akhir})\n")
    print(f"{'':<20}{'Strategi':>16}{'Beli & tahan':>16}")
    for n in m:
        print(f"{n:<20}{tulis(n, m[n]):>16}{tulis(n, mb[n]):>16}")

    a.keluaran.mkdir(parents=True, exist_ok=True)
    h.transaksi.to_csv(a.keluaran / "transaksi.csv", index=False, date_format="%Y-%m-%d")
    pd.DataFrame({"strategi": h.ekuitas, "beli_tahan": b.ekuitas}).to_csv(
        a.keluaran / "ekuitas.csv", index_label="date"
    )
    simpan(a.keluaran / "grafik.png", {"Strategi": h.ekuitas, "Beli & tahan": b.ekuitas},
           a.modal, judul)
    print(f"\nTersimpan di {a.keluaran}/: grafik.png, transaksi.csv, ekuitas.csv")


def main() -> int:
    p = argparse.ArgumentParser(prog="python -m backtest", description="Backtest saham BEI")
    sub = p.add_subparsers(dest="perintah", required=True)

    u = sub.add_parser("unduh", help="unduh harga harian dari Yahoo Finance")
    u.add_argument("kode", nargs="+", help="kode saham, mis. BBCA TLKM")
    u.add_argument("--data", type=Path, default=Path("data"))

    umum = argparse.ArgumentParser(add_help=False)
    umum.add_argument("kode", nargs="+")
    umum.add_argument("--mulai", help="YYYY-MM-DD")
    umum.add_argument("--akhir", help="YYYY-MM-DD")
    umum.add_argument("--modal", type=float, default=100_000_000)
    umum.add_argument("--fee-beli", type=float, default=0.15, help="persen")
    umum.add_argument("--fee-jual", type=float, default=0.25, help="persen, termasuk PPh 0,1%%")
    umum.add_argument("--slip", type=int, default=1, help="slippage dalam fraksi harga")
    umum.add_argument("--pajak-dividen", type=float, default=10, help="persen")
    umum.add_argument("--bunga", type=float, default=5, help="bunga bebas risiko untuk Sharpe, persen")
    umum.add_argument("--data", type=Path, default=Path("data"))
    umum.add_argument("--keluaran", type=Path, default=Path("hasil"))

    j = sub.add_parser("uji", parents=[umum], help="uji strategi per saham")
    j.add_argument("--strategi", choices=STRATEGI, default="sma")
    j.add_argument("--param", nargs="*", default=[], metavar="NAMA=ANGKA")
    j.add_argument("--stop-loss", type=float, help="persen rugi dari harga beli, mis. 10")
    j.add_argument("--maks-hari", type=int, help="batas lama pegang dalam hari bursa")

    q = sub.add_parser("momentum", parents=[umum], help="pegang saham terkuat, diganti tiap bulan")
    q.add_argument("--jumlah", type=int, default=5, help="banyak saham yang dipegang")
    q.add_argument("--lihat", type=int, default=252, help="panjang riwayat dalam hari bursa")
    q.add_argument("--lewati", type=int, default=21, help="hari terakhir yang diabaikan")

    a = p.parse_args()
    try:
        if a.perintah == "unduh":
            for k in a.kode:
                print("Tersimpan:", unduh(k.upper(), a.data))
        else:
            {"uji": uji, "momentum": uji_momentum}[a.perintah](a)
    except (ValueError, OSError) as e:
        print(f"Galat: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
