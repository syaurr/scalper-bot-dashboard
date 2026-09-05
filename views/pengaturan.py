"""
views/pengaturan.py — Halaman Pengaturan Model Deteksi Aktif (UC-07).

Memungkinkan tim IT memilih model mana (Transformer, LSTM, GRU, XGBoost)
yang dipakai pada halaman Unggah untuk deteksi scalper bot.
Pilihan disimpan ke data/pengaturan_model.json dan berlaku selama aplikasi
berjalan maupun setelah aplikasi ditutup dan dibuka kembali.

Tidak ada pelatihan ulang model di modul ini.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

# pyrefly: ignore [missing-import]
from utils.style import badge, page_header
# pyrefly: ignore [missing-import]
from utils.pengaturan import get_model_aktif, set_model_aktif

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------

_DATA_PATH = (
    Path(__file__).parent.parent / "data" / "processed" / "hasil_evaluasi_v2_per_tingkat.csv"
)

# Definisi tiap model: key, label tampilan, deskripsi singkat
_MODEL_INFO: list[dict] = [
    {
        "key":   "transformer",
        "label": "Transformer",
        "desc":  "Encoder berbasis self-attention, menangkap dependensi jarak jauh antar-kejadian dalam sesi.",
    },
    {
        "key":   "lstm",
        "label": "LSTM",
        "desc":  "Recurrent network dengan gating eksplisit, cocok untuk urutan panjang dengan pola temporal.",
    },
    {
        "key":   "gru",
        "label": "GRU",
        "desc":  "Varian LSTM dengan gerbang lebih sederhana dan parameter lebih sedikit, performa sedikit di atas LSTM pada data uji.",
    },
    {
        "key":   "xgboost",
        "label": "XGBoost",
        "desc":  "Gradient boosting berbasis fitur statistik per sesi; berjalan di CPU tanpa GPU, namun butuh tahap pembangunan fitur agregat lebih dulu.",
    },
]

_WARNA_AKTIF   = "#3B82F6"
_WARNA_NONAKTIF = "#555555"


# ---------------------------------------------------------------------------
# Helper — hitung PR-AUC per model dari CSV prediksi
# ---------------------------------------------------------------------------

@st.cache_data(ttl=300)
def _hitung_pr_auc() -> dict[str, float | None]:
    """
    Baca hasil_evaluasi_v2_per_tingkat.csv dan ambil PR-AUC tiap model (subset 'gabungan').
    Mengembalikan dict {key_model: pr_auc | None}.
    """
    hasil: dict[str, float | None] = {m["key"]: None for m in _MODEL_INFO}
    if not _DATA_PATH.exists():
        return hasil

    try:
        df = pd.read_csv(_DATA_PATH)
        df_gabungan = df[df["subset"] == "gabungan"]
        
        # Mapping nama model di CSV ke key internal
        mapping_model = {
            "Transformer": "transformer",
            "LSTM": "lstm",
            "GRU": "gru",
            "XGBoost": "xgboost"
        }
        
        for idx, row in df_gabungan.iterrows():
            nama_csv = row["model"]
            if nama_csv in mapping_model:
                key = mapping_model[nama_csv]
                hasil[key] = float(row["PR_AUC"])
    except Exception:  # noqa: BLE001
        pass

    return hasil


# ---------------------------------------------------------------------------
# Komponen kartu model
# ---------------------------------------------------------------------------

def _render_kartu(info: dict, pr_auc: float | None, aktif: bool, dipilih: bool) -> None:
    """Render satu kartu model dalam bento card dengan border lebih terang jika dipilih."""
    warna_border = "var(--border-active)" if dipilih else "var(--border-surface)"
    warna_bg = "var(--bg-surface-2)" if dipilih else "var(--bg-surface)"
    pr_auc_teks  = f"{pr_auc:.4f}" if pr_auc is not None else "—"

    if aktif:
        teks_badge = "Aktif · bawaan" if info["key"] == "transformer" else "Aktif"
        badge_aktif_html = badge(teks_badge, "netral")
    else:
        badge_aktif_html = ""

    html = (
        f'<div style="background:{warna_bg}; border:1px solid {warna_border}; border-radius:12px; padding:18px 20px; margin-bottom:12px; box-shadow:var(--shadow-sm); transition:all 0.2s ease;">'
        f'<div style="display:flex;align-items:center;gap:12px;margin-bottom:8px;">'
        f'<span style="font-size:1.05rem;font-weight:600;color:var(--text-primary);font-family:var(--font-heading);">{info["label"]}</span>'
        f'{badge_aktif_html}'
        f'</div>'
        f'<div style="font-size:0.85rem;color:var(--text-secondary);margin-bottom:12px;line-height:1.5;">{info["desc"]}</div>'
        f'<div style="font-size:0.78rem;color:var(--text-secondary);font-weight:600;text-transform:uppercase;letter-spacing:0.05em;">PR-AUC (data uji): '
        f'<span style="color:var(--accent-blue);font-weight:700;font-variant-numeric:tabular-nums;font-family:var(--font-mono);font-size:0.9rem;">{pr_auc_teks}</span>'
        f'</div>'
        f'</div>'
    )

    st.markdown(html, unsafe_allow_html=True)




# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def render() -> None:
    """Render halaman Pengaturan — dipanggil oleh app.py."""

    st.markdown(
        page_header(
            "Pengaturan Model Deteksi Aktif",
            "Pilih model yang dipakai saat deteksi",
        ),
        unsafe_allow_html=True,
    )

    st.info(
        "Deteksi pada halaman Unggah Data akan memakai model yang dipilih di sini. "
        "Pilihan ini tersimpan dan tetap berlaku walau aplikasi ditutup dan dibuka lagi."
    )

    if "pengaturan_sukses" in st.session_state:
        st.success(st.session_state.pop("pengaturan_sukses"))

    st.divider()

    # Baca model aktif tersimpan & PR-AUC
    model_tersimpan = get_model_aktif()
    pr_auc_dict     = _hitung_pr_auc()

    # --- State: pilihan radio sementara (sebelum "Terapkan") ---
    if "pengaturan_pilihan_sementara" not in st.session_state:
        st.session_state["pengaturan_pilihan_sementara"] = model_tersimpan

    pilihan_sementara: str = st.session_state["pengaturan_pilihan_sementara"]

    # --- Kartu + Radio ---
    opsi_label  = [m["label"] for m in _MODEL_INFO]
    opsi_key    = [m["key"]   for m in _MODEL_INFO]
    idx_default = opsi_key.index(pilihan_sementara) if pilihan_sementara in opsi_key else 0

    kol_kartu, kol_pilih = st.columns([3, 1])

    with kol_kartu:
        for info in _MODEL_INFO:
            _render_kartu(
                info=info,
                pr_auc=pr_auc_dict.get(info["key"]),
                aktif=(info["key"] == model_tersimpan),
                dipilih=(info["key"] == pilihan_sementara),
            )

    with kol_pilih:
        st.markdown(
            '<div style="font-size:0.78rem; font-weight:600; color:var(--text-secondary); '
            'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px;">'
            "Pilih model"
            "</div>",
            unsafe_allow_html=True,
        )
        select_terpilih = st.selectbox(
            "Pilih model",
            options=opsi_label,
            index=idx_default,
            label_visibility="collapsed",
        )
        # Sinkronkan kembali ke key internal
        radio_key = opsi_key[opsi_label.index(select_terpilih)]
        st.session_state["pengaturan_pilihan_sementara"] = radio_key

    st.divider()

    # --- Tombol aksi ---
    kol_batal, kol_terapkan = st.columns(2)

    with kol_batal:
        if st.button("Batalkan", width="stretch"):
            st.session_state["pengaturan_pilihan_sementara"] = model_tersimpan
            st.rerun()

    with kol_terapkan:
        if st.button("Terapkan sebagai model aktif", type="primary", width="stretch"):
            try:
                set_model_aktif(radio_key)
                # Perbarui session_state agar caption di halaman Unggah langsung sinkron
                st.session_state["model_aktif"] = radio_key
                st.session_state["pengaturan_pilihan_sementara"] = radio_key
                label_terpilih = next(
                    m["label"] for m in _MODEL_INFO if m["key"] == radio_key
                )
                st.session_state["pengaturan_sukses"] = (
                    f"Model aktif berhasil diubah ke **{label_terpilih}**. "
                    "Semua deteksi berikutnya di halaman Unggah akan memakai model ini."
                )
                st.rerun()
            except ValueError as exc:
                st.error(f"Gagal menyimpan pengaturan: {exc}")
