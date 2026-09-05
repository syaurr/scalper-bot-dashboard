"""app.py — Entry point ScalperGuard Dashboard.

Navigasi: st.navigation + st.Page.
Toggle tema: tombol di sidebar -> mengatur session_state -> inject JS data-theme.
Cover: halaman sampul HTML/CSS/Tailwind tampil sekali sebelum masuk ke
navigasi utama, lihat views/cover.py.

Jalankan dengan:
    .venv/Scripts/streamlit run app.py
"""

import streamlit as st

from db import init_db
from utils.style import apply_style, sidebar_logo_html

# Inisialisasi database satu kali
init_db()

# ---------------------------------------------------------------------------
# Konfigurasi halaman global
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ScalperGuard \u00b7 Deteksi Scalper Bot",
    page_icon=":shield:",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inject CSS + JS tema — harus sebelum render apapun
apply_style()

# ---------------------------------------------------------------------------
# Cover — tampil sekali sebelum masuk ke navigasi utama
# ---------------------------------------------------------------------------
# Tombol "Masuk ke Dashboard" di cover menulis ulang query string window.top
# (cover dirender di iframe terpisah, ini satu satunya jalan ngasih tau app
# Streamlit di luar). Baris ini membaca query string itu sekali lalu
# membersihkannya supaya tidak nyangkut kalau halaman di-refresh manual.
params = st.query_params
if params.get("masuk") == "1":
    st.session_state["sudah_masuk"] = True
    tema_cover = params.get("tema")
    if tema_cover in ("gelap", "terang"):
        # PERIKSA INI: samakan key dan value "tema" dengan apa yang dibaca
        # apply_style() punyamu untuk toggle tema di sidebar. Kalau key atau
        # nilainya beda (misalnya "theme" dengan "dark"/"light"), sesuaikan
        # dua baris ini supaya pilihan tema dari cover ikut kepakai.
        st.session_state["tema"] = tema_cover
    st.query_params.clear()

if not st.session_state.get("sudah_masuk", False):
    import views.cover

    views.cover.render()
    st.stop()

# ---------------------------------------------------------------------------
# Wrapper callable unik per halaman
# ---------------------------------------------------------------------------
def page_beranda():
    import views.beranda
    views.beranda.render()

def page_unggah():
    import views.unggah
    views.unggah.render()

def page_sesi():
    import views.sesi
    views.sesi.render()

def page_evaluasi():
    import views.evaluasi
    views.evaluasi.render()

def page_pengaturan():
    import views.pengaturan
    views.pengaturan.render()

def page_tentang():
    import views.tentang
    views.tentang.render()

# ---------------------------------------------------------------------------
# Definisi halaman via st.Page
# ---------------------------------------------------------------------------
beranda    = st.Page(page_beranda,    title="Beranda",      icon=":material/home:",        default=True)
unggah     = st.Page(page_unggah,     title="Unggah",       icon=":material/upload_file:")
daftar     = st.Page(page_sesi,       title="Daftar Sesi",  icon=":material/list_alt:")
evaluasi   = st.Page(page_evaluasi,   title="Evaluasi",     icon=":material/bar_chart:")
pengaturan = st.Page(page_pengaturan, title="Pengaturan",   icon=":material/settings:")
tentang    = st.Page(page_tentang,    title="Tentang",      icon=":material/info:")

# ---------------------------------------------------------------------------
# Sidebar — Brand
# ---------------------------------------------------------------------------
with st.sidebar:
    # Logo / branding
    st.markdown(sidebar_logo_html(), unsafe_allow_html=True)

# ---------------------------------------------------------------------------
# Navigasi
# ---------------------------------------------------------------------------
pg = st.navigation([beranda, unggah, daftar, evaluasi, pengaturan, tentang])
pg.run()

# ---------------------------------------------------------------------------
# Sidebar — Footer identitas
# ---------------------------------------------------------------------------
with st.sidebar:
    st.markdown(
        '<div style="margin-top:16px; padding-top:14px;'
        ' border-top:1px solid var(--border-surface);">'
        '  <div style="font-size:0.88rem; font-weight:600;'
        '  color:var(--text-primary); line-height:1.3;">Tasya Urfah</div>'
        '  <div style="font-size:0.72rem; color:var(--text-secondary);'
        '  line-height:1.5; margin-top:2px;">'
        '  Tim IT Penyedia Tiket &middot; Read-only</div>'
        '</div>',
        unsafe_allow_html=True,
    )
