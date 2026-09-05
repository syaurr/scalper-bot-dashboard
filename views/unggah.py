"""
pages/unggah.py — Halaman unggah dan proses data sesi clickstream.

Alur:
  1. Terima file CSV / Parquet via st.file_uploader
  2. Validasi kolom minimal yang wajib ada
  3. Tombol "Proses":
       a. Sesionisasi: groupby user_session, sort event_time
       b. Hitung jeda_detik (selisih event_time antar-kejadian dalam sesi)
       c. Muat tokenizer training via model_loader.load_tokenizer()
       d. Muat model aktif via model_loader.load_model()
       e. Inferensi per sesi → skor, klasifikasi, latensi_ms
  4. Simpan ke SQLite (SESI, KEJADIAN, HASIL_DETEKSI) via db.get_connection()
  5. Tampilkan ringkasan hasil

Logika di src/ tidak diubah — hanya dipanggil.
"""

from __future__ import annotations

import time
import uuid
from io import StringIO
from typing import TYPE_CHECKING

import pandas as pd
import streamlit as st

import model_loader
from db import get_connection
from utils.style import page_header
from utils import pengaturan as _pengaturan_utils
from utils.klasifikasi import AMBANG_BOT, AMBANG_TINJAU, klasifikasi_skor as _klasifikasi

if TYPE_CHECKING:
    from src.tokenizer import Tokenizer

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------

KOLOM_WAJIB: list[str] = [
    "user_session",
    "event_time",
    "event_type",
    "product_id",
    "category_code",
    "brand",
    "price",
]


MODEL_DEFAULT: str = "transformer"


# ---------------------------------------------------------------------------
# ID generators — berbasis counter terbesar yang sudah ada di DB
# ---------------------------------------------------------------------------

