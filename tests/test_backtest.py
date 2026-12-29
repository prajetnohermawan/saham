import numpy as np
import pandas as pd
import pytest

from backtest import strategi
from backtest.data import baca_csv, urai_yahoo
from backtest.mesin import Batas, Biaya, fraksi, gabung, jalankan
from backtest.metrik import hitung

GRATIS = Biaya(beli=0, jual=0, slip_tick=0, pajak_dividen=0)


def data(open_, close=None, volume=None, dividend=None):
    close = open_ if close is None else close
    n = len(open_)
    return pd.DataFrame(
        {
            "open": open_, "close": close,
            "high": np.maximum(open_, close), "low": np.minimum(open_, close),
            "volume": [1000] * n if volume is None else volume,
            "dividend": [0] * n if dividend is None else dividend,
        },
        index=pd.bdate_range("2024-01-01", periods=n), dtype=float,
    )


def target(df, nilai):
    return pd.Series([bool(x) for x in nilai], index=df.index)


def test_sinyal_dieksekusi_di_pembukaan_berikutnya():
    df = data([100, 110, 120, 130], [105, 115, 125, 135])
    h = jalankan(df, target(df, [1, 1, 0, 0]), 11_000, GRATIS)
    t = h.transaksi.iloc[0]
    assert (t.tgl_beli, t.harga_beli) == (df.index[1], 110)
    assert (t.tgl_jual, t.harga_jual) == (df.index[3], 130)
    assert t.lembar == 100
    assert h.ekuitas.tolist() == [11_000, 11_500, 12_500, 13_000]


def test_biaya_slippage_dan_kelipatan_lot():
    df = data([1000, 1000, 1000])
    h = jalankan(df, target(df, [1, 0, 0]), 1_000_000, Biaya())
    t = h.transaksi.iloc[0]
    # 1.000.000 / (1005 * 1,0015) = 993 lembar -> 9 lot
    assert t.lembar == 900
    assert (t.harga_beli, t.harga_jual) == (1005, 995)
    biaya = 900 * 1005 * 0.0015 + 900 * 995 * 0.0025
    assert t.biaya == pytest.approx(biaya)
    assert h.ekuitas.iloc[-1] == pytest.approx(1_000_000 - 9_000 - biaya)
    assert t.laba == pytest.approx(h.ekuitas.iloc[-1] - 1_000_000)


def test_suspensi_menunda_eksekusi():
    df = data([100, 100, 100, 90, 90], volume=[1, 1, 0, 1, 1])
    t = jalankan(df, target(df, [1, 0, 0, 0, 0]), 10_000, GRATIS).transaksi.iloc[0]
    assert t.tgl_jual == df.index[3]


def test_stop_loss_dijual_esok_hari_dan_tidak_langsung_beli_lagi():
    df = data([100, 100, 100, 85, 80, 80, 80, 80], [100, 100, 90, 85, 80, 80, 80, 80])
    # Sinyal lama baru berakhir di hari ke-4, sinyal baru muncul di hari ke-5.
    h = jalankan(df, target(df, [1, 1, 1, 1, 0, 1, 1, 1]), 10_000, GRATIS, Batas(stop_loss=0.10))
    a, b = h.transaksi.iloc[0], h.transaksi.iloc[1]
    assert (a.tgl_jual, a.harga_jual, a.alasan) == (df.index[3], 85, "stop loss")
    assert b.tgl_beli == df.index[6]


def test_stop_loss_menunggu_suspensi():
    df = data([100, 100, 80, 80, 70], volume=[1, 1, 1, 0, 1])
    t = jalankan(df, target(df, [1] * 5), 10_000, GRATIS, Batas(stop_loss=0.10)).transaksi.iloc[0]
    assert (t.tgl_jual, t.harga_jual) == (df.index[4], 70)


def test_stop_loss_memperhitungkan_dividen():
    df = data([100, 100, 88, 88], dividend=[0, 0, 12, 0])
    h = jalankan(df, target(df, [1] * 4), 10_000, GRATIS, Batas(stop_loss=0.10))
    assert h.transaksi.iloc[0].status == "terbuka"


def test_batas_hari():
    df = data([100] * 6)
    h = jalankan(df, target(df, [1] * 6), 10_000, GRATIS, Batas(maks_hari=2))
    assert len(h.transaksi) == 1
    t = h.transaksi.iloc[0]
    assert (t.tgl_beli, t.tgl_jual, t.alasan) == (df.index[1], df.index[3], "batas hari")


