"""
utils/style.py — Sistem desain global dashboard deteksi scalper bot.

Toggle tema dikelola via st.session_state + JS injection (data-theme pada <html>).
CSS di assets/style.css menggunakan selector [data-theme="dark"] untuk dark mode.

Ekspor publik:
  get_theme_mode()        — mendapatkan mode tema saat ini ('dark' atau 'light').
  toggle_theme_mode()     — menukar state tema.
  apply_style()           — inject CSS + JS theme ke halaman Streamlit.
  sidebar_logo_html()     — kembalikan HTML logo SVG profesional.
  badge(label, jenis)     — kembalikan HTML span badge semantik.
  card(judul, nilai, ...) — kembalikan HTML satu kartu bento.
  page_header(...)        — kembalikan HTML header halaman.
  skor_bar(nilai)         — kembalikan HTML progress bar skor.
"""

from __future__ import annotations
from pathlib import Path
import streamlit as st


# ---------------------------------------------------------------------------
# State Management Tema
# ---------------------------------------------------------------------------

def apply_style():
    """Memuat stylesheet global ke Streamlit."""
    css_path = Path(__file__).parent.parent / "assets" / "style.css"
    if css_path.exists():
        st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)
    else:
        st.warning(f"File CSS tidak ditemukan: {css_path}")




# ---------------------------------------------------------------------------
# Komponen Sidebar
# ---------------------------------------------------------------------------

def sidebar_logo_html() -> str:
    """Mengembalikan HTML logo sidebar SVG Shield — warna mengikuti tema CSS."""
    return """
    <div style="padding:4px 0 16px 0; border-bottom:1px solid var(--border-surface); margin-bottom:12px;">
      <div style="display:flex; align-items:center; gap:10px;">
        <svg width="28" height="28" viewBox="0 0 24 24" fill="none"
             xmlns="http://www.w3.org/2000/svg" style="flex-shrink:0;">
          <path d="M12 22C12 22 20 18 20 12V5L12 2L4 5V12C4 18 12 22 12 22Z"
                stroke="var(--accent-blue)" stroke-width="2"
                stroke-linecap="round" stroke-linejoin="round"
                fill="var(--accent-blue)" fill-opacity="0.12"/>
          <path d="M9 12L11 14L15 10"
                stroke="var(--accent-blue)" stroke-width="2"
                stroke-linecap="round" stroke-linejoin="round"/>
        </svg>
        <div>
          <div style="font-weight:700; color:var(--text-primary); font-size:1.05rem;
               line-height:1.2; font-family:var(--font-heading); letter-spacing:-0.01em;">
            ScalperGuard
          </div>
          <div style="font-size:0.7rem; color:var(--text-secondary); line-height:1.3;
               font-family:var(--font-body); letter-spacing:0.03em; text-transform:uppercase;">
            PoC &middot; Deteksi Bot Scalper
          </div>
        </div>
      </div>
    </div>
    """


# ---------------------------------------------------------------------------
# Komponen Badge Semantik
# ---------------------------------------------------------------------------

_WARNA_BADGE_LIGHT: dict[str, dict] = {
    "bot":     {"bg": "#FCE8E8", "border": "#FAD2D2", "color": "#C5221F"},
    "manusia": {"bg": "#E6F4EA", "border": "#CEEAD6", "color": "#137333"},
    "tinjau":  {"bg": "#FEF7E0", "border": "#FDE293", "color": "#B06000"},
    "netral":  {"bg": "#E8F0FE", "border": "#D2E3FC", "color": "#1A73E8"},
}

_WARNA_BADGE_DARK: dict[str, dict] = {
    "bot":     {"bg": "rgba(239,68,68,0.15)",   "border": "rgba(239,68,68,0.3)",   "color": "#EF4444"},
    "manusia": {"bg": "rgba(16,185,129,0.15)",  "border": "rgba(16,185,129,0.3)",  "color": "#10B981"},
    "tinjau":  {"bg": "rgba(245,158,11,0.15)",  "border": "rgba(245,158,11,0.3)",  "color": "#F59E0B"},
    "netral":  {"bg": "rgba(59,130,246,0.15)",  "border": "rgba(59,130,246,0.3)",  "color": "#3B82F6"},
}

def badge(label: str, jenis: str) -> str:
    if not label or not label.strip():
        raise ValueError("label badge tidak boleh kosong")

    jenis_normal = jenis.strip().lower()
    if jenis_normal not in _WARNA_BADGE_LIGHT:
        jenis_normal = "netral"

    # Gunakan CSS variable sehingga otomatis ikut tema
    warna_map = {
        "bot":     ("var(--badge-bot-bg)",     "var(--badge-bot-border)",     "var(--badge-bot-color)"),
        "manusia": ("var(--badge-man-bg)",     "var(--badge-man-border)",     "var(--badge-man-color)"),
        "tinjau":  ("var(--badge-tin-bg)",     "var(--badge-tin-border)",     "var(--badge-tin-color)"),
        "netral":  ("var(--badge-net-bg)",     "var(--badge-net-border)",     "var(--badge-net-color)"),
    }
    bg, border, color = warna_map[jenis_normal]

    return (
        f'<span class="badge" style="background:{bg}; border:1px solid {border}; color:{color}; '
        f'padding:3px 10px; border-radius:4px; font-weight:600; font-size:0.73rem; '
        f'display:inline-flex; align-items:center; font-family:var(--font-body); letter-spacing:0.02em;">'
        f'{label}'
        f'</span>'
    )


