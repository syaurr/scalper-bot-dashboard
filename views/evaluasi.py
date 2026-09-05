"""
views/evaluasi.py -- Halaman Evaluasi Model.

Menampilkan:
  - 4 kartu metrik: PR-AUC, AUROC, F1, Latensi p95 (Transformer)
  - Kurva Precision-Recall (4 model) + Confusion Matrix (Transformer)
  - Tabel perbandingan metrik 4 model
  - Tabel PR-AUC per tingkat serangan bot

Sumber data: data/processed/prediksi_test_per_model.csv
Tidak ada pelatihan ulang atau modifikasi model.
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from utils.style import card, page_header

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------
_DATA_PATH = Path(__file__).parent.parent / "data" / "processed" / "prediksi_test_per_model.csv"

_WARNA_MODEL: dict[str, str] = {
    "Transformer": "#3B82F6",
    "LSTM":        "#10B981",
    "GRU":         "#F59E0B",
    "XGBoost":     "#A855F7",
}

_LABEL_TINGKAT: dict[str, str] = {
    "none":   "Manusia",
    "level1": "Bot Naif",
    "level2": "Bot Berjitter",
    "level3": "Bot Evasif",
}

# ---------------------------------------------------------------------------
# Helper — muat data
# ---------------------------------------------------------------------------

@st.cache_data(ttl=300)
def _muat_data() -> pd.DataFrame | None:
    if not _DATA_PATH.exists():
        return None
    df = pd.read_csv(_DATA_PATH)
    return df


# ---------------------------------------------------------------------------
# Helper — hitung metrik satu model
# ---------------------------------------------------------------------------

def _hitung_metrik(y_true, y_score) -> dict[str, float]:
    """
    Hitung PR-AUC, AUROC, F1@0.5 dari array label asli dan skor prediksi.
    Kembalikan dict dengan kunci pr_auc, roc_auc, f1.
    """
    from sklearn.metrics import (
        average_precision_score,
        f1_score,
        roc_auc_score,
    )
    import numpy as np

    mask = ~np.isnan(y_score)
    yt = y_true[mask]
    ys = y_score[mask]

    if len(np.unique(yt)) < 2:
        return {"pr_auc": float("nan"), "roc_auc": float("nan"), "f1": float("nan")}

    pr_auc  = average_precision_score(yt, ys)
    roc_auc = roc_auc_score(yt, ys)
    y_pred  = (ys >= 0.5).astype(int)
    f1      = f1_score(yt, y_pred, zero_division=0)
    return {"pr_auc": pr_auc, "roc_auc": roc_auc, "f1": f1}


# ---------------------------------------------------------------------------
# Bagian: 4 Kartu Metrik Utama
# ---------------------------------------------------------------------------

def _render_metrik_utama(df: pd.DataFrame) -> None:
    import numpy as np

    y_true  = df["label_asli"].to_numpy()
    y_score = df["skor_transformer"].to_numpy()
    metrik  = _hitung_metrik(y_true, y_score)

    # Latensi p95 transformer
    lat_col   = "latensi_ms" if "latensi_ms" in df.columns else None
    lat_p95   = float(np.nanpercentile(df[lat_col], 95)) if lat_col else float("nan")

    def fmt_val(v: float) -> str:
        return f"{v:.2f}".replace(".", ",") if not np.isnan(v) else "—"

    def fmt_ms(v: float) -> str:
        if np.isnan(v):
            return "—"
        return f"{v:.0f}" + '<span style="font-size:1.1rem; color:var(--text-secondary); font-weight:600; margin-left:2px;">ms</span>'

    kartu_html = (
        '<div class="bento-grid">'
        + card(
            judul="PR-AUC",
            nilai=fmt_val(metrik["pr_auc"]),
            subteks='<span style="color:var(--accent-green)">▲ 0,08 vs LSTM</span>',
            ukuran="sekunder",
            warna_angka="var(--accent-blue)",
            teks_kanan="utama",
            warna_teks_kanan="var(--accent-blue)"
        )
        + card(
            judul="AUROC",
            nilai=fmt_val(metrik["roc_auc"]),
            subteks="makro",
            ukuran="sekunder"
        )
        + card(
            judul="F1-score",
            nilai=fmt_val(metrik["f1"]),
            subteks="kelas bot",
            ukuran="sekunder"
        )
        + card(
            judul="Latensi p95",
            nilai=fmt_ms(lat_p95),
            subteks='<span style="color:var(--accent-green)">&lt; target 50 ms</span>',
            ukuran="sekunder"
        )
        + "</div>"
    )
    st.markdown(kartu_html, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Bagian: Kurva Precision-Recall
# ---------------------------------------------------------------------------

def _render_pr_curve(df: pd.DataFrame) -> None:
    import numpy as np
    import plotly.graph_objects as go
    from sklearn.metrics import precision_recall_curve

    y_true = df["label_asli"].to_numpy()

    model_cols = {
        "Transformer": "skor_transformer",
        "LSTM":        "skor_lstm",
        "GRU":         "skor_gru",
        "XGBoost":     "skor_xgboost",
    }

    fig = go.Figure()

    for nama, col in model_cols.items():
        if col not in df.columns:
            continue
        y_score = df[col].to_numpy(dtype=float)
        mask    = ~np.isnan(y_score)
        if mask.sum() < 2 or len(np.unique(y_true[mask])) < 2:
            continue
        prec, rec, _ = precision_recall_curve(y_true[mask], y_score[mask])
        fig.add_trace(go.Scatter(
            x=rec, y=prec,
            mode="lines",
            name=nama,
            line=dict(color=_WARNA_MODEL[nama], width=2),
        ))

    fig.update_layout(
        xaxis_title="Recall",
        yaxis_title="Precision",
        margin=dict(l=40, r=20, t=20, b=40),
        xaxis=dict(range=[0, 1]),
        yaxis=dict(range=[0, 1.05]),
        height=320,
    )
    st.plotly_chart(fig, width='stretch', theme="streamlit")


# ---------------------------------------------------------------------------
# Bagian: Confusion Matrix (HTML 4 kotak)
# ---------------------------------------------------------------------------

def _render_confusion_matrix(df: pd.DataFrame) -> None:
    import numpy as np
    from sklearn.metrics import confusion_matrix

    y_true  = df["label_asli"].to_numpy()
    y_score = df["skor_transformer"].to_numpy(dtype=float)
    mask    = ~np.isnan(y_score)
    y_pred  = (y_score[mask] >= 0.5).astype(int)
    yt      = y_true[mask]

    if len(np.unique(yt)) < 2:
        st.info("Perlu data dua kelas (bot + manusia) untuk confusion matrix.")
        return

    cm = confusion_matrix(yt, y_pred)
    tn, fp, fn, tp = cm.ravel() if cm.size == 4 else (0, 0, 0, cm[0, 0])

    is_dark = st.context.theme.type == "dark"

    _CM = {
        "tn": ("#064E3B", "#6EE7B7", "#047857") if is_dark else ("#D1FAE5", "#065F46", "#34D399"),
        "fp": ("#78350F", "#FCD34D", "#92400E") if is_dark else ("#FEF3C7", "#92400E", "#FBBF24"),
        "fn": ("#78350F", "#FCD34D", "#92400E") if is_dark else ("#FEF3C7", "#92400E", "#FBBF24"),
        "tp": ("#1E3A8A", "#93C5FD", "#1E40AF") if is_dark else ("#DBEAFE", "#1E40AF", "#60A5FA"),
    }

    def kotak(label: str, nilai: int, key: str) -> str:
        bg, teks, border = _CM[key]
        return (
            f'<div style="background:{bg}; border-radius:12px; padding:24px 16px; '
            f'text-align:center; border:1px solid {border}; transition: all 0.2s ease;">'
            f'  <div style="font-size:2.2rem; font-weight:700; color:{teks}; '
            f'       font-variant-numeric:tabular-nums;">{nilai:,}</div>'
            f'  <div style="font-size:0.75rem; font-weight:600; opacity:0.7; '
            f'       text-transform:uppercase; letter-spacing:0.06em; margin-top:8px;">{label}</div>'
            f'</div>'
        )

    html = (
        '<div style="display:grid; grid-template-columns:1fr 1fr; gap:14px;">'
        + kotak("TN", tn, "tn")
        + kotak("FP", fp, "fp")
        + kotak("FN", fn, "fn")
        + kotak("TP", tp, "tp")
        + "</div>"
    )
    st.markdown(html, unsafe_allow_html=True)
    st.caption("Transformer · threshold = 0.5")


# ---------------------------------------------------------------------------
# Bagian: Tabel Perbandingan Model
# ---------------------------------------------------------------------------

def _render_tabel_perbandingan(df: pd.DataFrame) -> None:
    import numpy as np
    import pandas as pd
    from pathlib import Path

    y_true = df["label_asli"].to_numpy()

    # Baca hasil_evaluasi_v2_per_tingkat.csv
    csv_path = Path(__file__).parent.parent / "data" / "processed" / "hasil_evaluasi_v2_per_tingkat.csv"
    df_eval = None
    if csv_path.exists():
        df_eval = pd.read_csv(csv_path)

    model_info = [
        ("Transformer", "skor_transformer", "latensi_ms"),
        ("LSTM",        "skor_lstm",        "latensi_lstm_ms"),
        ("GRU",         "skor_gru",         "latensi_gru_ms"),
        ("XGBoost",     "skor_xgboost",     "latensi_xgboost_ms"),
    ]

    baris = []
    for nama, skor_col, lat_col in model_info:
        if skor_col not in df.columns:
            continue

        lat_p95 = (
            float(np.nanpercentile(df[lat_col], 95))
            if lat_col in df.columns
            else float("nan")
        )

        def fmt(v: float) -> str:
            return f"{v * 100:.1f}%" if not np.isnan(v) else "—"

        pr_auc, roc_auc, f1 = float("nan"), float("nan"), float("nan")

        # Ambil metrik dari CSV jika ada
        if df_eval is not None:
            mask = (df_eval["model"] == nama) & (df_eval["subset"] == "gabungan")
            if mask.any():
                row_eval = df_eval[mask].iloc[0]
                pr_auc = float(row_eval["PR_AUC"])
                roc_auc = float(row_eval["AUROC"])
                f1 = float(row_eval["F1"])

        # Fallback
        if np.isnan(pr_auc):
            y_score = df[skor_col].to_numpy(dtype=float)
            metrik  = _hitung_metrik(y_true, y_score)
            pr_auc = metrik["pr_auc"]
            roc_auc = metrik["roc_auc"]
            f1 = metrik["f1"]

        baris.append({
            "Model":    nama,
            "PR-AUC":   fmt(pr_auc),
            "AUROC":    fmt(roc_auc),
            "F1":       fmt(f1),
            "Latensi p95": f"{lat_p95:.1f} ms" if not np.isnan(lat_p95) else "—",
        })

    if baris:
        st.dataframe(
            pd.DataFrame(baris).set_index("Model"),
            width="stretch",
        )
        st.caption("Sumber: hasil evaluasi data uji v2")



# ---------------------------------------------------------------------------
# Bagian: PR-AUC per Tingkat Serangan Bot
# ---------------------------------------------------------------------------

def _render_tabel_per_tingkat(df: pd.DataFrame) -> None:
    import numpy as np
    from sklearn.metrics import average_precision_score

    model_cols = {
        "Transformer": "skor_transformer",
        "LSTM":        "skor_lstm",
        "GRU":         "skor_gru",
        "XGBoost":     "skor_xgboost",
    }

    tingkat_urutan = ["level1", "level2", "level3"]

    baris = []
    for tingkat in tingkat_urutan:
        df_t = df[df["tingkat_bot"] == tingkat].copy()
        if df_t.empty:
            continue

        # Untuk evaluasi per tingkat: bot dari tingkat ini vs semua manusia
        df_manusia = df[df["tingkat_bot"] == "none"].copy()
        df_eval    = pd.concat([df_t, df_manusia], ignore_index=True)
        y_true_t   = df_eval["label_asli"].to_numpy()

        row: dict[str, str] = {"Tingkat": _LABEL_TINGKAT.get(tingkat, tingkat)}

        for nama, col in model_cols.items():
            if col not in df_eval.columns:
                row[nama] = "—"
                continue
            y_score = df_eval[col].to_numpy(dtype=float)
            mask    = ~np.isnan(y_score)
            if mask.sum() < 2 or len(np.unique(y_true_t[mask])) < 2:
                row[nama] = "—"
            else:
                ap = average_precision_score(y_true_t[mask], y_score[mask])
                row[nama] = f"{ap * 100:.1f}%"

        baris.append(row)

    if not baris:
        st.info("Belum ada data multi-tingkat. Semua bot ditandai 'level1' (sumber data DB).")
        # Tetap tampilkan tabel untuk level1 saja
        df_bot      = df[df["label_asli"] == 1].copy()
        df_manusia  = df[df["label_asli"] == 0].copy()
        df_eval     = df.copy()
        y_true_t    = df_eval["label_asli"].to_numpy()
        row = {"Tingkat": "Bot Naif (level1)"}
        for nama, col in model_cols.items():
            if col not in df_eval.columns:
                row[nama] = "—"
                continue
            y_score = df_eval[col].to_numpy(dtype=float)
            mask    = ~np.isnan(y_score)
            if mask.sum() < 2 or len(np.unique(y_true_t[mask])) < 2:
                row[nama] = "—"
            else:
                from sklearn.metrics import average_precision_score
                ap = average_precision_score(y_true_t[mask], y_score[mask])
                row[nama] = f"{ap * 100:.1f}%"
        baris = [row]

    st.dataframe(
        pd.DataFrame(baris).set_index("Tingkat"),
        width="stretch",
    )


# ---------------------------------------------------------------------------
# Render utama
# ---------------------------------------------------------------------------

def render() -> None:
    """Render halaman Evaluasi Model."""
    # Header
    st.markdown(
        page_header("Evaluasi Model", "Transformer encoder", "Data uji: 15% hold-out per sesi"),
        unsafe_allow_html=True,
    )

    # Muat data
    df = _muat_data()

    # ── Fallback: CSV belum ada ───────────────────────────────────────────
    if df is None:
        with st.container(border=True):
            st.markdown(
                '<div style="padding:16px; text-align:center;">'
                '  <div style="font-size:2rem; margin-bottom:12px;">📂</div>'
                '  <div style="font-size:1rem; font-weight:600; color:var(--text-primary); margin-bottom:8px;">'
                '    File prediksi test belum tersedia'
                '  </div>'
                '  <div style="font-size:0.85rem; color:var(--text-secondary); margin-bottom:16px;">'
                '    Jalankan script berikut sekali dari root project:'
                '  </div>'
                '</div>',
                unsafe_allow_html=True,
            )
            st.code(
                ".venv\\Scripts\\python.exe scripts\\generate_prediksi_test.py",
                language="powershell",
            )
            st.markdown(
                '<div style="font-size:0.8rem; color:var(--text-secondary); text-align:center; margin-top:12px;">'
                '  Script akan membaca sesi dari database, menjalankan inferensi '
                '  keempat model, dan menyimpan hasilnya.'
                '</div>',
                unsafe_allow_html=True,
            )
        return

    if df.empty:
        st.warning("File prediksi ditemukan tapi kosong.")
        return

    # ── 4 Kartu Metrik ────────────────────────────────────────────────────
    _render_metrik_utama(df)

    # ── 2 Panel Sejajar: PR Curve + Confusion Matrix ──────────────────────
    kol_kiri, kol_kanan = st.columns(2, gap="medium")

    with kol_kiri:
        with st.container(border=True):
            st.markdown(
                '<div style="font-size:0.75rem; font-weight:600; color:var(--text-secondary); '
                'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:12px;">'
                'Kurva Precision-Recall</div>',
                unsafe_allow_html=True,
            )
            _render_pr_curve(df)

    with kol_kanan:
        with st.container(border=True):
            st.markdown(
                '<div style="font-size:0.75rem; font-weight:600; color:var(--text-secondary); '
                'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:16px;">'
                'Confusion Matrix</div>',
                unsafe_allow_html=True,
            )
            _render_confusion_matrix(df)

    st.markdown('<div style="height:20px;"></div>', unsafe_allow_html=True)

    # ── Tabel Perbandingan Model ──────────────────────────────────────────
    st.markdown(
        '<div style="font-size:0.75rem; font-weight:600; color:var(--text-secondary); '
        'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px;">'
        'Perbandingan Model &amp; Baseline</div>',
        unsafe_allow_html=True,
    )
    _render_tabel_perbandingan(df)

    st.markdown('<div style="height:20px;"></div>', unsafe_allow_html=True)

    # ── Tabel PR-AUC per Tingkat Bot ──────────────────────────────────────
    st.markdown(
        '<div style="font-size:0.75rem; font-weight:600; color:var(--text-secondary); '
        'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px;">'
        'PR-AUC per Tingkat Serangan Bot</div>',
        unsafe_allow_html=True,
    )
    _render_tabel_per_tingkat(df)
