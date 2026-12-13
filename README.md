# Simulasi BI Pipeline: Retry, Quality Check, dan Idempotensi

Demo lokal untuk menjelaskan alur `extract → transform → load` pada pipeline BI. Semua data di `data_dummy.csv` bersifat sintetis. Hanya Python standard library dan SQLite yang digunakan; tidak perlu memasang paket tambahan.

## Struktur

- `data_dummy.csv`: 10 baris staging, dengan `TRX009` muncul dua kali.
- `pipeline.py`: pipeline tiga tahap dengan maksimal tiga percobaan per tahap (1 awal + 2 retry).
- `sql/transaksi.sql`: skema tabel, contoh INSERT biasa, dan contoh UPSERT.
- `tests/cek_kualitas.sql`: query untuk mengecek duplikasi dan tarif negatif pada tabel `fakta`.
- `tests/test_pipeline.py`: uji otomatis perilaku utama.
- `hasil/`: bukti terminal untuk skenario A–D.
- `demo.db` dan `log.log`: dibuat saat demo; keduanya diabaikan Git.

## Menjalankan pipeline

Dari folder repo:

```bash
python pipeline.py --mode upsert --reset
python pipeline.py --gagal-transform --mode upsert --reset
```

`--reset` hanya mengosongkan tabel target sesuai mode; data staging tidak dihapus. Log percobaan ditulis ke `log.log`. Kegagalan transform yang dipaksa akan dicoba tiga kali total, kemudian menghasilkan `ALERT` dan menghentikan pipeline sebelum load.

## Skenario demonstrasi

### A. Pipeline normal

```bash
python pipeline.py --mode upsert --reset
```

Hasil yang diharapkan: extract, transform, dan load berhasil berurutan. Staging berisi 10 baris; upsert memilih satu baris per `trx_id`, jadi tabel `fakta` berisi 9 transaksi unik. Rincian percobaan tercatat di `log.log`.

### B. Transform gagal permanen

```bash
python pipeline.py --gagal-transform --mode upsert --reset
```

Hasil yang diharapkan: extract berhasil; transform gagal pada percobaan 1, 2, dan 3 (percobaan awal + dua retry); alert dicatat; load tidak dijalankan. Perintah keluar dengan status gagal, yang memang diharapkan untuk skenario ini.

### C. INSERT biasa dua kali

```bash
python pipeline.py --mode insert --reset
python pipeline.py --mode insert
```

Hasil yang diharapkan: tabel `fakta_tanpa_kunci` berisi 10 baris setelah load pertama dan 20 setelah load kedua. Tabel ini sengaja tidak memiliki constraint unik agar duplikasi terlihat.

### D. UPSERT dua kali

```bash
python pipeline.py --mode upsert --reset
python pipeline.py --mode upsert
```

Hasil yang diharapkan: tabel `fakta` berisi 9 baris unik sesudah load pertama dan tetap 9 sesudah load kedua. Duplikat `TRX009` di staging dipilih satu barisnya sebelum upsert. Dengan demikian, rerun tidak menambah transaksi duplikat.

Jalankan pemeriksaan kualitas pada tabel fakta setelah skenario D:

```bash
python -c "import sqlite3; c=sqlite3.connect('demo.db'); print(c.execute(open('tests/cek_kualitas.sql').read()).fetchall()); c.close()"
```

Kedua hitungan pemeriksaan seharusnya nol.

## Pengujian otomatis

```bash
python -m unittest discover -s tests -v
```

## Catatan interpretasi

- Retry adalah tiga percobaan maksimal per tahap, bukan tiga retry setelah percobaan awal.
- Idempotensi demo ini berlaku pada target upsert berdasarkan `trx_id`. Dalam sistem nyata, kunci transaksi, aturan pembaruan, transaksi database, dan penanganan late-arriving data harus dirancang sesuai kebutuhan bisnis.
- `tests/cek_kualitas.sql` mengecek tabel `fakta` (target upsert). Tabel demonstrasi INSERT biasa memang sengaja mengizinkan duplikasi.
- Ini simulasi lokal untuk pembelajaran; bukan implementasi produksi dan tidak memakai Airflow atau layanan cloud.
