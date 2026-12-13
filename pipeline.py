import argparse
import csv
import logging
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "demo.db"
LOG_PATH = ROOT / "log.log"
TABLES = {"insert": "fakta_tanpa_kunci", "upsert": "fakta"}


def configure_logging():
    logging.basicConfig(
        filename=LOG_PATH,
        filemode="w",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        encoding="utf-8",
        force=True,
    )
    return logging.getLogger("bi_pipeline")


def initialize_database(conn):
    schema = (ROOT / "sql" / "transaksi.sql").read_text(encoding="utf-8")
    # Execute only the CREATE TABLE statements here; load SQL is executed by stage_load.
    for statement in schema.split(";"):
        sql = statement.strip()
        if sql.upper().startswith("--"):
            sql = "\n".join(line for line in sql.splitlines() if not line.lstrip().startswith("--")).strip()
        if sql.upper().startswith("CREATE TABLE"):
            conn.execute(sql)
    conn.execute("""CREATE TABLE IF NOT EXISTS staging (
        trx_id TEXT NOT NULL, tanggal TEXT NOT NULL, driver_id TEXT NOT NULL,
        pelanggan_id TEXT NOT NULL, tarif INTEGER NOT NULL CHECK(tarif >= 0), status TEXT NOT NULL
    )""")
    conn.commit()


def stage_extract(conn, logger):
    logger.info("EXTRACT mulai: membaca data_dummy.csv")
    rows = []
    with (ROOT / "data_dummy.csv").open(newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    conn.execute("DELETE FROM staging")
    conn.executemany(
        "INSERT INTO staging (trx_id,tanggal,driver_id,pelanggan_id,tarif,status) VALUES (?,?,?,?,?,?)",
        [(r["trx_id"], r["tanggal"], r["driver_id"], r["pelanggan_id"], int(r["tarif"]), r["status"]) for r in rows],
    )
    conn.commit()
    logger.info("EXTRACT selesai: %d baris staging", len(rows))
    print(f"EXTRACT: membaca {len(rows)} baris dari data_dummy.csv ke staging")


def stage_transform(conn, logger, force_failure):
    logger.info("TRANSFORM: validasi %d baris staging", conn.execute("SELECT COUNT(*) FROM staging").fetchone()[0])
    print("TRANSFORM: validasi dan siapkan data staging")
    if force_failure:
        raise RuntimeError("kegagalan transform diminta oleh --gagal-transform")
    negative = conn.execute("SELECT COUNT(*) FROM staging WHERE tarif < 0").fetchone()[0]
    if negative:
        raise ValueError(f"ditemukan {negative} tarif negatif")
    logger.info("TRANSFORM selesai: validasi lulus")
    print("TRANSFORM: validasi lulus")


def stage_load(conn, logger, mode):
    if mode == "insert":
        table = "fakta_tanpa_kunci"
        conn.execute(f"INSERT INTO {table} SELECT * FROM staging")
        loaded = conn.execute("SELECT changes()").fetchone()[0]
        print(f"LOAD: INSERT biasa ke {table}, {loaded} baris ditambahkan")
    else:
        table = "fakta"
        conn.execute("""INSERT INTO fakta (trx_id,tanggal,driver_id,pelanggan_id,tarif,status)
        SELECT trx_id,tanggal,driver_id,pelanggan_id,tarif,status FROM (
            SELECT s.*, ROW_NUMBER() OVER (PARTITION BY trx_id ORDER BY tanggal DESC, rowid DESC) AS rn
            FROM staging AS s
        ) WHERE rn=1
        ON CONFLICT(trx_id) DO UPDATE SET tanggal=excluded.tanggal, driver_id=excluded.driver_id,
        pelanggan_id=excluded.pelanggan_id, tarif=excluded.tarif,
        status=excluded.status WHERE excluded.tanggal >= fakta.tanggal""")
        loaded = conn.execute("SELECT changes()").fetchone()[0]
        print(f"LOAD: UPSERT ke {table}, {loaded} baris insert/update; duplikat staging per trx_id disaring")
    conn.commit()
    count = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
    logger.info("LOAD selesai mode=%s tabel=%s baris=%d total=%d", mode, table, loaded, count)
    print(f"LOAD: total baris {table} sekarang {count}")


def run_stage(name, fn, logger):
    for attempt in range(1, 4):
        print(f"{name} percobaan {attempt}/3")
        logger.info("%s percobaan %d/3", name, attempt)
        try:
            fn()
            return True
        except Exception as exc:
            logger.exception("%s gagal pada percobaan %d/3: %s", name, attempt, exc)
            print(f"{name} gagal pada percobaan {attempt}: {exc}")
            if attempt < 3:
                logger.info("%s retry dijadwalkan", name)
                print(f"{name}: retry ke-{attempt}")
    logger.error("ALERT: %s gagal setelah 3 percobaan; pipeline dihentikan", name)
    print(f"ALERT: {name} gagal setelah 3 percobaan; pipeline dihentikan")
    return False


def main():
    parser = argparse.ArgumentParser(description="Simulasi pipeline BI lokal dengan SQLite")
    parser.add_argument("--gagal-transform", action="store_true", help="paksa tahap transform gagal")
    parser.add_argument("--mode", choices=TABLES, default="upsert", help="mode load target")
    parser.add_argument("--reset", action="store_true", help="kosongkan target load terpilih; staging tetap ada")
    args = parser.parse_args()
    logger = configure_logging()
    print(f"Mode load: {args.mode}" + (" (reset target)" if args.reset else ""))
    with sqlite3.connect(DB_PATH) as conn:
        initialize_database(conn)
        if args.reset:
            conn.execute(f"DELETE FROM {TABLES[args.mode]}")
            conn.commit()
            print(f"RESET: tabel {TABLES[args.mode]} dikosongkan; staging tidak dihapus")
        stages = [
            ("EXTRACT", lambda: stage_extract(conn, logger)),
            ("TRANSFORM", lambda: stage_transform(conn, logger, args.gagal_transform)),
            ("LOAD", lambda: stage_load(conn, logger, args.mode)),
        ]
        for name, fn in stages:
            if not run_stage(name, fn, logger):
                return 1
    print("PIPELINE selesai sukses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
