"""
views/sesi.py — Halaman Daftar Sesi (UC-04) + Detail Sesi.

Tampilan dikontrol oleh st.session_state["sesi_terpilih"]:
  - Kosong / None : Daftar Sesi (tabel + filter + paginasi)
  - Berisi id_sesi : Detail Sesi (gauge, urutan kejadian + attention, banner)

PENTING — Label tampilan vs klasifikasi database:
  Label tampilan dihitung dari skor di sisi klien untuk membantu tim IT
  memprioritaskan peninjauan secara visual (skor >= 0.7 → "Bot",
  skor <= 0.3 → "Manusia", selain itu → "Perlu tinjau").
  Ini BUKAN mengubah kolom `klasifikasi` di HASIL_DETEKSI yang tetap
  dipakai sebagai dasar penindakan akses di UC-03. Keduanya bersumber
  dari data yang sama tetapi memiliki fungsi yang berbeda.
"""

from __future__ import annotations

import streamlit as st

from db import get_connection
from utils.style import badge, page_header, skor_bar
from utils.klasifikasi import klasifikasi_skor

# ---------------------------------------------------------------------------
# Konstanta
# ---------------------------------------------------------------------------
_BARIS_PER_HALAMAN = 10

# event_type yang dianggap sebagai aksi "keranjang/pembelian"
# Berdasarkan nilai unik di DB: 'view', 'cart', 'purchase'
_EVENT_KERANJANG = {"cart", "purchase"}

# Pemetaan label tampilan ke jenis badge (untuk utils.style.badge())
_JENIS_BADGE: dict[str, str] = {
    "Bot":          "bot",
    "Manusia":      "manusia",
    "Perlu tinjau": "tinjau",
    "Perlu Tinjau": "tinjau",
    "bot":          "bot",
    "manusia":      "manusia",
    "perlu tinjau": "tinjau",
}


# ---------------------------------------------------------------------------
# Query helpers — semua read-only
# ---------------------------------------------------------------------------

def _ambil_semua_sesi() -> list[dict]:
    """Gabungan SESI + HASIL_DETEKSI + waktu_akhir dari KEJADIAN."""
    sql = """
    SELECT
        s.id_sesi, s.user_session, s.waktu_mulai, s.jumlah_kejadian,
        h.skor, h.klasifikasi, h.latensi_ms,
        (
            SELECT MAX(k.event_time)
            FROM   KEJADIAN k
            WHERE  k.id_sesi = s.id_sesi
        ) AS waktu_akhir
    FROM  SESI s
    LEFT JOIN HASIL_DETEKSI h ON h.id_sesi = s.id_sesi
    ORDER BY s.waktu_mulai DESC
    """
    with get_connection() as conn:
        rows = conn.execute(sql).fetchall()
    return [dict(r) for r in rows]


def _ambil_sesi_by_id(id_sesi: str) -> dict | None:
    """Ambil satu sesi beserta hasil deteksi dari DB."""
    sql = """
    SELECT
        s.id_sesi, s.user_session, s.waktu_mulai, s.jumlah_kejadian,
        h.skor, h.klasifikasi, h.latensi_ms,
        (
            SELECT MAX(k.event_time)
            FROM   KEJADIAN k
            WHERE  k.id_sesi = s.id_sesi
        ) AS waktu_akhir
    FROM  SESI s
    LEFT JOIN HASIL_DETEKSI h ON h.id_sesi = s.id_sesi
    WHERE s.id_sesi = ?
    LIMIT 1
    """
    with get_connection() as conn:
        row = conn.execute(sql, (id_sesi,)).fetchone()
    return dict(row) if row else None


def _ambil_kejadian_sesi(id_sesi: str) -> list[dict]:
    """Ambil semua KEJADIAN untuk satu sesi, urut event_time ASC."""
    sql = """
    SELECT id_kejadian, id_sesi, event_time, event_type, jeda_detik
    FROM   KEJADIAN
    WHERE  id_sesi = ?
    ORDER  BY event_time ASC
    """
    with get_connection() as conn:
        rows = conn.execute(sql, (id_sesi,)).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Logika label tampilan (bukan klasifikasi DB)
# ---------------------------------------------------------------------------

