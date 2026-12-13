-- Demo BI pipeline schema and load queries for SQLite.
-- The staging table intentionally keeps duplicate trx_id values.
CREATE TABLE IF NOT EXISTS staging (
    trx_id TEXT NOT NULL,
    tanggal TEXT NOT NULL,
    driver_id TEXT NOT NULL,
    pelanggan_id TEXT NOT NULL,
    tarif INTEGER NOT NULL CHECK (tarif >= 0),
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fakta_tanpa_kunci (
    trx_id TEXT NOT NULL,
    tanggal TEXT NOT NULL,
    driver_id TEXT NOT NULL,
    pelanggan_id TEXT NOT NULL,
    tarif INTEGER NOT NULL CHECK (tarif >= 0),
    status TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS fakta (
    trx_id TEXT NOT NULL UNIQUE,
    tanggal TEXT NOT NULL,
    driver_id TEXT NOT NULL,
    pelanggan_id TEXT NOT NULL,
    tarif INTEGER NOT NULL CHECK (tarif >= 0),
    status TEXT NOT NULL
);

-- Demonstration of ordinary INSERT: duplicates are allowed in this target.
INSERT INTO fakta_tanpa_kunci (trx_id, tanggal, driver_id, pelanggan_id, tarif, status)
SELECT trx_id, tanggal, driver_id, pelanggan_id, tarif, status
FROM staging;

-- Upsert-safe load. If a trx_id appears more than once in staging,
-- select its latest row (then stable rowid tie-break) before applying UPSERT.
INSERT INTO fakta (trx_id, tanggal, driver_id, pelanggan_id, tarif, status)
SELECT trx_id, tanggal, driver_id, pelanggan_id, tarif, status
FROM (
    SELECT s.*, ROW_NUMBER() OVER (
        PARTITION BY trx_id ORDER BY tanggal DESC, rowid DESC
    ) AS rn
    FROM staging AS s
)
WHERE rn = 1
ON CONFLICT(trx_id) DO UPDATE SET
    tanggal = excluded.tanggal,
    driver_id = excluded.driver_id,
    pelanggan_id = excluded.pelanggan_id,
    tarif = excluded.tarif,
    status = excluded.status
WHERE excluded.tanggal >= fakta.tanggal;
