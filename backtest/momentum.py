"""Momentum lintas saham: tiap bulan pegang saham dengan kinerja terkuat."""

import pandas as pd

from .mesin import KOLOM, Biaya, Hasil, baris_transaksi, fraksi, jumlah_lembar


def peringkat(data: dict[str, pd.DataFrame], jumlah: int = 5, lihat: int = 252,
              lewati: int = 21) -> dict[pd.Timestamp, list[str]]:
    """Saham terpilih di tiap akhir bulan, terkuat lebih dulu.

    Skor = imbal hasil (termasuk dividen) dari `lihat` sampai `lewati` hari
    bursa yang lalu. Saham tanpa riwayat cukup tidak ikut diperingkat.
    """
    if not 0 <= lewati < lihat:
        raise ValueError("`lewati` harus lebih kecil dari `lihat`")
    if not 1 <= jumlah <= len(data):
        raise ValueError(f"`jumlah` harus antara 1 dan {len(data)}")
    indeks = pd.DataFrame({
        k: ((df["close"] + df["dividend"]) / df["close"].shift(1)).fillna(1.0).cumprod()
        for k, df in data.items()
    }).sort_index().ffill()
    skor = indeks.shift(lewati) / indeks.shift(lihat) - 1
    tgl = skor.index
    # Bulan terakhir di data mungkin belum selesai, jadi tidak menghasilkan sinyal.
    akhir_bulan = tgl[:-1][tgl[:-1].to_period("M") != tgl[1:].to_period("M")]
    return {
        t: skor.loc[t].dropna().sort_values(ascending=False, kind="stable").index[:jumlah].tolist()
        for t in akhir_bulan
    }


def jalankan(data: dict[str, pd.DataFrame], pilihan: dict[pd.Timestamp, list[str]], jumlah: int,
             modal: float, biaya: Biaya = Biaya(), mulai=None, akhir=None) -> Hasil:
    """Simulasikan portofolio `jumlah` slot dengan satu kas bersama.

    Saham yang tetap terpilih dibiarkan, tidak disetel ulang ke bobot sama.
    Kas dibagi rata ke slot kosong saat ada pembelian.
    """
    kalender = pd.DatetimeIndex(sorted(set().union(*(df.index for df in data.values()))))
    kalender = kalender[kalender.slice_indexer(mulai, akhir)]
    if kalender.empty:
        raise ValueError("tidak ada data pada periode yang diminta")
    bar = {k: {b.Index: b for b in df.itertuples()} for k, df in data.items()}
    antre = sorted(pilihan.items())

    kas = float(modal)
    posisi: dict[str, dict] = {}
    tutup: dict[str, float] = {}
    dipilih: list[str] = []
    ekuitas, dipegang, transaksi = [], [], []

    for t in kalender:
        # Hanya sinyal dari hari sebelumnya yang boleh dieksekusi hari ini.
        while antre and antre[0][0] < t:
            dipilih = antre.pop(0)[1]
        hari_ini = {k: bar[k][t] for k in data if t in bar[k]}

        for k, p in posisi.items():
            if k in hari_ini and hari_ini[k].dividend:
                bersih = p["lembar"] * hari_ini[k].dividend * (1 - biaya.pajak_dividen)
                kas += bersih
                p["dividen"] += bersih

        # Tanpa volume tidak ada eksekusi; dicoba lagi esoknya.
        for k in [k for k in posisi if k not in dipilih]:
            if k in hari_ini and hari_ini[k].volume > 0:
                p, buka = posisi.pop(k), hari_ini[k].open
                harga = max(buka - biaya.slip_tick * fraksi(buka), 1)
                ongkos = p["lembar"] * harga * biaya.jual
                kas += p["lembar"] * harga - ongkos
                transaksi.append(baris_transaksi(p, t, harga, ongkos, "selesai", "peringkat"))

        for k in dipilih:
            if k in posisi or len(posisi) >= jumlah:
                continue
            if k in hari_ini and hari_ini[k].volume > 0:
                buka = hari_ini[k].open
                harga = buka + biaya.slip_tick * fraksi(buka)
                n = jumlah_lembar(kas / (jumlah - len(posisi)), harga, biaya)
                if n:
                    ongkos = n * harga * biaya.beli
                    kas -= n * harga + ongkos
                    posisi[k] = {"kode": k, "tgl_beli": t, "harga_beli": harga,
                                 "lembar": n, "dividen": 0.0, "biaya": ongkos}

        tutup.update({k: b.close for k, b in hari_ini.items()})
        ekuitas.append(kas + sum(p["lembar"] * tutup[k] for k, p in posisi.items()))
        dipegang.append(len(posisi) / jumlah)

    for k, p in posisi.items():
        transaksi.append(baris_transaksi(p, kalender[-1], tutup[k], 0.0, "terbuka", ""))
    return Hasil(pd.Series(ekuitas, index=kalender), pd.Series(dipegang, index=kalender),
                 pd.DataFrame(transaksi, columns=KOLOM))
