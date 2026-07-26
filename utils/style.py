"""
utils/style.py — Sistem desain global dashboard deteksi scalper bot (Tema Google Clean White & Poppins).

Ekspor publik:
  apply_style()           — inject CSS global ke halaman Streamlit aktif.
  badge(label, jenis)     — kembalikan HTML span badge semantik berdesain clean white Google style.
  card(judul, nilai, ...) — kembalikan HTML satu kartu bento clean white modern.
  page_header(...)        — kembalikan HTML header halaman dengan typography Poppins yang bersih.
  skor_bar(nilai)         — kembalikan HTML progress bar skor yang rapi.

Aturan desain:
  • Tipografi  : Google Fonts ('Poppins' untuk semua heading/body, 'JetBrains Mono' untuk angka/ID).
  • Estetika   : Clean White Google Theme (#1E1E1E pada latar #2C2C2C) dengan border halus (#555555) dan elevasi lembut.
  • Badge      : 4 warna semantik (#F28B82, #5BB974, #F9AB00, #3B82F6) dengan latar pastel bersih.
"""

from __future__ import annotations

import streamlit as st

# ---------------------------------------------------------------------------
# Warna semantik dasar (tema bersih Google)
# ---------------------------------------------------------------------------
_WARNA: dict[str, str] = {
    "bot":     "#FCA5A5",
    "manusia": "#6EE7B7",
    "tinjau":  "#FCD34D",
    "netral":  "#93C5FD",
}