def test_dividen_hanya_untuk_pemegang_sebelum_ex_date():
    nilai = [1, 1, 1]
    df = data([100, 100, 100], dividend=[0, 0, 5])
    assert jalankan(df, target(df, nilai), 10_000, GRATIS).ekuitas.iloc[-1] == 10_500
    df = data([100, 100, 100], dividend=[0, 5, 0])  # dibeli tepat pada ex-date
    assert jalankan(df, target(df, nilai), 10_000, GRATIS).ekuitas.iloc[-1] == 10_000


def test_posisi_terbuka_tidak_masuk_rasio_menang():
    df = data([100, 100, 120])
    h = jalankan(df, target(df, [1, 1, 1]), 10_000, GRATIS)
    m = hitung(h, 10_000)
    assert h.transaksi.iloc[0].status == "terbuka"
    assert m["Transaksi selesai"] == 0
    assert m["Imbal hasil total"] == pytest.approx(0.2)


def test_drawdown():
    df = data([100, 100, 200, 100, 150])
    m = hitung(jalankan(df, target(df, [1] * 5), 10_000, GRATIS), 10_000)
    assert m["Drawdown maks"] == pytest.approx(-0.5)


@pytest.mark.parametrize("nama", strategi.STRATEGI)
def test_strategi_tidak_mengintip_masa_depan(nama):
    acak = np.random.default_rng(1)
    c = 1000 * np.exp(np.cumsum(acak.normal(0, 0.03, 2000)))
    df = data(c)
    penuh = strategi.STRATEGI[nama](df)
    assert penuh.any() and not penuh.all()
    for n in (500, 1000, 1500):
        pd.testing.assert_series_equal(
            strategi.STRATEGI[nama](df.iloc[:n]), penuh.iloc[:n], check_freq=False
        )


def test_rsi_tren_hanya_membeli_di_atas_rata_rata():
    acak = np.random.default_rng(1)
    df = data(1000 * np.exp(np.cumsum(acak.normal(0, 0.03, 2000))))
    p = strategi.rsi_tren(df, bawah=40, tren=100)
    masuk = p & ~p.shift(1, fill_value=False)
    assert masuk.any()
    assert (df["close"] > df["close"].rolling(100).mean())[masuk].all()


def test_gabung_saham_dengan_tanggal_mulai_berbeda():
    a, b = data([100, 100, 110]), data([100, 100, 110]).iloc[1:]
    hs = [jalankan(d, target(d, [1] * len(d)), 10_000, GRATIS) for d in (a, b)]
    assert gabung(hs, 10_000).ekuitas.iloc[0] == 20_000


@pytest.mark.parametrize("harga,tick", [(199, 1), (200, 2), (500, 5), (2000, 10), (5000, 25)])
def test_fraksi_bei(harga, tick):
    assert fraksi(harga) == tick


def test_urai_yahoo():
    hari = [int(pd.Timestamp(t, tz="Asia/Jakarta").timestamp()) for t in
            ("2024-01-02 09:00", "2024-01-03 09:00", "2024-01-04 09:00")]
    k = [100, None, 102]
    isi = {"chart": {"result": [{
        "meta": {"exchangeTimezoneName": "Asia/Jakarta"}, "timestamp": hari,
        "indicators": {"quote": [{x: k for x in ("open", "high", "low", "close", "volume")}]},
        "events": {"dividends": {"x": {"date": hari[1], "amount": 5}}},
    }]}}
    df = urai_yahoo(isi, "X")
    assert [str(t.date()) for t in df.index] == ["2024-01-02", "2024-01-04"]
    assert df["dividend"].tolist() == [0, 5]


def test_urai_yahoo_membuang_baris_rusak_dan_libur():
    hari = [int(pd.Timestamp(f"2024-01-0{i} 09:00", tz="Asia/Jakarta").timestamp()) for i in (2, 3, 4)]
    kutip = {k: [100, 100, 100] for k in ("open", "high", "low", "close")}
    kutip["low"] = [100, 0, 100]
    kutip["volume"] = [5, 5, 0]
    isi = {"chart": {"result": [{
        "meta": {"exchangeTimezoneName": "Asia/Jakarta"}, "timestamp": hari,
        "indicators": {"quote": [kutip]},
    }]}}
    assert len(urai_yahoo(isi, "X")) == 1


def test_csv_rusak_ditolak(tmp_path):
    p = tmp_path / "X.csv"
    p.write_text("date,open,high,low,close,volume\n2024-01-02,100,100,100,0,5\n")
    with pytest.raises(ValueError, match="2024-01-02"):
        baca_csv(p)
