"""
db.py — Setup koneksi SQLite dan inisialisasi skema tabel.
Jalankan modul ini langsung untuk membuat tabel jika belum ada.
"""

import sqlite3
from pathlib import Path

# Path ke file database SQLite
DB_PATH = Path(__file__).parent / "scalper_bot.db"


def get_connection() -> sqlite3.Connection:
    """
    Membuka dan mengembalikan koneksi SQLite ke database utama.
    Row factory diset ke sqlite3.Row agar kolom dapat diakses by-name.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """
    Membuat tabel-tabel yang dibutuhkan jika belum ada.
    Aman dipanggil berulang kali (idempotent).

    Tabel:
      - SESI           : Rekaman sesi pengguna
      - KEJADIAN       : Rekaman event per sesi
      - HASIL_DETEKSI  : Hasil prediksi model per sesi
    """
    ddl = """
    CREATE TABLE IF NOT EXISTS SESI (
        id_sesi       TEXT PRIMARY KEY,   -- Pola: S000001
        user_session  TEXT,
        jumlah_kejadian INTEGER,
        waktu_mulai   DATETIME
    );

    CREATE TABLE IF NOT EXISTS KEJADIAN (
        id_kejadian  TEXT PRIMARY KEY,    -- Pola: S000001-001
        id_sesi      TEXT REFERENCES SESI(id_sesi),
        event_time   DATETIME,
        event_type   TEXT,
        jeda_detik   REAL
    );

    CREATE TABLE IF NOT EXISTS HASIL_DETEKSI (
        id_hasil      TEXT PRIMARY KEY,   -- Pola: H000001
        id_sesi       TEXT REFERENCES SESI(id_sesi),
        skor          REAL,
        klasifikasi   TEXT,
        latensi_ms    REAL
    );
    """
    with get_connection() as conn:
        conn.executescript(ddl)


if __name__ == "__main__":
    init_db()
    print(f"Database siap di: {DB_PATH.resolve()}")