# ---------------------------------------------------------------------------
# Komponen Kartu Bento
# ---------------------------------------------------------------------------

def card(
    judul: str,
    nilai: str,
    subteks: str | None = None,
    ukuran: str = "utama",
    warna_angka: str | None = None,
    warna_dot: str | None = None,
    teks_kanan: str | None = None,
    warna_teks_kanan: str | None = None,
) -> str:
    if ukuran not in ("utama", "sekunder"):
        raise ValueError("ukuran tidak valid")

    kelas = f"bento-{ukuran}"
    w_angka = warna_angka or "var(--text-primary)"
    w_kanan = warna_teks_kanan or "var(--text-secondary)"

    subteks_html = (
        f'<div style="margin-top:8px; font-size:0.83rem; color:var(--text-secondary); font-weight:500;">'
        f'{subteks}'
        f'</div>'
    ) if subteks else ""

    kanan_html = (
        f'<span style="margin-left:auto; font-size:0.75rem; font-weight:600; '
        f'color:{w_kanan}; text-transform:none; letter-spacing:normal;">'
        f'{teks_kanan}</span>'
    ) if teks_kanan else ""

    return (
        f'<div class="bento {kelas}">'
        f'  <div style="font-size:0.75rem; font-weight:600; color:var(--text-secondary);'
        f'       text-transform:uppercase; letter-spacing:0.06em; margin-bottom:12px; display:flex; align-items:center;">'
        f'    {judul}{kanan_html}'
        f'  </div>'
        f'  <div class="angka" style="font-size:2rem; font-weight:700; color:{w_angka};'
        f'       line-height:1.2;">'
        f'    {nilai}'
        f'  </div>'
        f'  {subteks_html}'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Komponen Header Halaman
# ---------------------------------------------------------------------------

def page_header(judul: str, subteks: str, badge_text: str | None = None) -> str:
    badge_html = ""
    if badge_text:
        badge_html = (
            f'<div style="background:var(--badge-net-bg); border:1px solid var(--badge-net-border);'
            f' border-radius:999px; padding:4px 14px; font-size:0.75rem; font-weight:600;'
            f' color:var(--badge-net-color); white-space:nowrap;">'
            f'{badge_text}</div>'
        )

    return (
        f'<div style="display:flex; align-items:center; justify-content:space-between; '
        f'flex-wrap:wrap; gap:12px; margin-bottom:20px; padding-bottom:16px; '
        f'border-bottom:1px solid var(--border-surface);">'
        f'  <div style="display:flex; align-items:baseline; gap:12px; flex-wrap:wrap;">'
        f'    <span style="font-size:1.75rem; font-weight:700; font-family:var(--font-heading); '
        f'         color:var(--text-primary); letter-spacing:-0.02em;">{judul}</span>'
        f'    <span style="font-size:0.9rem; font-weight:500; color:var(--text-secondary);">· {subteks}</span>'
        f'  </div>'
        f'  {badge_html}'
        f'</div>'
    )


# ---------------------------------------------------------------------------
# Komponen Skor Bar
# ---------------------------------------------------------------------------

def skor_bar(nilai: float, lebar_maks_px: int = 120) -> str:
    nilai_clamped = max(0.0, min(1.0, nilai))
    warna_fill = "var(--accent-red)" if nilai_clamped >= 0.5 else "var(--accent-green)"
    lebar_isi = int(lebar_maks_px * nilai_clamped)
    teks_nilai = f"{nilai_clamped:.2f}"

    return (
        '<div style="display:flex; align-items:center; gap:10px;">'
        f'  <div style="width:{lebar_maks_px}px; height:6px; border-radius:999px; '
        f'       background:var(--border-surface); overflow:hidden;">'
        f'    <div style="width:{lebar_isi}px; height:100%; border-radius:999px; '
        f'         background:{warna_fill}; transition:width 0.5s ease-out;"></div>'
        '  </div>'
        f'  <span style="font-size:0.83rem; font-weight:600; color:var(--text-primary);'
        f'       font-variant-numeric:tabular-nums;">{teks_nilai}</span>'
        '</div>'
    )


# ---------------------------------------------------------------------------
# Fungsi lama (dipertahankan agar tidak ada import yang rusak di modul lain)
# ---------------------------------------------------------------------------

def get_theme_mode() -> str:
    """Deprecated: pakai native Streamlit theme. Kembalikan 'light' sebagai default."""
    return "light"

def toggle_theme_mode() -> None:
    """Deprecated: pakai native Streamlit theme menu."""
    pass
