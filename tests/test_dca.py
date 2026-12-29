import numpy as np
import pandas as pd
import pytest

from backtest.dca import bergulir, deposito, irr, jalankan, siapkan
from backtest.mesin import Biaya

GRATIS = Biaya(beli=0, jual=0, slip_tick=0, pajak_dividen=0)


def data(harga, n=65, volume=1000.0, dividend=0.0):
    h = np.broadcast_to(np.asarray(harga, dtype=float), n).copy()
    return pd.DataFrame({"open": h, "high": h, "low": h, "close": h, "volume": volume,
                         "dividend": dividend}, index=pd.bdate_range("2024-01-01", periods=n))


def test_setor_sekali_sebulan_dan_sisa_kas_ditabung():
    # 1 Jan - 29 Mar 2024: tiga setoran 15.000 dengan harga lot 10.000.
    h = jalankan(siapkan({"A": data(100)}), 15_000, GRATIS)
    assert [str(t.date()) for t in h.setoran.index] == ["2024-01-01", "2024-02-01", "2024-03-01"]
    assert (h.lembar["A"], h.kas) == (400, 5_000)
    assert h.nilai.iloc[-1] == 45_000


def test_rupiah_dibagi_rata_antar_saham():
    h = jalankan(siapkan({"MAHAL": data(400), "MURAH": data(100)}), 80_000, GRATIS)
    assert h.beli.tolist() == [120_000, 120_000]


def test_biaya_dan_slippage():
    h = jalankan(siapkan({"A": data(1000, n=5)}), 1_000_000, Biaya())
    assert h.lembar["A"] == 900
    assert h.kas == pytest.approx(1_000_000 - 900 * 1005 * 1.0015)


def test_dividen_setelah_pajak_masuk_kas():
    d = data(100, n=5, dividend=[0, 0, 10, 0, 0])
    h = jalankan(siapkan({"A": d}), 10_000, Biaya(0, 0, 0, 0.10))
    assert h.kas == pytest.approx(900)


def test_saham_suspensi_atau_belum_tercatat_tidak_dibeli():
    d = {"A": data(100), "SUSPENSI": data(100, volume=0.0), "BARU": data(100).iloc[30:]}
    h = jalankan(siapkan(d), 10_000, GRATIS)
    assert h.beli["SUSPENSI"] == 0
    assert h.beli["BARU"] > 0
    assert h.nilai.notna().all() and h.nilai.iloc[0] == 10_000


def test_irr_dan_deposito_konsisten():
    k = pd.bdate_range("2015-01-01", "2019-12-31")
    s = pd.Series(1e6, index=k[~k.to_period("M").duplicated()])
    d = deposito(s, k, bunga=0.05, pajak=0.20)
    assert irr(s, k[-1], d.iloc[-1]) == pytest.approx(0.04, abs=1e-6)
    satu = pd.Series([100.0], index=[pd.Timestamp("2020-01-01")])
    assert irr(satu, pd.Timestamp("2022-01-01"), 121) == pytest.approx(0.10, abs=1e-3)


def test_bergulir_hanya_memakai_periode_penuh():
    r = bergulir(siapkan({"A": data(100, n=300)}), 20_000, 1, 0.05, GRATIS)
    # 1 Jan 2024 + 300 hari kerja = 21 Feb 2025: mulai Jan dan Feb 2024 cukup panjang.
    assert len(r) == 2
    assert not r["menang"].any()