def _label_tampilan(skor: float | None, klas_db: str | None = None) -> str:
    """
    Hitung atau ambil label tampilan sesi.
    Menggunakan kolom klasifikasi dari DB jika tersedia, atau hitung dari skor:
    skor >= 0.7 → "Bot" | <= 0.3 → "Manusia" | selain itu → "Perlu Tinjau"
    """
    if klas_db and str(klas_db).strip():
        val = str(klas_db).strip()
        norm = val.title() if val.islower() else val
        if norm == "Perlu tinjau":
            norm = "Perlu Tinjau"
        return norm
    if skor is None:
        return "Perlu Tinjau"
    return klasifikasi_skor(skor)


def _level_risiko(skor: float | None) -> str:
    """Teks level risiko untuk banner interpretasi."""
    if skor is None:
        return "TIDAK DIKETAHUI"
    if skor >= 0.85:
        return "SANGAT TINGGI"
    if skor >= 0.5:
        return "TINGGI"
    return "RENDAH"


# ---------------------------------------------------------------------------
# Format helpers
# ---------------------------------------------------------------------------

def _format_waktu(dt_str: str | None) -> str:
    """Ekstrak HH:MM dari string datetime SQLite."""
    if not dt_str:
        return "—"
    try:
        bagian = dt_str.replace("T", " ").split(" ")
        return bagian[1][:5] if len(bagian) > 1 else dt_str[:5]
    except Exception:
        return str(dt_str)[:5]


def _format_durasi(mulai: str | None, akhir: str | None) -> str:
    """Hitung selisih waktu_akhir − waktu_mulai → 'Xm Ys'."""
    if not mulai or not akhir:
        return "—"
    try:
        from datetime import datetime
        fmt = "%Y-%m-%d %H:%M:%S"
        t_mulai = datetime.strptime(mulai.replace("T", " ").split(".")[0], fmt)
        t_akhir = datetime.strptime(akhir.replace("T", " ").split(".")[0], fmt)
        delta = int((t_akhir - t_mulai).total_seconds())
        if delta < 0:
            return "—"
        menit, detik = divmod(delta, 60)
        return f"{menit}m {detik}s"
    except Exception:
        return "—"


# ---------------------------------------------------------------------------
# Render: Daftar Sesi (tabel)
# ---------------------------------------------------------------------------

_HEADER_COLS  = [1.6, 0.9, 0.9, 0.8, 1.5, 1.0, 1.3, 1.1]
_HEADER_LABELS = [
    "ID SESI", "MULAI", "DURASI", "KEJADIAN",
    "SKOR BOT", "LATENSI", "KLASIFIKASI", "",
]


def _render_header_tabel() -> None:
    cols = st.columns(_HEADER_COLS)
    for col, label in zip(cols, _HEADER_LABELS):
        col.markdown(
            f'<div style="font-size:0.72rem; font-weight:600; color:var(--text-secondary); '
            f'text-transform:uppercase; letter-spacing:0.05em; padding:6px 0 4px 0;">'
            f'{label}</div>',
            unsafe_allow_html=True,
        )
    st.markdown(
        '<hr style="border:none; border-top:1px solid var(--border-active); margin:0 0 4px 0;">',
        unsafe_allow_html=True,
    )


