import numpy as np
import pandas as pd
import pytest

from backtest.mesin import Biaya
from backtest.momentum import jalankan, peringkat

GRATIS = Biaya(beli=0, jual=0, slip_tick=0, pajak_dividen=0)


def data(harga, mulai="2024-01-01", volume=None, dividend=0.0):
    harga = np.asarray(harga, dtype=float)
    return pd.DataFrame(
        {"open": harga, "high": harga, "low": harga, "close": harga,
         "volume": 1000.0 if volume is None else volume, "dividend": dividend},
        index=pd.bdate_range(mulai, periods=len(harga)),
    )


def acak(n=600):
    r = np.random.default_rng(3)
    return {k: data(1000 * np.exp(np.cumsum(r.normal(0, 0.02, n)))) for k in "ABCDE"}


def test_memilih_yang_terkuat_dengan_dividen():
    d = {"NAIK": data(np.linspace(100, 200, 60)), "DATAR": data([100] * 60),
         "DIVIDEN": data([100] * 60, dividend=[0] * 10 + [50] + [0] * 49)}
    p = peringkat(d, jumlah=2, lihat=40, lewati=0)
    # 29 Feb 2024 = hari ke-44; dividen dibayar di dalam jendela 40 hari.
    assert p[pd.Timestamp("2024-02-29")] == ["NAIK", "DIVIDEN"]


def test_peringkat_tidak_mengintip_masa_depan():
    d = acak()
    penuh = peringkat(d, 2)
    for n in (300, 420, 550):
        potong = peringkat({k: v.iloc[:n] for k, v in d.items()}, 2)
        assert potong and all(penuh[t] == v for t, v in potong.items())


def test_saham_tanpa_riwayat_cukup_dilewati():
    d = acak()
    d["BARU"] = data(np.linspace(100, 900, 100), mulai=d["A"].index[500])
    assert all("BARU" not in v for v in peringkat(d, 5).values())


def test_rotasi_dieksekusi_esok_hari_dengan_kas_bersama():
    d = {"A": data([100, 100, 200, 200, 200]), "B": data([50] * 5)}
    t = d["A"].index
    h = jalankan(d, {t[0]: ["A"], t[2]: ["B"]}, 1, 10_000, GRATIS)
    a, b = h.transaksi.iloc[0], h.transaksi.iloc[1]
    assert (a.kode, a.tgl_beli, a.tgl_jual, a.laba) == ("A", t[1], t[3], 10_000)
    assert (b.kode, b.tgl_beli, b.lembar, b.status) == ("B", t[3], 400, "terbuka")
    assert h.ekuitas.tolist() == [10_000, 10_000, 20_000, 20_000, 20_000]


def test_penjualan_tertunda_menahan_pembelian_pengganti():
    d = {"A": data([100] * 5, volume=[1, 1, 1, 0, 1]), "B": data([50] * 5)}
    t = d["A"].index
    h = jalankan(d, {t[0]: ["A"], t[2]: ["B"]}, 1, 10_000, GRATIS)
    assert h.transaksi.iloc[0].tgl_jual == t[4]
    assert h.transaksi.iloc[1].tgl_beli == t[4]


def test_laba_transaksi_sama_dengan_perubahan_ekuitas():
    d = acak()
    d["A"].iloc[400, d["A"].columns.get_loc("dividend")] = 30
    h = jalankan(d, peringkat(d, 2), 2, 100_000_000, Biaya())
    assert len(h.transaksi) > 5
    assert h.transaksi["laba"].sum() == pytest.approx(h.ekuitas.iloc[-1] - 100_000_000)


def test_periode_uji_memakai_sinyal_terakhir_sebelumnya():
    d = acak()
    mulai = d["A"].index[400]
    h = jalankan(d, peringkat(d, 2), 2, 100_000_000, Biaya(), mulai=mulai)
    assert h.ekuitas.index[0] == mulai
    assert h.dipegang.iloc[0] == 1
