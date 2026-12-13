# Ringkasan hasil simulasi

**A — Pipeline normal.** Pipeline menjalankan extract, transform, lalu load secara berurutan. Dari 10 baris staging, 9 transaksi unik dimuat ke tabel `fakta` melalui upsert; seluruh tahap berhasil dan percobaannya tercatat di `log.log`.

**B — Transform gagal.** Flag `--gagal-transform` memaksa transform gagal pada tiga percobaan total (percobaan awal + dua retry). Sistem menulis kegagalan dan ALERT ke log, menghentikan pipeline, dan tidak menjalankan load.

**C — INSERT biasa dua kali.** Mode insert memasukkan 10 baris ke `fakta_tanpa_kunci` pada setiap eksekusi. Jumlah bertambah dari 10 menjadi 20, termasuk transaksi `TRX009` yang memang berulang di staging; ini menunjukkan risiko duplikasi saat rerun tanpa kendali kunci.

**D — UPSERT dua kali.** Mode upsert menyaring staging menjadi satu baris per `trx_id` sebelum memuat ke tabel `fakta` yang memiliki UNIQUE pada `trx_id`. Jumlahnya 9 sesudah load pertama dan tetap 9 sesudah load kedua. Pemeriksaan kualitas mendapati 0 duplikasi dan 0 tarif negatif.
