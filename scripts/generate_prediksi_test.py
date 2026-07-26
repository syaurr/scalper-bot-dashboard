"""
scripts/generate_prediksi_test.py -- Generate prediksi mentah per model untuk data uji.

Membaca data dari data/processed/split_sesi.parquet (sumber ground-truth v2),
memfilter hanya sesi split="test" (~48.352 sesi unik), menjalankan inferensi
keempat model (Transformer, LSTM, GRU, XGBoost), mengukur latensi per model,
dan menyimpan hasilnya ke data/processed/prediksi_test_per_model.csv.

Jalankan sekali dari root project:
    .venv\Scripts\python.exe scripts\generate_prediksi_test.py

Kolom output CSV:
    id_sesi, label_asli (0/1), tingkat_bot (none/level1/level2/level3),
    skor_transformer, skor_lstm, skor_gru, skor_xgboost,
    latensi_ms (transformer), latensi_lstm_ms, latensi_gru_ms, latensi_xgboost_ms
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
import pandas as pd
import torch

# pyrefly: ignore [missing-import]
from model_loader import load_model, load_tokenizer
# pyrefly: ignore [missing-import]
from src.features import bangun_matriks_fitur

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
PROCESSED_DIR   = PROJECT_ROOT / "data" / "processed"
SPLIT_PATH      = PROCESSED_DIR / "split_sesi.parquet"
LABELED_PATH    = PROCESSED_DIR / "labeled_sessions.parquet"
OUTPUT_PATH     = PROCESSED_DIR / "prediksi_test_per_model.csv"

# ---------------------------------------------------------------------------
# Kolom fitur XGBoost
# ---------------------------------------------------------------------------
_FITUR_XGB = [
    "jumlah_event", "rata_jeda", "std_jeda", "min_jeda", "maks_jeda",
    "jumlah_kategori_unik", "rata_harga", "std_harga",
    "rasio_view", "rasio_cart", "rasio_purchase", "durasi_sesi",
]


# ---------------------------------------------------------------------------
# Peta label raw -> (label_asli int, tingkat_bot str)
# ---------------------------------------------------------------------------
def _parse_label(raw: str) -> tuple[int, str]:
    """Konversi string label ke (label_asli 0/1, tingkat_bot str)."""
    # pyrefly: ignore [unnecessary-type-conversion]
    raw = str(raw).strip().lower()
    if raw == "human":
        return 0, "none"
    elif raw == "bot_level1":
        return 1, "level1"
    elif raw == "bot_level2":
        return 1, "level2"
    elif raw == "bot_level3":
        return 1, "level3"
    else:
        # Fallback: jika ada label tidak dikenal, anggap bot level1
        return 1, "level1"


# ---------------------------------------------------------------------------
# Inferensi PyTorch
# ---------------------------------------------------------------------------
def infer_pytorch(model, tokens: dict) -> float:
    aksi     = torch.tensor(tokens["jenis_aksi"],      dtype=torch.long).unsqueeze(0)
    jeda     = torch.tensor(tokens["jeda_waktu"],      dtype=torch.long).unsqueeze(0)
    kategori = torch.tensor(tokens["kategori_produk"], dtype=torch.long).unsqueeze(0)
    harga    = torch.tensor(tokens["tingkat_harga"],   dtype=torch.long).unsqueeze(0)
    with torch.no_grad():
        logit = model(aksi, jeda, kategori, harga)
    return float(torch.sigmoid(logit).item())


def infer_pytorch_timed(model, tokens: dict) -> tuple[float, float]:
    t0   = time.perf_counter()
    skor = infer_pytorch(model, tokens)
    return skor, (time.perf_counter() - t0) * 1000.0


# ---------------------------------------------------------------------------
# Inferensi XGBoost
# ---------------------------------------------------------------------------
# Fitur dihitung secara batch sebelum loop sesi untuk menghindari 
# bug pengubahan fitur per-sesi (seperti fillna) dan meningkatkan performa.



# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------
def main() -> None:
    print("=" * 60)
    print("  generate_prediksi_test.py  (v2 — sumber: parquet)")
    print("=" * 60)

    # ------------------------------------------------------------------
    # [0] Tampilkan ringkasan kolom parquet supaya mudah di-debug
    # ------------------------------------------------------------------
    print("\n[0/5] Inspeksi file parquet ...")

    print(f"\n  >> {SPLIT_PATH.name}")
    df_split_raw = pd.read_parquet(SPLIT_PATH)
    print(f"     Kolom  : {df_split_raw.columns.tolist()}")
    print(f"     Shape  : {df_split_raw.shape}")
    print(f"     Head :\n{df_split_raw.head(3).to_string()}")

    print(f"\n  >> {LABELED_PATH.name}")
    df_label_raw = pd.read_parquet(LABELED_PATH)
    print(f"     Kolom  : {df_label_raw.columns.tolist()}")
    print(f"     Shape  : {df_label_raw.shape}")
    print(f"     Head :\n{df_label_raw.head(3).to_string()}")

    # ------------------------------------------------------------------
    # [1] Muat model & tokenizer
    # ------------------------------------------------------------------
    print("\n[1/5] Memuat model dan tokenizer ...")
    tokenizer  = load_tokenizer()
    model_tf   = load_model("transformer")
    model_lstm = load_model("lstm")
    model_gru  = load_model("gru")
    model_xgb  = load_model("xgboost")
    print("      OK — keempat model berhasil dimuat")

    # ------------------------------------------------------------------
    # [2] Filter data test dari split_sesi.parquet
    # ------------------------------------------------------------------
    print("\n[2/5] Memfilter data test dari split_sesi.parquet ...")

    # split_sesi sudah memiliki kolom 'split' — gunakan langsung
    df_test_events = df_split_raw[df_split_raw["split"] == "test"].copy()

    n_sesi_unik = df_test_events["user_session"].nunique()
    print(f"      Event test   : {len(df_test_events):,}")
    print(f"      Sesi unik    : {n_sesi_unik:,}")
    print(f"      Label counts : {df_test_events.groupby('user_session')['label'].first().value_counts().to_dict()}")

    if n_sesi_unik == 0:
        print("\nERROR: Tidak ada sesi test ditemukan.")
        sys.exit(1)

    # Ambil label per sesi (ambil nilai pertama — semua event dalam satu sesi sama)
    label_per_sesi = (
        df_test_events.groupby("user_session")["label"]
        .first()
        .reset_index()
        .rename(columns={"user_session": "id_sesi", "label": "label_raw"})
    )
    
    # Pre-compute lookup dict
    label_lookup = dict(zip(label_per_sesi["id_sesi"], label_per_sesi["label_raw"]))

    # ------------------------------------------------------------------
    # [3] Inferensi seluruh sesi test
    # ------------------------------------------------------------------
    print("\n[3/5] Menjalankan inferensi ...")

    # Pre-compute fitur XGBoost untuk semua sesi (batch)
    # Ini menyelesaikan bug di mana `df_sesi` yang sudah diubah (seperti fillna)
    # masuk ke ekstrak_fitur_sesi sehingga mengacaukan statistik (rata_jeda, min_jeda, dll).
    print("      >> Membangun matriks fitur XGBoost secara batch...")
    fitur_xgb_all = bangun_matriks_fitur(df_test_events)
    fitur_xgb_all.set_index("user_session", inplace=True)
    print("      >> Selesai membangun matriks fitur.")

    baris    = []
    sesi_ids = label_per_sesi["id_sesi"].tolist()
    n_total  = len(sesi_ids)

    # Group dataframe to avoid repetitive filtering
    grouped = dict(tuple(df_test_events.groupby("user_session")))

    for idx, id_sesi in enumerate(sesi_ids):
        df_sesi = grouped.get(id_sesi)
        if df_sesi is None or df_sesi.empty:
            continue

        df_sesi = df_sesi.copy()
        
        # Pastikan event_time bertipe datetime
        df_sesi["event_time"] = pd.to_datetime(df_sesi["event_time"], errors="coerce", utc=True)

        # Kolom tambahan yang dibutuhkan tokenizer (sudah ada di parquet)
        df_sesi["jeda_detik"]    = df_sesi["jeda_detik"].fillna(0.0)
        if "category_code" not in df_sesi.columns:
            df_sesi["category_code"] = "unknown"
        df_sesi["category_code"] = df_sesi["category_code"].fillna("unknown")
        if "price" not in df_sesi.columns:
            df_sesi["price"] = 0.0
        df_sesi["price"] = df_sesi["price"].fillna(0.0)
        df_sesi["id_sesi"]       = id_sesi  # untuk infer_xgboost

        # Tokenisasi
        tokens = tokenizer.encode_session(df_sesi)

        # Inferensi keempat model
        skor_tf,   lat_tf   = infer_pytorch_timed(model_tf,   tokens)
        skor_lstm, lat_lstm = infer_pytorch_timed(model_lstm, tokens)
        skor_gru,  lat_gru  = infer_pytorch_timed(model_gru,  tokens)
        
        # XGBoost (Ambil fitur yang sudah di pre-compute)
        t0_xgb = time.perf_counter()
        try:
            if id_sesi in fitur_xgb_all.index:
                row_xgb = fitur_xgb_all.loc[[id_sesi]]
                X_xgb = row_xgb[_FITUR_XGB]
                skor_xgb = float(model_xgb.predict_proba(X_xgb)[0, 1])
            else:
                skor_xgb = float("nan")
        except Exception:
            skor_xgb = float("nan")
        lat_xgb = (time.perf_counter() - t0_xgb) * 1000.0

        # Ground-truth dari parquet
        label_raw = label_lookup[id_sesi]
        label_asli, tingkat_bot = _parse_label(label_raw)

        baris.append({
            "id_sesi":            id_sesi,
            "label_asli":         label_asli,
            "tingkat_bot":        tingkat_bot,
            "skor_transformer":   round(skor_tf,   6),
            "skor_lstm":          round(skor_lstm, 6),
            "skor_gru":           round(skor_gru,  6),
            "skor_xgboost":       round(skor_xgb,  6) if not np.isnan(skor_xgb) else None,
            "latensi_ms":         round(lat_tf,   4),
            "latensi_lstm_ms":    round(lat_lstm, 4),
            "latensi_gru_ms":     round(lat_gru,  4),
            "latensi_xgboost_ms": round(lat_xgb,  4),
        })

        if (idx + 1) % 500 == 0 or idx + 1 == n_total:
            persen = (idx + 1) / n_total * 100
            print(f"      {idx + 1:,}/{n_total:,} ({persen:.1f}%)")

    if not baris:
        print("\nERROR: Tidak ada sesi dengan data kejadian.")
        sys.exit(1)

    # ------------------------------------------------------------------
    # [4] Simpan CSV
    # ------------------------------------------------------------------
    print("\n[4/5] Menyimpan hasil ...")
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    df_out = pd.DataFrame(baris)
    df_out.to_csv(OUTPUT_PATH, index=False)
    print(f"      Disimpan ke: {OUTPUT_PATH}")

    # ------------------------------------------------------------------
    # [5] Verifikasi distribusi
    # ------------------------------------------------------------------
    print("\n[5/5] Verifikasi distribusi ...")
    print(f"\n  label_asli value_counts:\n{df_out['label_asli'].value_counts().to_string()}")
    print(f"\n  tingkat_bot value_counts:\n{df_out['tingkat_bot'].value_counts().to_string()}")

    n_bot   = int(df_out["label_asli"].sum())
    n_total = len(df_out)
    print(f"\n{'='*60}")
    print(f"  Selesai!")
    print(f"  Sesi total       : {n_total:,}")
    print(f"  Bot              : {n_bot:,}")
    print(f"  Manusia          : {n_total - n_bot:,}")
    print(f"  Latensi TF rata2 : {df_out['latensi_ms'].mean():.2f} ms")
    print(f"{'='*60}\n")


if __name__ == "__main__":
    main()
