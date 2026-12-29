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
| `rsi_tren` | Seperti `rsi`, tetapi hanya membeli di atas rata-rata `tren` hari | `periode=14 bawah=35 atas=65 tren=200` |

Ubah parameter dengan, misalnya, `--param cepat=10 lambat=50`. Strategi baru: tambahkan fungsi di
`backtest/strategi.py` dan daftarkan di `STRATEGI`.

Strategi momentum membandingkan saham satu sama lain, jadi punya perintah sendiri. Tiap akhir bulan ia
memilih saham dengan imbal hasil 12 bulan terkuat (tanpa bulan terakhir) dan menggantinya di pembukaan
berikutnya:

```bash
python -m backtest momentum BBCA BBRI BMRI TLKM ASII UNVR --jumlah 3 --mulai 2015-01-01
```

Simulasi menabung saham rutin tiap bulan (DCA), dibandingkan dengan deposito:

```bash
python -m backtest dca BBCA BBRI BMRI TLKM ASII UNVR --setoran 5000000 --mulai 2015-01-01
```

Pembelian dilakukan di hari bursa pertama tiap bulan, dibagi rata dalam rupiah, tanpa pernah menjual.
Sisa kas dan dividen dipakai bulan berikutnya. `--bunga` mengatur bunga deposito sebelum pajak 20%, dan
`--jendela` mengatur panjang periode bergulir.

Batas rugi dan lama pegang bisa dipasang pada semua strategi `uji` dengan `--stop-loss 10` (persen) dan
`--maks-hari 40` (hari bursa). Keduanya dicek saat penutupan dan dieksekusi di pembukaan berikutnya,
jadi rugi nyata bisa melebihi batas. Saham baru dibeli lagi setelah muncul sinyal baru. Beli & tahan
sebagai pembanding tidak memakai batas ini.

Data sendiri bisa ditaruh di `data/KODE.csv` dengan kolom `date,open,high,low,close,volume` dan
`dividend` (opsional). Harga harus sudah disesuaikan untuk stock split, tetapi tidak untuk dividen.

### Uji filter tren

Parameter `rsi_tren` dipilih dari 12 kombinasi pada 2015–2020 (Sharpe tertinggi dengan bunga 0, minimal
20 transaksi), lalu diuji sekali pada 2021–2026. Saham: BBCA, BBRI, BMRI, TLKM, ASII, UNVR.

| 2021–2026 | CAGR | Drawdown maks | Waktu di pasar |
|---|---|---|---|
| `rsi_tren` | 2,1% | -13,3% | 26,3% |
| `rsi` 35/65 tanpa filter | 4,1% | -24,4% | 54,6% |
| `rsi` bawaan 30/55 | 4,9% | -12,6% | 19,1% |
| Beli & tahan | 1,3% | -34,4% | 100% |

Filter menurunkan drawdown, tetapi juga imbal hasil; tidak ada bukti bahwa ia lebih baik daripada `rsi` bawaan.

### Uji stop loss pada RSI

RSI bawaan, stop loss 10%, batas 40 hari; angka ditetapkan sebelum pengujian. Periode 2015–2026.
Kelompok 3 belum pernah dipakai sebelumnya. Tiap sel: CAGR / drawdown maks.

| Kelompok | RSI | + stop loss | + stop loss & batas hari | Beli & tahan |
|---|---|---|---|---|
| 1: BBCA BBRI BMRI TLKM ASII UNVR | 2,4% / -34,1% | 0,8% / -20,9% | 1,2% / -18,5% | 4,7% / -36,4% |
| 2: ICBP KLBF INDF UNTR PGAS ANTM | 1,2% / -37,4% | -0,3% / -22,1% | -0,2% / -21,4% | 3,9% / -40,7% |
| 3: BBNI SMGR INTP JSMR CPIN PTBA | -0,4% / -36,2% | -1,5% / -26,1% | -1,5% / -26,4% | 0,2% / -49,0% |

Stop loss memangkas drawdown, tetapi menurunkan imbal hasil di ketiga kelompok.

### Uji momentum

5 terkuat dari 18 saham di atas, riwayat 252 hari, 21 hari terakhir diabaikan; aturan ditetapkan
sebelum pengujian. Tiap sel: CAGR / drawdown maks.

| Periode | Momentum | Beli & tahan 18 saham |
|---|---|---|
| 2015–2020 | 2,6% / -51,4% | 5,1% / -38,4% |
| 2021–2026 | -0,3% / -39,2% | 0,7% / -23,5% |
| 2015–2026 | 1,3% / -51,4% | 3,1% / -38,4% |

Dari 6 variasi (3/5/8 saham, riwayat 126/252 hari), 5 kalah dari beli & tahan. CAGR berkisar dari
0,0% sampai 7,7% tanpa pola yang konsisten, jadi variasi terbaik tidak bisa dipercaya.

### Uji DCA

Rp5 juta per bulan ke 18 saham di atas, deposito 5% sebelum pajak (4% bersih).

| | Saham | Deposito |
|---|---|---|
| Imbal hasil per tahun (IRR), 2015–2026 | 2,3% | 4,0% |
| Nilai terendah terhadap total setoran | -28,4% | 0% |

| Periode bergulir | Mengalahkan deposito | Berakhir rugi | Terburuk / tengah / terbaik per tahun |
|---|---|---|---|
| 5 tahun (84 periode) | 61,9% | 16,7% | -6,0% / 5,1% / 9,5% |
| 10 tahun (24 periode) | 58,3% | 0% | 0,3% / 4,8% / 6,6% |

Periode bergulir saling tumpang tindih, jadi bukti sebenarnya jauh lebih sedikit daripada jumlahnya.

### Tambahan: BUMI dan PORT

Hasil 18 saham di atas tetap berlaku. Di sini BUMI dan PORT ditambahkan menjadi 20 saham. Keduanya dihitung
mulai 2018 karena PORT baru tercatat pada 2017. Tiap sel: CAGR (IRR untuk DCA) / penurunan terdalam
(untuk DCA, terhadap total setoran).

| 2018–2026 | 18 saham | 20 saham |
|---|---|---|
| Beli & tahan | 2,4% / -42,5% | 2,6% / -40,3% |
| RSI | 0,9% / -34,5% | 1,4% / -31,4% |
| Momentum | -2,4% / -51,2% | -6,6% / -55,3% |
| DCA | 0,2% / -40,9% | 0,7% / -39,8% |

Hasil PORT tidak realistis untuk modal besar: median nilai transaksi hariannya pada 2026 hanya sekitar
Rp15 juta, sedangkan simulasi menganggap semua order terisi di harga pembukaan. BUMI pernah lama tertahan
di Rp50, ketika saham sulit dijual.

## Asumsi

- Sinyal dihitung saat penutupan dan dieksekusi di pembukaan hari bursa berikutnya.
- Pembelian dalam kelipatan lot (100 lembar). Pada `uji`, modal dibagi rata dan tiap saham
  memakai jatahnya sendiri. Pada `momentum`, semua saham berbagi satu kas dan bobotnya tidak disetel ulang.
- Biaya beli 0,15%, biaya jual 0,25% (termasuk PPh 0,1%), slippage 1 fraksi harga per transaksi.
- Dividen dipotong pajak 10% dan masuk sebagai kas pada ex-date.

## Keterbatasan

- Order dianggap selalu terisi penuh; likuiditas saham tidak diperhitungkan.
- Bunga deposito dianggap tetap sepanjang periode, padahal kenyataannya berubah-ubah.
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