# ---------------------------------------------------------------------------
# CSS global — Clean White Google Theme & Poppins Font System
# ---------------------------------------------------------------------------
_CSS = """
/* ── Google Fonts (Poppins & JetBrains Mono) ──────────────────────────── */
@import url('https://fonts.googleapis.com/css2?family=Poppins:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;600&display=swap');

:root {
    --font-body: 'Poppins', 'Inter', sans-serif;
    --font-heading: 'Poppins', 'Inter', sans-serif;
    --font-mono: 'JetBrains Mono', monospace;
    --bg-app: transparent;
    --bg-surface: #1E1E1E;
    --bg-surface-hover: #262626;
    --border-surface: #333333;
    --border-surface-hover: #3B82F6;
    --text-primary: #FAFAFA;
    --text-secondary: #A0A0A0;
    --accent-blue: #3B82F6;
}

/* ── Tipografi Utama ──────────────────────────────────────────────────── */
html, body, .main, .stApp {
    font-family: var(--font-body) !important;
    color: var(--text-primary) !important;
}

h1, h2, h3, h4, h5, h6 {
    font-family: var(--font-heading) !important;
    color: var(--text-primary) !important;
    letter-spacing: -0.01em !important;
}

/* Teks sidebar */
section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] label,
section[data-testid="stSidebar"] span:not([data-testid*="Icon"]):not([data-testid*="stIconMaterial"]):not([class*="material"]),
section[data-testid="stSidebar"] div,
section[data-testid="stSidebar"] a,
section[data-testid="stSidebar"] h1,
section[data-testid="stSidebar"] h2,
section[data-testid="stSidebar"] h3 {
    font-family: var(--font-body) !important;
    color: var(--text-primary) !important;
}

/* ── Ikon Material Symbols/Icons (Tetap Utuh) ─────────────────────────── */
[data-testid="stIconMaterial"],
[data-testid*="stIconMaterial"],
button[data-testid="stSidebarCollapseButton"] span,
button[data-testid="stSidebarCollapseButton"] [data-testid="stIconMaterial"],
section[data-testid="stSidebar"] [data-testid="stIconMaterial"],
[data-testid="collapsedControl"] [data-testid="stIconMaterial"],
.material-icons,
.material-symbols-rounded,
.material-symbols-outlined,
.material-symbols-sharp,
span[class*="material"] {
    font-family: 'Material Symbols Rounded', 'Material Symbols Outlined',
                 'Material Icons', 'Material Icons Outlined' !important;
}

/* Angka indikator & tabular-nums */
[data-testid="stMetricValue"],
[data-testid="stMetricDelta"],
.bento-utama .angka,
.bento-sekunder .angka {
    font-variant-numeric: tabular-nums;
    font-feature-settings: "tnum";
    font-family: var(--font-heading) !important;
}

/* ── Background Aplikasi (Clean White Google Grey) ────────────────────── */
.stApp {
    background-color: var(--bg-app) !important;
}

/* ── Kartu Bento Clean White ──────────────────────────────────────────── */
.bento {
    background: var(--bg-surface);
    border-radius: 12px;
    padding: 20px 22px;
    box-sizing: border-box;
    border: 1px solid var(--border-surface);
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.2), 0 1px 3px 1px rgba(60, 64, 67, 0.1);
    transition: all 0.2s ease;
}

.bento:hover {
    border-color: #23384A;
    box-shadow: 0 1px 3px 0 rgba(60, 64, 67, 0.25), 0 4px 8px 3px rgba(60, 64, 67, 0.12);
    transform: translateY(-2px);
}

.bento-utama {
    grid-column: span 2;
}

.bento-sekunder {
    grid-column: span 1;
}

/* Grid pembungkus bento */
.bento-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
    gap: 16px;
    width: 100%;
    margin-bottom: 20px;
}

/* ── Container Bawaan Streamlit (st.container border=True) ────────────── */
[data-testid="stVerticalBlockBorderWrapper"],
[data-testid="stContainer"] {
    background: var(--bg-surface) !important;
    border-radius: 12px !important;
    border: 1px solid var(--border-surface) !important;
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.2) !important;
    transition: all 0.2s ease !important;
}

[data-testid="stVerticalBlockBorderWrapper"]:hover,
[data-testid="stContainer"]:hover {
    border-color: #23384A !important;
    box-shadow: 0 1px 3px 0 rgba(60, 64, 67, 0.25), 0 4px 8px 3px rgba(60, 64, 67, 0.1) !important;
}

/* ── Kelas Bento (Kartu Putih Google Style) ───────────────────────────── */
.bento {
    background: #1E1E1E !important;
    border: 1px solid var(--border-surface) !important;
    border-radius: 12px !important;
    padding: 20px !important;
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.15) !important;
    transition: all 0.2s ease !important;
}
.bento:hover {
    border-color: #23384A !important;
    box-shadow: 0 1px 3px 0 rgba(60, 64, 67, 0.25), 0 4px 8px 3px rgba(60, 64, 67, 0.1) !important;
}

/* ── Expander Google Style ────────────────────────────────────────────── */
[data-testid="stExpander"] {
    background: var(--bg-surface) !important;
    border-radius: 12px !important;
    border: 1px solid var(--border-surface) !important;
    overflow: hidden;
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.15) !important;
}

[data-testid="stExpander"] summary {
    background: transparent !important;
    border-radius: 12px !important;
    padding: 14px 18px !important;
    font-weight: 600 !important;
    color: var(--text-primary) !important;
}

/* ── Tombol Google Material Clean ─────────────────────────────────────── */
.stButton > button {
    background: #1E1E1E !important;
    border: 1px solid var(--border-surface) !important;
    border-radius: 8px !important;
    font-family: var(--font-body) !important;
    font-weight: 500 !important;
    color: var(--text-primary) !important;
    padding: 0.5rem 1.2rem !important;
    box-shadow: 0 1px 2px rgba(60, 64, 67, 0.15) !important;
    transition: all 0.2s ease !important;
}

.stButton > button:hover {
    background: #2D2D2D !important;
    border-color: #E8EAED !important;
    color: #E8EAED !important;
    transform: translateY(-1px) !important;
    box-shadow: 0 1px 3px rgba(60, 64, 67, 0.25) !important;
}

.stButton > button:active {
    transform: translateY(0px) !important;
}

/* Tombol Primary khusus (Google Blue) */
button[kind="primary"] {
    background: var(--accent-blue) !important;
    border: 1px solid var(--accent-blue) !important;
    color: #FFFFFF !important;
    font-weight: 600 !important;
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.3) !important;
}

button[kind="primary"]:hover {
    background: #60A5FA !important;
    border-color: #60A5FA !important;
    color: #FFFFFF !important;
    box-shadow: 0 1px 3px 0 rgba(60, 64, 67, 0.3), 0 4px 8px 3px rgba(60, 64, 67, 0.15) !important;
    transform: translateY(-1px) !important;
}

/* ── Tabel / Dataframe Clean White ────────────────────────────────────── */
[data-testid="stDataFrame"] table,
[data-testid="stTable"] table {
    color: var(--text-primary) !important;
    font-family: var(--font-body) !important;
    border-collapse: collapse !important;
}

[data-testid="stDataFrame"] thead th,
[data-testid="stTable"] thead th {
    background-color: #2D2D2D !important;
    color: var(--text-secondary) !important;
    font-weight: 600 !important;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    font-size: 0.78rem !important;
    border-bottom: 1px solid var(--border-surface) !important;
    padding: 12px 16px !important;
}

[data-testid="stDataFrame"] tbody tr td,
[data-testid="stTable"] tbody tr td {
    padding: 12px 16px !important;
    border-bottom: 1px solid #444444 !important;
    color: var(--text-primary) !important;
}

[data-testid="stDataFrame"] tbody tr:hover td,
[data-testid="stTable"] tbody tr:hover td {
    background-color: #2C2C2C !important;
}

/* ── Sidebar White Google Style ───────────────────────────────────────── */
[data-testid="stSidebar"] {
    background-color: #1E1E1E !important;
    border-right: 1px solid var(--border-surface) !important;
}

[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
    background-color: transparent !important;
}

/* ── Sidebar Navigation Clean List (Tanpa Bulat Bulat / Pills) ────────── */
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label {
    padding: 10px 16px !important;
    border-radius: 8px !important;
    margin-bottom: 4px !important;
    background-color: transparent !important;
    border: none !important;
    transition: all 0.2s ease !important;
    cursor: pointer !important;
    display: flex !important;
    align-items: center !important;
}

/* Sembunyikan ikon bulat radio pada sidebar */
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label > div:first-child,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label > span:first-child,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label input[type="radio"] + div {
    display: none !important;
    width: 0 !important;
    height: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
    opacity: 0 !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label:hover {
    background-color: #2D2D2D !important;
    color: #E8EAED !important;
}

/* Item navigasi terpilih */
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label[data-checked="true"],
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) {
    background-color: #1D2A3A !important;
    color: #3B82F6 !important;
    font-weight: 600 !important;
}

[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label[data-checked="true"] p,
[data-testid="stSidebar"] [data-testid="stRadio"] div[role="radiogroup"] > label:has(input:checked) p {
    color: #3B82F6 !important;
    font-weight: 600 !important;
}

/* ── Sembunyikan chrome bawaan Streamlit ──────────────────────────────── */
#MainMenu {visibility: hidden;}
footer {visibility: hidden;}
header[data-testid="stHeader"] {background-color: transparent !important; height: 0 !important;}

/* ── Rapikan jarak konten utama ───────────────────────────────────────── */
.block-container {
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1200px !important;
}

/* ── Divider Bersih ───────────────────────────────────────────────────── */
[data-testid="stDivider"] hr, hr {
    border-color: #444444 !important;
    border-top: 1px solid #444444 !important;
    margin: 1.5rem 0 !important;
}

/* ── Info / Warning Alert Box Google Style ────────────────────────────── */
[data-testid="stAlert"] {
    background: #1D2A3A !important;
    border-radius: 10px !important;
    border: 1px solid #23384A !important;
    color: #3B82F6 !important;
    box-shadow: none !important;
}

/* ── Metric Cards Streamlit Bawaan ────────────────────────────────────── */
[data-testid="stMetric"] {
    background: var(--bg-surface);
    border-radius: 12px;
    padding: 16px 20px;
    border: 1px solid var(--border-surface);
    box-shadow: 0 1px 2px 0 rgba(60, 64, 67, 0.15);
    transition: all 0.2s ease;
}

[data-testid="stMetric"]:hover {
    border-color: #23384A;
    box-shadow: 0 1px 3px 0 rgba(60, 64, 67, 0.25), 0 4px 8px 3px rgba(60, 64, 67, 0.1);
    transform: translateY(-2px);
}

[data-testid="stMetricLabel"] {
    font-size: 0.75rem !important;
    font-weight: 600 !important;
    color: var(--text-secondary) !important;
    text-transform: uppercase;
    letter-spacing: 0.06em;
}

[data-testid="stMetricValue"] {
    font-family: var(--font-heading) !important;
    font-size: 2rem !important;
    font-weight: 700 !important;
    color: var(--text-primary) !important;
}

/* ── File Uploader Google Style ───────────────────────────────────────── */
[data-testid="stFileUploader"] {
    background: #1E1E1E !important;
    border-radius: 12px !important;
    border: 1px dashed #3B82F6 !important;
    padding: 20px !important;
    transition: all 0.2s ease !important;
}

[data-testid="stFileUploader"]:hover {
    background: #2C2C2C !important;
}

/* ── Select Box / Dropdown & Input Teks ───────────────────────────────── */
[data-testid="stSelectbox"] > div > div,
.stTextInput > div > div > input,
.stNumberInput > div > div > input {
    background: #1E1E1E !important;
    border: 1px solid var(--border-surface) !important;
    border-radius: 8px !important;
    color: var(--text-primary) !important;
    font-family: var(--font-body) !important;
    transition: border-color 0.2s ease !important;
}

[data-testid="stSelectbox"] > div > div:hover,
.stTextInput > div > div > input:focus,
.stNumberInput > div > div > input:focus {
    border-color: var(--accent-blue) !important;
    box-shadow: 0 0 0 2px rgba(26, 115, 232, 0.2) !important;
}
"""


