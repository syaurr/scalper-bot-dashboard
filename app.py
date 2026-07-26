"""
app.py — Entry point Streamlit: routing sidebar ke tiap halaman dashboard.

Jalankan dengan:
    streamlit run app.py
"""

import importlib
import sys
import streamlit as st
from db import init_db
import utils.style

importlib.reload(utils.style)
from utils.style import apply_style

# Inisialisasi database saat aplikasi pertama kali dimuat
init_db()

# ---------------------------------------------------------------------------
# Konfigurasi halaman global
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="Dashboard Deteksi Scalper Bot",
    page_icon="SG",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject CSS sistem desain global — harus dipanggil setelah set_page_config()
apply_style()

# ---------------------------------------------------------------------------
# Definisi halaman: (label di sidebar, modul di views/)
# ---------------------------------------------------------------------------
HALAMAN: list[tuple[str, str]] = [
    ("Beranda",       "views.beranda"),
    ("Unggah",        "views.unggah"),
    ("Daftar Sesi",   "views.sesi"),
    ("Evaluasi",      "views.evaluasi"),
    ("Pengaturan",    "views.pengaturan"),
    ("Tentang",       "views.tentang"),
]

# ---------------------------------------------------------------------------
# Sidebar navigasi
# ---------------------------------------------------------------------------
with st.sidebar:
    # ── Branding: logo SG + nama produk ──────────────────────────────────
    st.markdown(
        '<div style="display:flex; align-items:center; gap:10px; margin-bottom:4px;">'
        '  <div style="width:36px; height:36px; border-radius:8px; background-color:#3B82F6; '
        '       display:flex; align-items:center; justify-content:center; '
        '       font-weight:700; color:#1E1E1E; font-size:0.9rem; flex-shrink:0;">SG</div>'
        '  <div>'
        '    <div style="font-weight:700; color:#E8EAED; font-size:1rem; line-height:1.2;">ScalperGuard</div>'
        '    <div style="font-size:0.75rem; color:#A0A0A0; line-height:1.2;">PoC &middot; Deteksi Bot</div>'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )

    st.divider()

    # ── Menu navigasi ─────────────────────────────────────────────────────
    pilihan = st.radio(
        "Navigasi",
        options=[label for label, _ in HALAMAN],
        label_visibility="collapsed",
    )

    # ── Footer identitas ──────────────────────────────────────────────────
    st.markdown(
        '<div style="margin-top:24px; padding-top:16px; border-top:1px solid #444444; '
        '     display:flex; align-items:center; gap:10px;">'
        '  <div style="width:32px; height:32px; border-radius:50%; background-color:#2D2D2D; '
        '       display:flex; align-items:center; justify-content:center; '
        '       font-weight:600; color:#A0A0A0; font-size:0.8rem; flex-shrink:0;">IT</div>'
        '  <div>'
        '    <div style="font-size:0.82rem; color:#E8EAED; line-height:1.2;">Tim IT Penyedia Tiket</div>'
        '    <div style="font-size:0.72rem; color:#A0A0A0; line-height:1.2;">Mode read-only</div>'
        '  </div>'
        '</div>',
        unsafe_allow_html=True,
    )
# ---------------------------------------------------------------------------
# Routing: muat modul halaman yang dipilih
# ---------------------------------------------------------------------------
modul_terpilih = next(
    modul for label, modul in HALAMAN if label == pilihan
)

if modul_terpilih in sys.modules:
    page = importlib.reload(sys.modules[modul_terpilih])
else:
    page = importlib.import_module(modul_terpilih)
page.render()