def _render_baris(baris: dict) -> None:
    """Render satu baris data sesi + tombol Lihat Detail."""
    id_sesi = baris.get("id_sesi", "—")
    cols = st.columns(_HEADER_COLS)

    skor  = baris.get("skor")
    label = _label_tampilan(skor, baris.get("klasifikasi"))
    jenis = _JENIS_BADGE.get(label, "tinjau")

    # Kolom 0: ID SESI
    cols[0].markdown(
        f'<span style="font-size:0.85rem; color:var(--text-primary); '
        f'font-family:var(--font-mono); font-weight:600;">{id_sesi}</span>',
        unsafe_allow_html=True,
    )
    # Kolom 1: MULAI
    cols[1].markdown(
        f'<span style="font-size:0.85rem; color:var(--text-secondary);">'
        f'{_format_waktu(baris.get("waktu_mulai"))}</span>',
        unsafe_allow_html=True,
    )
    # Kolom 2: DURASI
    cols[2].markdown(
        f'<span style="font-size:0.85rem; color:var(--text-secondary);">'
        f'{_format_durasi(baris.get("waktu_mulai"), baris.get("waktu_akhir"))}</span>',
        unsafe_allow_html=True,
    )
    # Kolom 3: KEJADIAN
    cols[3].markdown(
        f'<span style="font-size:0.85rem; color:var(--text-secondary); font-variant-numeric:tabular-nums;">'
        f'{baris.get("jumlah_kejadian", "—")}</span>',
        unsafe_allow_html=True,
    )
    # Kolom 4: SKOR BOT
    if skor is not None:
        cols[4].markdown(skor_bar(skor), unsafe_allow_html=True)
    else:
        cols[4].markdown(
            '<span style="font-size:0.85rem; color:var(--text-secondary);">—</span>',
            unsafe_allow_html=True,
        )
    # Kolom 5: LATENSI
    latensi = baris.get("latensi_ms")
    teks_latensi = f"{round(latensi)} ms" if latensi is not None else "—"
    cols[5].markdown(
        f'<span style="font-size:0.85rem; color:var(--text-secondary); font-variant-numeric:tabular-nums;">'
        f'{teks_latensi}</span>',
        unsafe_allow_html=True,
    )
    # Kolom 6: KLASIFIKASI — badge label tampilan
    cols[6].markdown(badge(label, jenis), unsafe_allow_html=True)

    # Kolom 7: tombol Lihat Detail
    if cols[7].button("Lihat Detail", key=f"detail_{id_sesi}"):
        st.session_state["sesi_terpilih"] = id_sesi
        st.rerun()

    st.markdown(
        '<hr style="border:none; border-top:1px solid var(--border-surface); margin:2px 0;">',
        unsafe_allow_html=True,
    )