def _next_id_sesi() -> str:
    """Menghasilkan id_sesi berikutnya (S000001, S000002, …)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM SESI"
        ).fetchone()
    urutan = (row["n"] if row else 0) + 1
    return f"S{urutan:06d}"


def _id_sesi_ke_n(offset: int) -> str:
    """id_sesi ke-(basis + offset) dimana basis = jumlah sesi saat ini."""
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM SESI").fetchone()
    basis = (row["n"] if row else 0)
    return f"S{basis + offset:06d}"


def _next_id_hasil() -> str:
    """Menghasilkan id_hasil berikutnya (H000001, H000002, …)."""
    with get_connection() as conn:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM HASIL_DETEKSI"
        ).fetchone()
    urutan = (row["n"] if row else 0) + 1
    return f"H{urutan:06d}"


def _id_hasil_ke_n(offset: int) -> str:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS n FROM HASIL_DETEKSI").fetchone()
    basis = (row["n"] if row else 0)
    return f"H{basis + offset:06d}"


# ---------------------------------------------------------------------------
# Pembacaan file
# ---------------------------------------------------------------------------

def _baca_file(berkas) -> pd.DataFrame | None:
    """
    Membaca file CSV atau Parquet dari objek UploadedFile Streamlit.
    Mengembalikan DataFrame atau None bila gagal, dengan pesan error ke UI.
    """
    nama = berkas.name.lower()
    try:
        if nama.endswith(".csv"):
            df = pd.read_csv(berkas)
        elif nama.endswith(".parquet"):
            df = pd.read_parquet(berkas)
        else:
            st.error(
                f"Format file **{berkas.name}** tidak didukung. "
                "Gunakan **.csv** atau **.parquet**."
            )
            return None
    except Exception as exc:  # noqa: BLE001
        st.error(f"Gagal membaca file: {exc}")
        return None

    if df.empty:
        st.error("File yang diunggah kosong (tidak ada baris data).")
        return None

    return df


# ---------------------------------------------------------------------------
# Validasi kolom
# ---------------------------------------------------------------------------

def _validasi_kolom(df: pd.DataFrame) -> list[str]:
    """Mengembalikan daftar kolom wajib yang hilang."""
    return [k for k in KOLOM_WAJIB if k not in df.columns]


# ---------------------------------------------------------------------------
# Sesionisasi + hitung jeda_detik
# ---------------------------------------------------------------------------

def _sesionisasi(df: pd.DataFrame) -> pd.DataFrame:
    """
    Konversi event_time ke datetime, sort per sesi, hitung jeda_detik.
    jeda_detik baris pertama tiap sesi = 0.
    Logika ini adalah glue layer — bukan logika baru src/.
    """
    df = df.copy()
    df["event_time"] = pd.to_datetime(df["event_time"], errors="coerce")

    # Hapus baris dengan event_time tidak valid
    n_invalid = df["event_time"].isna().sum()
    if n_invalid:
        st.warning(
            f"{n_invalid} baris memiliki `event_time` tidak valid dan diabaikan."
        )
        df = df.dropna(subset=["event_time"])

    # Urutkan per sesi lalu per waktu
    df = df.sort_values(["user_session", "event_time"]).reset_index(drop=True)

    # Hitung jeda_detik: selisih ke event sebelumnya dalam sesi yang sama
    df["jeda_detik"] = (
        df.groupby("user_session")["event_time"]
        .diff()
        / pd.Timedelta(seconds=1)
    ).fillna(0.0)

    return df


# ---------------------------------------------------------------------------
# Inferensi per sesi (model PyTorch)
# ---------------------------------------------------------------------------

def _inferensi_torch(
    model,
    tokenizer: Tokenizer,
    df_sesi: pd.DataFrame,
) -> tuple[float, str, float]:
    """
    Menjalankan inferensi satu sesi dengan model PyTorch.

    Kembalian
    ---------
    (skor, klasifikasi, latensi_ms)
    """
    import torch  # noqa: PLC0415

    encoded = tokenizer.encode_session(df_sesi)

    # Bungkus tiap array menjadi tensor [1, MAXLEN]
    aksi      = torch.tensor(encoded["jenis_aksi"],       dtype=torch.long).unsqueeze(0)
    jeda      = torch.tensor(encoded["jeda_waktu"],       dtype=torch.long).unsqueeze(0)
    kategori  = torch.tensor(encoded["kategori_produk"],  dtype=torch.long).unsqueeze(0)
    harga     = torch.tensor(encoded["tingkat_harga"],    dtype=torch.long).unsqueeze(0)

    model.eval()
    t0 = time.perf_counter()
    with torch.no_grad():
        logit = model(aksi, jeda, kategori, harga)
        skor = torch.sigmoid(logit).item()
    latensi_ms = (time.perf_counter() - t0) * 1000.0

    klasifikasi = _klasifikasi(skor)
    return skor, klasifikasi, latensi_ms


# ---------------------------------------------------------------------------
# Inferensi per sesi (model XGBoost)
# ---------------------------------------------------------------------------

def _inferensi_xgboost(
    model,
    df_sesi: pd.DataFrame,
) -> tuple[float, str, float]:
    """
    Menjalankan inferensi satu sesi dengan XGBClassifier sklearn.
    Menggunakan src.features.ekstrak_fitur_sesi untuk membuat vektor fitur,
    lalu memanggil model.predict_proba(X)[:, 1] sesuai API sklearn.
    """
    from src.features import ekstrak_fitur_sesi  # noqa: PLC0415

    fitur = ekstrak_fitur_sesi(df_sesi)
    # Buat DataFrame satu baris; kolom numerik saja
    fitur_df = pd.DataFrame([fitur]).select_dtypes(include="number")

    t0 = time.perf_counter()
    proba = model.predict_proba(fitur_df)[:, 1]
    latensi_ms = (time.perf_counter() - t0) * 1000.0

    skor = float(proba[0])
    klasifikasi = _klasifikasi(skor)
    return skor, klasifikasi, latensi_ms


# ---------------------------------------------------------------------------
# Simpan ke SQLite
# ---------------------------------------------------------------------------

def _simpan_ke_db(
    df_all: pd.DataFrame,
    hasil_per_sesi: list[dict],
    basis_sesi: int,
    basis_hasil: int,
) -> None:
    """
    Insert SESI, KEJADIAN, HASIL_DETEKSI ke database.
    basis_sesi / basis_hasil = jumlah baris yang sudah ada sebelum proses ini,
    digunakan untuk menghasilkan ID yang benar-benar unik dalam satu batch.
    """
    with get_connection() as conn:
        for offset, hasil in enumerate(hasil_per_sesi, start=1):
            id_sesi  = f"S{basis_sesi  + offset:06d}"
            id_hasil = f"H{basis_hasil + offset:06d}"
            sesi_str = hasil["user_session"]

            df_sesi = df_all[df_all["user_session"] == sesi_str]

            # --- SESI ---
            conn.execute(
                """
                INSERT OR IGNORE INTO SESI
                    (id_sesi, user_session, jumlah_kejadian, waktu_mulai)
                VALUES (?, ?, ?, ?)
                """,
                (
                    id_sesi,
                    sesi_str,
                    len(df_sesi),
                    str(df_sesi["event_time"].min()),
                ),
            )

            # --- KEJADIAN ---
            for urut, (_, baris) in enumerate(df_sesi.iterrows(), start=1):
                id_kejadian = f"{id_sesi}-{urut:03d}"
                conn.execute(
                    """
                    INSERT OR IGNORE INTO KEJADIAN
                        (id_kejadian, id_sesi, event_time, event_type, jeda_detik)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        id_kejadian,
                        id_sesi,
                        str(baris["event_time"]),
                        str(baris.get("event_type", "")),
                        float(baris.get("jeda_detik", 0.0)),
                    ),
                )

            # --- HASIL_DETEKSI ---
            conn.execute(
                """
                INSERT OR IGNORE INTO HASIL_DETEKSI
                    (id_hasil, id_sesi, skor, klasifikasi, latensi_ms)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    id_hasil,
                    id_sesi,
                    hasil["skor"],
                    hasil["klasifikasi"],
                    hasil["latensi_ms"],
                ),
            )

        conn.commit()


# ---------------------------------------------------------------------------
# Pipeline utama (dipanggil tombol "Proses")
# ---------------------------------------------------------------------------

def _jalankan_proses(df_raw: pd.DataFrame) -> None:
    """Menjalankan seluruh pipeline sesionisasi → tokenisasi → inferensi → simpan."""

    # 1. Sesionisasi + jeda_detik
    with st.spinner("Sesionisasi dan perhitungan jeda waktu…"):
        df = _sesionisasi(df_raw)

    sesi_list = df["user_session"].unique().tolist()
    n_sesi = len(sesi_list)
    st.info(f"Ditemukan **{n_sesi}** sesi unik dalam file.")

    # 2. Muat tokenizer dari disk (fit dari data training, bukan dari upload)
    with st.spinner("Memuat tokenizer…"):
        try:
            tokenizer = model_loader.load_tokenizer()
        except FileNotFoundError as exc:
            st.error(
                f"Tokenizer tidak ditemukan.\n\n{exc}\n\n"
                "Pastikan file **models/tokenizer.pkl** sudah di-generate saat training."
            )
            return
        except Exception as exc:  # noqa: BLE001
            st.error(f"Gagal memuat tokenizer: {exc}")
            return

    # 3. Muat model
    nama_model: str = _pengaturan_utils.get_model_aktif()
    st.session_state["model_aktif"] = nama_model
    with st.spinner(f"Memuat model **{nama_model}**…"):
        try:
            model = model_loader.load_model(nama_model)
        except FileNotFoundError as exc:
            st.error(
                f"Checkpoint model tidak ditemukan.\n\n{exc}\n\n"
                "Pastikan file checkpoint ada di folder **models/** lalu coba lagi."
            )
            return
        except Exception as exc:  # noqa: BLE001
            st.error(f"Gagal memuat model: {exc}")
            return

    # Tentukan backend inferensi dari tipe objek model
    is_xgboost = type(model).__module__.startswith("xgboost")

    # 4. Catat basis ID sebelum insert agar satu-batch konsisten
    with get_connection() as conn:
        basis_sesi  = conn.execute("SELECT COUNT(*) AS n FROM SESI").fetchone()["n"]
        basis_hasil = conn.execute("SELECT COUNT(*) AS n FROM HASIL_DETEKSI").fetchone()["n"]

    # 5. Inferensi per sesi
    hasil_per_sesi: list[dict] = []
    progress = st.progress(0, text="Inferensi sesi…")

    for i, sesi_str in enumerate(sesi_list):
        df_sesi: pd.DataFrame = df.loc[df["user_session"] == sesi_str]
        try:
            if is_xgboost:
                skor, klasifikasi, latensi_ms = _inferensi_xgboost(model, df_sesi)
            else:
                skor, klasifikasi, latensi_ms = _inferensi_torch(
                    model, tokenizer, df_sesi
                )
        except Exception as exc:  # noqa: BLE001
            st.warning(
                f"Sesi **{sesi_str}** dilewati karena error inferensi: {exc}"
            )
            continue

        hasil_per_sesi.append(
            {
                "user_session": sesi_str,
                "skor": skor,
                "klasifikasi": klasifikasi,
                "latensi_ms": latensi_ms,
            }
        )
        progress.progress((i + 1) / n_sesi, text=f"Sesi {i+1}/{n_sesi}…")

    progress.empty()

    if not hasil_per_sesi:
        st.error("Tidak ada sesi yang berhasil diproses. Periksa log di atas.")
        return

    # 6. Simpan ke DB
    with st.spinner("Menyimpan hasil ke database…"):
        try:
            _simpan_ke_db(df, hasil_per_sesi, basis_sesi, basis_hasil)
        except Exception as exc:  # noqa: BLE001
            st.error(f"Gagal menyimpan ke database: {exc}")
            return

    # 7. Ringkasan
    n_berhasil = len(hasil_per_sesi)
    n_bot      = sum(1 for h in hasil_per_sesi if h["klasifikasi"] == "bot")
    n_manusia  = n_berhasil - n_bot

    st.success("Proses selesai!")
    st.divider()
    st.subheader("Ringkasan Hasil")

    from utils.style import badge, card  # noqa: PLC0415

    # --- Tiga kartu bento ringkasan ---
    html_grid = (
        '<div class="bento-grid">'
        + card(
            judul="Sesi Diproses",
            nilai=f"{n_berhasil:,}",
            ukuran="utama",
        )
        + card(
            judul="Terklasifikasi Bot",
            nilai=f"{n_bot:,}",
            subteks=badge("Bot", "bot") if n_bot > 0 else None,
            ukuran="sekunder",
        )
        + card(
            judul="Terklasifikasi Manusia",
            nilai=f"{n_manusia:,}",
            subteks=badge("Manusia", "manusia") if n_manusia > 0 else None,
            ukuran="sekunder",
        )
        + '</div>'
    )
    st.markdown(html_grid, unsafe_allow_html=True)

    st.divider()

    # --- Tabel per sesi: kolom Klasifikasi pakai badge ---
    df_ringkasan = pd.DataFrame(hasil_per_sesi)[
        ["user_session", "skor", "klasifikasi", "latensi_ms"]
    ]
    df_ringkasan["skor"]       = df_ringkasan["skor"].round(4)
    df_ringkasan["latensi_ms"] = df_ringkasan["latensi_ms"].round(2)

    # Buat kolom badge HTML (ditampilkan via st.write bukan st.dataframe
    # karena dataframe Streamlit tidak merender HTML inline)
    baris_html = []
    for _, baris in df_ringkasan.iterrows():
        jenis = baris["klasifikasi"].lower() if baris["klasifikasi"] in ("bot", "manusia") else "netral"
        baris_html.append(
            f"<tr>"
            f"<td style='padding:8px 12px;color:var(--text-primary);'>{baris['user_session']}</td>"
            f"<td style='padding:8px 12px;color:var(--text-primary);font-variant-numeric:tabular-nums;'>{baris['skor']:.4f}</td>"
            f"<td style='padding:8px 12px;'>{badge(baris['klasifikasi'].capitalize(), jenis)}</td>"
            f"<td style='padding:8px 12px;color:var(--text-primary);font-variant-numeric:tabular-nums;'>{baris['latensi_ms']:.2f}</td>"
            f"</tr>"
        )

    tabel_html = (
        '<div class="bento" style="overflow-x:auto;">'
        '<table style="width:100%;border-collapse:collapse;font-family:Inter,sans-serif;">'
        '<thead>'
        '<tr style="border-bottom:1px solid var(--border-surface);">'
        '<th style="padding:8px 12px;text-align:left;color:var(--text-secondary);font-weight:600;font-size:0.8rem;text-transform:uppercase;">Sesi</th>'
        '<th style="padding:8px 12px;text-align:left;color:var(--text-secondary);font-weight:600;font-size:0.8rem;text-transform:uppercase;">Skor</th>'
        '<th style="padding:8px 12px;text-align:left;color:var(--text-secondary);font-weight:600;font-size:0.8rem;text-transform:uppercase;">Klasifikasi</th>'
        '<th style="padding:8px 12px;text-align:left;color:var(--text-secondary);font-weight:600;font-size:0.8rem;text-transform:uppercase;">Latensi (ms)</th>'
        '</tr>'
        '</thead>'
        '<tbody>'
        + "".join(baris_html)
        + '</tbody>'
        '</table>'
        '</div>'
    )
    st.markdown(tabel_html, unsafe_allow_html=True)



# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def render() -> None:
    """Render halaman Unggah — dipanggil oleh app.py."""

    st.markdown(
        page_header("Unggah Data Sesi", "Deteksi scalper bot dari data clickstream"),
        unsafe_allow_html=True,
    )
    st.caption(
        "Unggah file CSV atau Parquet berisi data clickstream mentah, "
        "lalu klik **Proses** untuk menjalankan deteksi scalper bot."
    )
    st.divider()

    # --- Uploader ---
    berkas = st.file_uploader(
        "Pilih file CSV atau Parquet",
        type=["csv", "parquet"],
        accept_multiple_files=False,
        help=(
            f"Kolom wajib: `{'`, `'.join(KOLOM_WAJIB)}`\n\n"
            "File bisa berisi banyak sesi sekaligus."
        ),
    )

    if berkas is None:
        st.info("Belum ada file dipilih. Gunakan widget di atas untuk mengunggah.")
        return

    # --- Baca file ---
    df_raw = _baca_file(berkas)
    if df_raw is None:
        return  # pesan error sudah ditampilkan di dalam _baca_file

    # --- Validasi kolom ---
    kolom_hilang = _validasi_kolom(df_raw)
    if kolom_hilang:
        st.error(
            f"File tidak memiliki kolom wajib berikut: "
            f"`{'`, `'.join(kolom_hilang)}`\n\n"
            f"Pastikan semua kolom ini ada: `{'`, `'.join(KOLOM_WAJIB)}`"
        )
        return

    # --- Preview ---
    with st.expander("Pratinjau data (10 baris pertama)", expanded=False):
        st.dataframe(df_raw.head(10), width="stretch")
        st.caption(
            f"Total baris: **{len(df_raw):,}** | "
            f"Sesi unik: **{df_raw['user_session'].nunique():,}**"
        )

    # --- Tombol Proses ---
    st.divider()
    nama_model_aktif = _pengaturan_utils.get_model_aktif()
    st.caption(f"Model aktif: **{nama_model_aktif}** — ubah di menu Pengaturan.")

    if st.button("Proses", type="primary", width="stretch"):
        _jalankan_proses(df_raw)
