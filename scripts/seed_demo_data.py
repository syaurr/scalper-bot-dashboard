"""
scripts/seed_demo_data.py — Isi database demo dengan data contoh.

Mengambil sampel sesi dari data test (split_sesi.parquet + prediksi_test_per_model.csv)
dan memasukkannya ke tabel SESI, KEJADIAN, HASIL_DETEKSI.

Target sampel:
  - 280 sesi berlabel human
  -  40 sesi bot_level1
  -  40 sesi bot_level2
  -  40 sesi bot_level3
  Total sekitar 400 sesi

Aman dijalankan berulang: sesi yang sudah ada di DB akan dilewati.
Data dari upload manual tidak terpengaruh.

Jalankan:
    .venv\\Scripts\\python.exe scripts\\seed_demo_data.py
"""

from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, cast

# Pastikan root project masuk ke sys.path agar db.py bisa diimport
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd

from db import get_connection, init_db # type: ignore
from utils.klasifikasi import klasifikasi_skor as _klasifikasi  # type: ignore

# ---------------------------------------------------------------------------
# Konfigurasi path & target sampel
# ---------------------------------------------------------------------------
DATA_DIR = ROOT / "data" / "processed"
PARQUET  = DATA_DIR / "split_sesi.parquet"
PREDIKSI = DATA_DIR / "prediksi_test_per_model.csv"

TARGET_HUMAN       = 280
TARGET_PER_TINGKAT = 40   # untuk level1, level2, level3 masing-masing


SEED = 42

# Rentang waktu: sebarkan sesi ke 14 hari terakhir
NOW_UTC    = datetime.now(timezone.utc)
DATE_END   = NOW_UTC
DATE_START = NOW_UTC - timedelta(days=14)

def _fmt_id_sesi(n: int) -> str:
    return f"S{n:06d}"


def _fmt_id_kejadian(id_sesi: str, urutan: int) -> str:
    return f"{id_sesi}-{urutan:03d}"


def _fmt_id_hasil(n: int) -> str:
    return f"H{n:06d}"