def _render_daftar_sesi(semua_sesi: list[dict], total: int) -> None:
    """Render tampilan Daftar Sesi lengkap dengan filter + paginasi."""

    # ── Header ──────────────────────────────────────────────────────────────
    st.markdown(
        page_header("Daftar Sesi", f"{total} sesi", badge_text="Batch demonstrasi"),
        unsafe_allow_html=True,
    )

    # ── State kosong ─────────────────────────────────────────────────────────
    if total == 0:
        st.info(
            "Belum ada sesi tersimpan. "
            "Unggah data terlebih dahulu melalui menu **Unggah**.",
        )
        return

    # ── Baris kontrol ────────────────────────────────────────────────────────
    kol_cari, kol_filter, kol_sort = st.columns([3, 2, 2])

    with kol_cari:
        teks_cari = st.text_input(
            "Cari",
            placeholder="Cari ID sesi atau user hash...",
            label_visibility="collapsed",
        )
    with kol_filter:
        # Label tampilan: murni untuk prioritisasi peninjauan tim IT.
        # Bukan mengubah kolom klasifikasi DB — lihat docstring modul.
        filter_label = st.radio(
            "Filter",
            options=["Semua", "Bot", "Perlu tinjau", "Manusia"],
            horizontal=True,
            label_visibility="collapsed",
        )
    with kol_sort:
        urutan = st.selectbox(
            "Urutkan",
            options=["Skor tertinggi", "Skor terendah", "Latensi tertinggi", "Waktu terbaru"],
            label_visibility="collapsed",
        )

    # ── Filter & sort ────────────────────────────────────────────────────────
    if teks_cari:
        teks_lower = teks_cari.lower()
        semua_sesi = [
            b for b in semua_sesi
            if teks_lower in (b.get("id_sesi") or "").lower()
            or teks_lower in (b.get("user_session") or "").lower()
        ]
    if filter_label != "Semua":
        semua_sesi = [b for b in semua_sesi if _label_tampilan(b.get("skor")) == filter_label]
    if urutan == "Skor tertinggi":
        semua_sesi.sort(key=lambda b: b.get("skor") or 0.0, reverse=True)
    elif urutan == "Skor terendah":
        semua_sesi.sort(key=lambda b: b.get("skor") or 0.0)
    elif urutan == "Latensi tertinggi":
        semua_sesi.sort(key=lambda b: b.get("latensi_ms") or 0.0, reverse=True)

    # ── Paginasi ─────────────────────────────────────────────────────────────
    total_filter = len(semua_sesi)
    total_halaman = max(1, -(-total_filter // _BARIS_PER_HALAMAN))

    kunci_state = f"sesi_halaman_{teks_cari}_{filter_label}_{urutan}"
    if "sesi_halaman_aktif" not in st.session_state:
        st.session_state["sesi_halaman_aktif"] = 1
    if st.session_state.get("sesi_kunci_terakhir") != kunci_state:
        st.session_state["sesi_halaman_aktif"] = 1
        st.session_state["sesi_kunci_terakhir"] = kunci_state

    halaman_aktif = max(1, min(st.session_state["sesi_halaman_aktif"], total_halaman))
    st.session_state["sesi_halaman_aktif"] = halaman_aktif

    idx_awal = (halaman_aktif - 1) * _BARIS_PER_HALAMAN
    baris_halaman = semua_sesi[idx_awal: idx_awal + _BARIS_PER_HALAMAN]

    # ── Tabel ────────────────────────────────────────────────────────────────
    st.markdown('<div style="margin-top:8px;">', unsafe_allow_html=True)
    if total_filter == 0:
        st.markdown(
            '<div style="text-align:center; color:var(--text-secondary); padding:32px 0; font-size:0.9rem;">'
            'Tidak ada sesi yang cocok dengan filter saat ini.</div>',
            unsafe_allow_html=True,
        )
    else:
        _render_header_tabel()
        for baris in baris_halaman:
            _render_baris(baris)
    st.markdown('</div>', unsafe_allow_html=True)

    # ── Navigasi paginasi ────────────────────────────────────────────────────
    if total_halaman > 1:
        st.markdown('<div style="height:8px;"></div>', unsafe_allow_html=True)
        kol_prev, kol_info, kol_next = st.columns([1, 3, 1])
        with kol_prev:
            if st.button("‹ Sebelumnya", disabled=(halaman_aktif <= 1),
                         width="stretch", key="sesi_prev"):
                st.session_state["sesi_halaman_aktif"] = halaman_aktif - 1
                st.rerun()
        with kol_info:
            st.markdown(
                f'<div style="text-align:center; font-size:0.85rem; color:var(--text-secondary); '
                f'padding-top:6px;">Halaman {halaman_aktif} dari {total_halaman} '
                f'&nbsp;·&nbsp; {total_filter} sesi</div>',
                unsafe_allow_html=True,
            )
        with kol_next:
            if st.button("Selanjutnya ›", disabled=(halaman_aktif >= total_halaman),
                         width="stretch", key="sesi_next"):
                st.session_state["sesi_halaman_aktif"] = halaman_aktif + 1
                st.rerun()


# ---------------------------------------------------------------------------
# Render: Detail Sesi
# ---------------------------------------------------------------------------

def _coba_infer_attention(kejadian_list: list[dict]) -> tuple[float | None, list[float] | None, bool]:
    """
    Coba jalankan tokenisasi + infer_transformer_dengan_attention.

    Kembalian: (skor, bobot_list, is_transformer)
    Jika model tidak ada / bukan transformer → (None, None, False)
    """
    from model_loader import MODEL_FILES, MODELS_DIR, infer_transformer_dengan_attention, load_model, load_tokenizer

    # Cek apakah checkpoint transformer ada
    transformer_path = MODELS_DIR / MODEL_FILES.get("transformer", "")
    if not transformer_path.exists():
        return None, None, False

    tokenizer_path = MODELS_DIR / "tokenizer.pkl"
    if not tokenizer_path.exists():
        return None, None, False

    try:
        import pandas as pd  # noqa: PLC0415
        tokenizer = load_tokenizer()
        model = load_model("transformer")

        df_sesi = pd.DataFrame(kejadian_list)
        # Pastikan kolom yang dibutuhkan ada (isi kolom opsional dengan default)
        for col in ["category_code", "price"]:
            if col not in df_sesi.columns:
                df_sesi[col] = 0

        tokens = tokenizer.encode_session(df_sesi)
        skor, bobot = infer_transformer_dengan_attention(model, tokens)
        return skor, bobot, True
    except Exception:
        return None, None, False


def _render_gauge(skor: float) -> None:
    """Render gauge lingkaran Plotly untuk skor 0-1."""
    try:
        import plotly.graph_objects as go  # noqa: PLC0415
        
        warna_bar = "#EF4444" if skor >= 0.5 else "#10B981"
        level = _level_risiko(skor)

        fig = go.Figure(go.Indicator(
            mode="gauge+number",
            value=round(skor, 3),
            number={"valueformat": ".2f"},
            gauge={
                "axis": {"range": [0, 1], "tickwidth": 1},
                "bar": {"color": warna_bar, "thickness": 0.25},
                "borderwidth": 0,
                "steps": [
                    {"range": [0, 0.5], "color": "rgba(16, 185, 129, 0.15)"},
                    {"range": [0.5, 1], "color": "rgba(239, 68, 68, 0.15)"},
                ],
                "threshold": {
                    "line": {"color": warna_bar, "width": 3},
                    "thickness": 0.85,
                    "value": skor,
                },
            },
            title={"text": f'<span style="font-size:13px; opacity:0.8;">{level}</span>',
                   "font": {"family": "Poppins, Inter, sans-serif"}},
        ))
        fig.update_layout(
            margin=dict(t=20, b=0, l=20, r=20),
            height=220,
        )
        st.plotly_chart(fig, width='stretch', theme="streamlit")
    except ImportError:
        st.metric("Skor Bot", f"{skor:.2f}")


def _render_kartu_skor(data: dict, kejadian_list: list[dict]) -> None:
    """Kartu kiri Detail Sesi: gauge + statistik."""
    skor = data.get("skor")

    st.markdown(
        '<div style="font-size:0.72rem; font-weight:600; color:var(--text-secondary); '
        'text-transform:uppercase; letter-spacing:0.06em; margin-bottom:8px;">Skor Deteksi</div>',
        unsafe_allow_html=True,
    )

    if skor is not None:
        _render_gauge(skor)
    else:
        st.markdown(
            '<div style="color:var(--text-secondary); font-size:0.9rem; padding:20px 0;">Belum ada skor</div>',
            unsafe_allow_html=True,
        )

    # ── Statistik ringkas ────────────────────────────────────────────────────
    durasi = _format_durasi(data.get("waktu_mulai"), data.get("waktu_akhir"))
    n_kejadian = data.get("jumlah_kejadian") or len(kejadian_list)

    # Kecepatan klik: rata-rata jeda_detik
    jedas = [k.get("jeda_detik") for k in kejadian_list if k.get("jeda_detik") is not None]
    kecepatan = (
        f"{sum(jedas)/len(jedas):.2f} dtk/aksi"
        if jedas else "—"
    )

    # Rasio keranjang: % kejadian cart/purchase
    n_keranjang = sum(1 for k in kejadian_list if (k.get("event_type") or "") in _EVENT_KERANJANG)
    rasio_keranjang = (
        f"{n_keranjang / len(kejadian_list) * 100:.0f}%" if kejadian_list else "—"
    )

    user_hash = data.get("user_session") or "—"
    user_hash_pendek = (user_hash[:5] + "...") if len(user_hash) > 5 else user_hash

    stats = [
        ("Kejadian",         str(n_kejadian)),
        ("Durasi",           durasi),
        ("Kecepatan klik",   kecepatan),
        ("Rasio keranjang",  rasio_keranjang),
        ("User hash",        user_hash_pendek),
    ]
    for label_stat, nilai_stat in stats:
        st.markdown(
            f'<div style="display:flex; justify-content:space-between; '
            f'padding:6px 0; border-bottom:1px solid var(--border-surface);">'
            f'  <span style="font-size:0.82rem; color:var(--text-secondary); font-weight:500;">{label_stat}</span>'
            f'  <span style="font-size:0.82rem; color:var(--text-primary); font-weight:600; font-family:var(--font-mono); font-variant-numeric:tabular-nums;">'
            f'{nilai_stat}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )


def _render_kartu_attention(
    kejadian_list: list[dict],
    bobot: list[float] | None,
    is_transformer: bool,
) -> tuple[dict | None, float | None]:
    """
    Kartu kanan: urutan kejadian + bar attention.
    Kembalian: (kejadian_tertinggi, bobot_tertinggi) untuk banner.
    """
    st.markdown(
        '<div style="display:flex; justify-content:space-between; align-items:center; '
        'margin-bottom:8px;">'
        '  <div style="font-size:0.72rem; font-weight:600; color:var(--text-secondary); '
        '  text-transform:uppercase; letter-spacing:0.06em;">Urutan Kejadian &amp; Bobot Attention</div>'
        '  <div style="font-size:0.7rem; color:var(--text-secondary); font-style:italic;">'
        '  makin merah = makin berpengaruh</div>'
        '</div>',
        unsafe_allow_html=True,
    )

    if not is_transformer:
        st.info(
            "Visualisasi bobot attention hanya tersedia untuk model Transformer.",
            icon="ℹ️",
        )
        # Render kejadian tanpa bobot
        for k in kejadian_list:
            st.markdown(
                f'<div style="display:flex; gap:12px; padding:4px 0; '
                f'border-bottom:1px solid var(--text-primary); font-size:0.82rem;">'
                f'  <span style="color:var(--text-secondary); min-width:40px;">{_format_waktu(k.get("event_time"))}</span>'
                f'  <span style="color:var(--text-primary);">{k.get("event_type", "—")}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )
        return None, None

    # ── Normalize bobot ke [0,1] untuk lebar bar ─────────────────────────────
    bobot = bobot or []
    n = len(kejadian_list)
    bobot_pad = (bobot + [0.0] * n)[:n]  # sesuaikan panjang
    bobot_max = max(bobot_pad) if bobot_pad else 1.0
    bobot_norm = [b / bobot_max if bobot_max > 0 else 0 for b in bobot_pad]

    kejadian_tertinggi = None
    bobot_tertinggi = None
    if bobot_pad:
        idx_max = bobot_pad.index(max(bobot_pad))
        if idx_max < len(kejadian_list):
            kejadian_tertinggi = kejadian_list[idx_max]
            bobot_tertinggi = bobot_pad[idx_max]

    _BAR_LEBAR_MAX = 120  # px

    for i, k in enumerate(kejadian_list):
        b_norm = bobot_norm[i] if i < len(bobot_norm) else 0.0
        b_raw  = bobot_pad[i]  if i < len(bobot_pad)  else 0.0
        lebar  = int(_BAR_LEBAR_MAX * b_norm)
        # Warna: merah semakin intens sesuai bobot
        opacity = max(0.15, b_norm)
        warna_hex = f"rgba(217, 48, 37, {opacity:.2f})"

        st.markdown(
            f'<div style="display:flex; align-items:center; gap:10px; '
            f'padding:6px 0; border-bottom:1px solid var(--border-surface);">'
            f'  <span style="font-size:0.78rem; color:var(--text-secondary); font-family:var(--font-mono); min-width:42px; flex-shrink:0;">'
            f'{_format_waktu(k.get("event_time"))}</span>'
            f'  <span style="font-size:0.82rem; color:var(--text-primary); font-weight:600; min-width:75px; flex-shrink:0;">'
            f'{k.get("event_type", "—")}</span>'
            f'  <div style="width:{_BAR_LEBAR_MAX}px; height:6px; background:var(--border-surface); '
            f'border-radius:999px; overflow:hidden; flex-shrink:0;">'
            f'    <div style="width:{lebar}px; height:100%; background:{warna_hex}; '
            f'    border-radius:999px;"></div>'
            f'  </div>'
            f'  <span style="font-size:0.75rem; color:var(--text-secondary); font-family:var(--font-mono); font-variant-numeric:tabular-nums;">'
            f'{b_raw:.3f}</span>'
            f'</div>',
            unsafe_allow_html=True,
        )

    return kejadian_tertinggi, bobot_tertinggi


def _render_banner_interpretasi(
    data: dict,
    kejadian_tertinggi: dict | None,
    bobot_tertinggi: float | None,
    is_transformer: bool,
) -> None:
    """Banner interpretasi full-width di bawah kartu."""
    skor = data.get("skor")
    label = _label_tampilan(skor, data.get("klasifikasi"))
    jenis = _JENIS_BADGE.get(label, "tinjau")

    warna_bg = {
        "bot":     "#7F1D1D",
        "manusia": "#064E3B",
        "tinjau":  "#78350F",
    }[jenis]
    warna_border = {
        "bot":     "#991B1B",
        "manusia": "#047857",
        "tinjau":  "#92400E",
    }[jenis]
    warna_teks = {
        "bot":     "#FCA5A5",
        "manusia": "#6EE7B7",
        "tinjau":  "#FCD34D",
    }[jenis]

    if is_transformer and kejadian_tertinggi and bobot_tertinggi is not None:
        event_type_top = kejadian_tertinggi.get("event_type", "—")
        jam_top        = _format_waktu(kejadian_tertinggi.get("event_time"))
        bobot_teks     = f"{bobot_tertinggi:.3f}"
        isi = (
            f"Keputusan <strong>{label}</strong> dipengaruhi oleh kejadian "
            f"<strong>{event_type_top}</strong> pada <strong>{jam_top}</strong>, "
            f"dengan bobot attention <strong>{bobot_teks}</strong>."
        )
    else:
        isi = (
            f"Sesi ini diklasifikasikan sebagai <strong>{label}</strong> "
            f"berdasarkan analisis pola perilaku."
        )

    st.markdown(
        f'<div style="margin-top:16px; padding:14px 18px; border-radius:10px; '
        f'background-color:{warna_bg}; border:1px solid {warna_border}; '
        f'font-size:0.875rem; color:{warna_teks}; line-height:1.5; font-weight:500;">'
        f'{isi}'
        f'</div>',
        unsafe_allow_html=True,
    )


def _render_detail_sesi(id_sesi: str) -> None:
    """Render tampilan Detail Sesi."""

    data = _ambil_sesi_by_id(id_sesi)
    if not data:
        st.error(f"Sesi '{id_sesi}' tidak ditemukan di database.")
        return

    kejadian_list = _ambil_kejadian_sesi(id_sesi)
    skor  = data.get("skor")
    label = _label_tampilan(skor, data.get("klasifikasi"))
    jenis = _JENIS_BADGE.get(label, "tinjau")

    # ── Breadcrumb + tombol Kembali ──────────────────────────────────────────
    kol_bc, kol_kembali = st.columns([5, 1])
    with kol_bc:
        st.markdown(
            f'<div style="display:flex; align-items:center; gap:10px; margin-bottom:4px;">'
            f'  <span style="font-size:0.85rem; color:var(--text-secondary);">Daftar Sesi</span>'
            f'  <span style="color:var(--border-active);">/</span>'
            f'  <span style="font-size:0.85rem; color:var(--text-primary); '
            f'  font-family:var(--font-mono); font-weight:600;">{id_sesi}</span>'
            f'  &nbsp;{badge(label, jenis)}'
            f'</div>',
            unsafe_allow_html=True,
        )
    with kol_kembali:
        if st.button("← Kembali", key="sesi_kembali"):
            st.session_state.pop("sesi_terpilih", None)
            st.rerun()

    st.markdown(
        '<hr style="border:none; border-top:1px solid var(--border-surface); margin:8px 0 16px 0;">',
        unsafe_allow_html=True,
    )

    # ── Coba infer attention (hanya transformer) ─────────────────────────────
    skor_attn, bobot, is_transformer = _coba_infer_attention(kejadian_list)

    # ── Dua kartu utama: kiri (skor) + kanan (attention) ────────────────────
    kol_kiri, kol_kanan = st.columns([1, 1.8])

    with kol_kiri:
        with st.container(border=True):
            _render_kartu_skor(data, kejadian_list)

    with kol_kanan:
        with st.container(border=True, height=460):
            kejadian_tertinggi, bobot_tertinggi = _render_kartu_attention(
                kejadian_list, bobot, is_transformer
            )

    # ── Banner interpretasi ──────────────────────────────────────────────────
    _render_banner_interpretasi(data, kejadian_tertinggi, bobot_tertinggi, is_transformer)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def render() -> None:
    """
    Render halaman Sesi — dipanggil dari app.py.

    Routing berdasarkan st.session_state["sesi_terpilih"]:
      - Ada isinya → Detail Sesi
      - Kosong     → Daftar Sesi
    """
    id_terpilih = st.session_state.get("sesi_terpilih")

    if id_terpilih:
        _render_detail_sesi(id_terpilih)
    else:
        semua_sesi = _ambil_semua_sesi()
        _render_daftar_sesi(semua_sesi, total=len(semua_sesi))
