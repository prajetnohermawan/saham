# Backtest saham BEI

Menguji strategi beli/jual pada data harian Bursa Efek Indonesia dan membandingkannya dengan beli & tahan.

## Pemakaian

```bash
pip install -r requirements.txt
```

```bash
python -m backtest unduh BBCA BBRI TLKM
```

```bash
python -m backtest uji BBCA BBRI TLKM --strategi rsi --mulai 2015-01-01
```

Hasil ada di folder `hasil/`: `grafik.png`, `transaksi.csv`, `ekuitas.csv`.
Semua opsi: `python -m backtest uji --help`.

| Strategi | Aturan | Parameter bawaan |
|---|---|---|
| `sma` | Pegang selama rata-rata cepat di atas rata-rata lambat | `cepat=20 lambat=100` |
| `breakout` | Beli di atas tertinggi N hari, jual di bawah terendah M hari | `masuk=55 keluar=20` |
| `rsi` | Beli saat RSI rendah, jual setelah pulih | `periode=14 bawah=30 atas=55` |

Ubah parameter dengan, misalnya, `--param cepat=10 lambat=50`. Strategi baru: tambahkan fungsi di
`backtest/strategi.py` dan daftarkan di `STRATEGI`.

Data sendiri bisa ditaruh di `data/KODE.csv` dengan kolom `date,open,high,low,close,volume` dan
`dividend` (opsional). Harga harus sudah disesuaikan untuk stock split, tetapi tidak untuk dividen.

## Asumsi

- Sinyal dihitung saat penutupan dan dieksekusi di pembukaan hari bursa berikutnya.
- Pembelian dalam kelipatan lot (100 lembar). Modal dibagi rata, dan tiap saham memakai jatahnya sendiri.
- Biaya beli 0,15%, biaya jual 0,25% (termasuk PPh 0,1%), slippage 1 fraksi harga per transaksi.
- Dividen dipotong pajak 10% dan masuk sebagai kas pada ex-date.

## Keterbatasan

- Kas menganggur tidak berbunga. Ini merugikan strategi yang jarang berada di pasar.
- Dividen pada beli & tahan tidak dibelikan saham lagi.
- Pembukaan yang terkunci di batas auto rejection tetap dianggap bisa dieksekusi.
- Lot dan fraksi memakai harga setelah penyesuaian split, jadi hanya perkiraan untuk masa sebelum split.
- Memilih saham yang hari ini besar menimbulkan bias penyintas.
- Mencoba banyak parameter lalu memilih yang terbaik akan menipu. Cari parameter pada satu periode
  (`--akhir`), lalu uji sekali pada periode sesudahnya (`--mulai`).

Hasil masa lalu tidak menjamin hasil di masa depan.

## Tes

```bash
python -m pytest
```