def main() -> None:
    # ------------------------------------------------------------------
    # 0. Pastikan tabel sudah ada
    # ------------------------------------------------------------------
    init_db()
    print("Database schema OK.")

    # ------------------------------------------------------------------
    # 1. Baca data sumber
    # ------------------------------------------------------------------
    print(f"Membaca {PARQUET.name} ...")
    df_raw  = cast(pd.DataFrame, pd.read_parquet(PARQUET))
    df_test = cast(pd.DataFrame, df_raw[df_raw["split"] == "test"].copy())
    print(f"  Baris test: {len(df_test):,}")

    print(f"Membaca {PREDIKSI.name} ...")
    df_pred = cast(pd.DataFrame, pd.read_csv(PREDIKSI))

    required_cols = {"id_sesi", "skor_transformer", "latensi_ms", "tingkat_bot", "label_asli"}
    missing = required_cols - set(df_pred.columns)
    if missing:
        print(f"ERROR: Kolom tidak ditemukan di prediksi CSV: {missing}")
        sys.exit(1)

    # ------------------------------------------------------------------
    # 2. Cek id_sesi yang sudah ada di DB (hindari duplikat)
    # ------------------------------------------------------------------
    with get_connection() as conn:
        existing_rows  = conn.execute("SELECT id_sesi FROM SESI").fetchall()
        existing_ids   = {r[0] for r in existing_rows}
        basis_sesi     = conn.execute("SELECT COUNT(id_sesi) FROM SESI").fetchone()[0]
        basis_hasil    = conn.execute("SELECT COUNT(id_hasil) FROM HASIL_DETEKSI").fetchone()[0]

    print(f"Sudah ada {basis_sesi} sesi di DB (akan dilewati jika user_session sama).")

    # ------------------------------------------------------------------
    # 3. Kelompokkan prediksi per tingkat dan sampel
    # ------------------------------------------------------------------
    pred_human  = cast(pd.DataFrame, df_pred.loc[df_pred["tingkat_bot"] == "none"].copy())
    pred_level1 = cast(pd.DataFrame, df_pred.loc[df_pred["tingkat_bot"] == "level1"].copy())
    pred_level2 = cast(pd.DataFrame, df_pred.loc[df_pred["tingkat_bot"] == "level2"].copy())
    pred_level3 = cast(pd.DataFrame, df_pred.loc[df_pred["tingkat_bot"] == "level3"].copy())

    # Ambil set user_session yang sudah ada di DB (untuk skip duplikat user_session)
    with get_connection() as conn:
        existing_sessions = {r[0] for r in conn.execute("SELECT user_session FROM SESI").fetchall()}

    rng = random.Random(SEED)

    def _sample(pool: pd.DataFrame, n: int) -> list[str]:
        candidates = [s for s in pool["id_sesi"].tolist() if s not in existing_sessions]
        rng.shuffle(candidates)
        return candidates[:n]

    sampled_human  = _sample(pred_human,  TARGET_HUMAN)
    sampled_level1 = _sample(pred_level1, TARGET_PER_TINGKAT)
    sampled_level2 = _sample(pred_level2, TARGET_PER_TINGKAT)
    sampled_level3 = _sample(pred_level3, TARGET_PER_TINGKAT)

    all_sampled = sampled_human + sampled_level1 + sampled_level2 + sampled_level3
    print(
        f"Akan diinsert: {len(sampled_human)} human, "
        f"{len(sampled_level1)} level1, "
        f"{len(sampled_level2)} level2, "
        f"{len(sampled_level3)} level3 "
        f"=> total {len(all_sampled)} sesi"
    )

    if not all_sampled:
        print("Tidak ada sesi baru yang bisa diinsert. Script selesai.")
        return

    # ------------------------------------------------------------------
    # 4. Ambil baris event dari parquet untuk sesi yang disampel
    # ------------------------------------------------------------------
    set_sampled = set(all_sampled)
    df_events   = cast(pd.DataFrame, df_test.loc[df_test["user_session"].isin(list(set_sampled))].copy()) # type: ignore
    df_events   = cast(pd.DataFrame, df_events.sort_values(["user_session", "event_time"])) # type: ignore

    # Konversi event_time ke string, SEKALIGUS geser ke rentang 14 hari terakhir
    # Setiap user_session mendapat offset acak (menit) dalam [0, 14 hari]
    rng_time = random.Random(SEED + 99)  # RNG terpisah agar tidak ganggu sampling

    # Buat dict {user_session: offset_timedelta}
    window_seconds = int((DATE_END - DATE_START).total_seconds())
    session_offset: dict[str, timedelta] = {
        us: timedelta(seconds=rng_time.randint(0, window_seconds))
        for us in set_sampled
    }

    def _shift_time(row_session: str, original_time) -> str:
        """Geser waktu original ke rentang 14 hari terakhir."""
        try:
            orig = pd.Timestamp(original_time)
            if orig.tzinfo is None:
                orig = orig.tz_localize("UTC")
            # Hitung offset dari awal sesi (jaga urutan relatif antar event)
            new_ts = DATE_START + session_offset[row_session] + timedelta(
                seconds=(orig - orig.normalize()).total_seconds() # type: ignore
            )
            return new_ts.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return (DATE_START + session_offset.get(row_session, timedelta(0))).strftime("%Y-%m-%d %H:%M:%S")

    df_events["event_time_str"] = [
        _shift_time(str(row["user_session"]), row["event_time"])
        for _, row in df_events.iterrows()
    ]

    sesi_events: dict[str, pd.DataFrame] = {
        str(us): cast(pd.DataFrame, grp) for us, grp in df_events.groupby("user_session", sort=False)
    }

    # Lookup prediksi per user_session (id_sesi di CSV == user_session)
    pred_lookup = df_pred.set_index("id_sesi")

    # ------------------------------------------------------------------
    # 5. Insert ke DB
    # ------------------------------------------------------------------
    n_sesi_inserted      = 0
    n_kejadian_inserted  = 0
    n_hasil_inserted     = 0
    n_skip               = 0

    with get_connection() as conn:
        for offset, user_session_str in enumerate(all_sampled):
            sesi_no  = basis_sesi + 1 + offset
            id_sesi  = _fmt_id_sesi(sesi_no)
            id_hasil = _fmt_id_hasil(basis_hasil + 1 + offset)

            grp = sesi_events.get(user_session_str)
            if grp is None or grp.empty:
                print(f"  SKIP {user_session_str}: tidak ada event di parquet")
                n_skip += 1
                continue

            # waktu_mulai pakai waktu yang sudah digeser
            waktu_mulai     = grp.iloc[0]["event_time_str"]
            jumlah_kejadian = len(grp)

            # Insert SESI
            conn.execute(
                "INSERT OR IGNORE INTO SESI (id_sesi, user_session, jumlah_kejadian, waktu_mulai)"
                " VALUES (?, ?, ?, ?)",
                (id_sesi, user_session_str, jumlah_kejadian, waktu_mulai),
            )
            n_sesi_inserted += 1

            # Insert KEJADIAN
            for urutan, (_, ev_row) in enumerate(grp.iterrows(), start=1):
                id_kej = _fmt_id_kejadian(id_sesi, urutan)
                conn.execute(
                    "INSERT OR IGNORE INTO KEJADIAN"
                    " (id_kejadian, id_sesi, event_time, event_type, jeda_detik)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (
                        id_kej,
                        id_sesi,
                        ev_row["event_time_str"],
                        ev_row.get("event_type", ""),
                        float(ev_row["jeda_detik"]) if pd.notna(ev_row.get("jeda_detik")) else 0.0, # type: ignore
                    ),
                )
                n_kejadian_inserted += 1

            # Insert HASIL_DETEKSI dari skor_transformer
            if user_session_str in pred_lookup.index:
                pred_row    = pred_lookup.loc[user_session_str]
                skor        = float(pred_row["skor_transformer"]) # type: ignore
                latensi_ms  = float(pred_row["latensi_ms"]) # type: ignore
                klasifikasi = _klasifikasi(skor)
            else:
                skor        = 0.0
                latensi_ms  = 0.0
                klasifikasi = "manusia"

            conn.execute(
                "INSERT OR IGNORE INTO HASIL_DETEKSI"
                " (id_hasil, id_sesi, skor, klasifikasi, latensi_ms)"
                " VALUES (?, ?, ?, ?, ?)",
                (id_hasil, id_sesi, skor, klasifikasi, latensi_ms),
            )
            n_hasil_inserted += 1

        conn.commit()

    # ------------------------------------------------------------------
    # 6. Laporan akhir
    # ------------------------------------------------------------------
    print()
    print("=" * 50)
    print(f"  SESI          : +{n_sesi_inserted} baris diinsert")
    print(f"  KEJADIAN      : +{n_kejadian_inserted} baris diinsert")
    print(f"  HASIL_DETEKSI : +{n_hasil_inserted} baris diinsert")
    if n_skip:
        print(f"  Dilewati      : {n_skip} sesi (tidak ada event di parquet)")
    print("=" * 50)
    print("Seed selesai.")


if __name__ == "__main__":
    main()