def apply_style() -> None:
    """
    Inject CSS sistem desain global ke halaman Streamlit yang sedang aktif.
    """
    st.markdown(f"<style>{_CSS}</style>", unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Komponen badge semantik berdesain Clean White Google Pill
# ---------------------------------------------------------------------------

def badge(label: str, jenis: str) -> str:
    """
    Mengembalikan HTML string berupa badge dengan warna pastel bersih bergaya Google.
    """
    if not label or not label.strip():
        raise ValueError(
            "label badge tidak boleh kosong — "
            "warna harus selalu disertai teks (aturan WCAG AA)."
        )

    jenis_normal = jenis.strip().lower()
    if jenis_normal not in _WARNA:
        raise ValueError(
            f"jenis badge '{jenis}' tidak dikenal. "
            f"Pilihan: {list(_WARNA.keys())}"
        )

    warna = _WARNA[jenis_normal]
    _BG: dict[str, str] = {
        "bot":     "#7F1D1D",
        "manusia": "#064E3B",
        "tinjau":  "#78350F",
        "netral":  "#1E3A8A",
    }
    _BORDER: dict[str, str] = {
        "bot":     "#991B1B",
        "manusia": "#047857",
        "tinjau":  "#92400E",
        "netral":  "#1E40AF",
    }
    bg = _BG[jenis_normal]
    border = _BORDER[jenis_normal]

    return (
        f'<span class="badge" style="background:{bg}; border:1px solid {border}; color:{warna}; '
        f'padding:4px 12px; border-radius:999px; font-weight:600; font-size:0.78rem; '
        f'display:inline-flex; align-items:center; gap:6px;">'
        f'<span class="dot" style="width:6px; height:6px; border-radius:50%; background-color:{warna}; '
        f'flex-shrink:0;"></span>'
        f'{label}'
        f'</span>'
    )


# ---------------------------------------------------------------------------
# Komponen kartu bento Clean White
# ---------------------------------------------------------------------------

def card(
    judul: str,
    nilai: str,
    subteks: str | None = None,
    ukuran: str = "utama",
    warna_angka: str = "#E8EAED",
    warna_dot: str | None = None,
    teks_kanan: str | None = None,
    warna_teks_kanan: str | None = None,
) -> str:
    """
    Mengembalikan HTML string berupa satu kartu bento bersih.
    """
    if ukuran not in ("utama", "sekunder"):
        raise ValueError(
            f"ukuran '{ukuran}' tidak valid. Pilihan: 'utama', 'sekunder'."
        )

    kelas = f"bento-{ukuran}"

    subteks_html = (
        f'<div style="margin-top:8px; font-size:0.83rem; color:#A0A0A0; font-weight:500;">'
        f'{subteks}'
        f'</div>'
    ) if subteks else ""

    dot_html = (
        f'<span style="display:inline-block; width:6px; height:6px; border-radius:50%; '
        f'background-color:{warna_dot}; margin-right:6px; margin-bottom:2px;"></span>'
    ) if warna_dot else ""

    kanan_html = (
        f'<span style="margin-left:auto; font-size:0.75rem; font-weight:600; '
        f'color:{warna_teks_kanan or "#A0A0A0"}; text-transform:none; letter-spacing:normal;">'
        f'{teks_kanan}</span>'
    ) if teks_kanan else ""

    return (
        f'<div class="bento {kelas}">'
        f'  <div style="font-size:0.75rem; font-weight:600; color:#A0A0A0;'
        f'       text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px; display:flex; align-items:center;">'
        f'    {dot_html}{judul}{kanan_html}'
        f'  </div>'
        f'  <div class="angka" style="font-size:2rem; font-weight:700; color:{warna_angka};'
        f'       font-family:var(--font-heading); font-variant-numeric:tabular-nums;'
        f'       font-feature-settings:\'tnum\'; line-height:1.2;">'
        f'    {nilai}'
        f'  </div>'
        f'  {subteks_html}'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Komponen Header Halaman (Poppins Clean Typography)
# ---------------------------------------------------------------------------

def page_header(judul: str, subteks: str, badge_text: str | None = None) -> str:
    """
    Mengembalikan HTML string header halaman yang rapi dan bersih.
    """
    badge_html = (
        f'<div style="background:#1E3A8A; border:1px solid #1E40AF; border-radius:999px; '
        f'padding:4px 14px; font-size:0.78rem; font-weight:600; color:#93C5FD; white-space:nowrap;">'
        f'{badge_text}</div>'
    ) if badge_text else ""
    return (
        f'<div style="display:flex; align-items:center; justify-content:space-between; '
        f'flex-wrap:wrap; gap:12px; margin-bottom:18px; padding-bottom:14px; '
        f'border-bottom:1px solid #333333;">'
        f'  <div style="display:flex; align-items:baseline; gap:12px; flex-wrap:wrap;">'
        f'    <span style="font-size:1.65rem; font-weight:700; font-family:\'Poppins\', sans-serif; '
        f'         color:#FAFAFA; letter-spacing:-0.01em;">{judul}</span>'
        f'    <span style="font-size:0.92rem; font-weight:500; color:#A0A0A0;">· {subteks}</span>'
        f'  </div>'
        f'  {badge_html}'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Komponen Skor Bar (Clean Material Bar)
# ---------------------------------------------------------------------------

def skor_bar(nilai: float, lebar_maks_px: int = 120) -> str:
    """
    Mengembalikan HTML string bar horizontal dengan warna semantik bersih.
    """
    nilai_clamped = max(0.0, min(1.0, nilai))
    is_bot = nilai_clamped >= 0.5
    warna_fill = "#EF4444" if is_bot else "#10B981"
    lebar_isi = int(lebar_maks_px * nilai_clamped)
    teks_nilai = f"{nilai_clamped:.2f}"
    return (
        '<div style="display:flex; align-items:center; gap:10px;">'
        f'  <div style="width:{lebar_maks_px}px; height:6px; border-radius:999px; '
        f'       background:#333333; overflow:hidden;">'
        f'    <div style="width:{lebar_isi}px; height:100%; border-radius:999px; '
        f'         background:{warna_fill};"></div>'
        '  </div>'
        f'  <span style="font-size:0.83rem; font-weight:600; color:#E8EAED; font-family:var(--font-mono); '
        f'       font-variant-numeric:tabular-nums;">{teks_nilai}</span>'
        '</div>'
    )
