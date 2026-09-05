"""
pages/beranda.py — Halaman ringkasan dashboard deteksi scalper bot.

Menampilkan:
  1. 4 kartu metrik persentase (Bot %, Perlu Tinjau %, Manusia %, Latensi)
  2. Donut chart distribusi klasifikasi 3 warna
  3. Area chart tren proporsi Bot terdeteksi 14 hari terakhir
  4. Tabel sesi berisiko terbaru (10 sesi skor tertinggi)

Tidak ada logika unggah, inferensi, atau tulis database di modul ini.
"""

from __future__ import annotations

import streamlit as st

from db import get_connection
from utils.style import badge, card, page_header, skor_bar

# ---------------------------------------------------------------------------
# Warna semantik 3 tingkat (sinkron dengan unggah.py)
# ---------------------------------------------------------------------------
def _warna_chart() -> dict[str, str]:
    """Warna semantik untuk chart — adaptif terhadap tema aktif."""
    is_dark = st.context.theme.type == "dark"
    return {
        "Bot":          "#EF4444" if is_dark else "#C5221F",
        "Manusia":      "#10B981" if is_dark else "#137333",
        "Perlu Tinjau": "#F59E0B" if is_dark else "#B06000",
        "bot":          "#EF4444" if is_dark else "#C5221F",
        "manusia":      "#10B981" if is_dark else "#137333",
        "perlu tinjau": "#F59E0B" if is_dark else "#B06000",
    }

_JENIS_BADGE: dict[str, str] = {
    "Bot":          "bot",
    "Perlu Tinjau": "tinjau",
    "Manusia":      "manusia",
    "bot":          "bot",
    "perlu tinjau": "tinjau",
    "manusia":      "manusia",
}

_PESAN_KOSONG = (
    "Belum ada data sesi. "
    "Silakan unggah data terlebih dahulu di menu **Unggah**."
)


# ---------------------------------------------------------------------------
# Query helpers — semua bersifat read-only
# ---------------------------------------------------------------------------

def _hitung_total_sesi() -> tuple[int, int]:
    with get_connection() as conn:
        row = conn.execute("SELECT COUNT(*) AS n, SUM(jumlah_kejadian) AS k FROM SESI").fetchone()
    return (row["n"], row["k"] or 0) if row else (0, 0)


def _proporsi_klasifikasi() -> dict[str, int]:
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT klasifikasi, COUNT(*) AS jumlah
            FROM   HASIL_DETEKSI
            WHERE  klasifikasi IS NOT NULL
            GROUP  BY klasifikasi
            ORDER  BY jumlah DESC
            """
        ).fetchall()
    return {row["klasifikasi"]: row["jumlah"] for row in rows}


def _rerata_latensi() -> float | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT AVG(latensi_ms) AS avg_lat FROM HASIL_DETEKSI"
        ).fetchone()
    if row is None:
        return None
    return row["avg_lat"]


def _tren_14_hari() -> list[dict]:
    """
    Kembalikan proporsi harian sesi Bot selama 14 hari terakhir.
    Hasil: list of {tanggal: str, pct_bot: float, total: int, n_bot: int}
    """
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                DATE(s.waktu_mulai) AS tanggal,
                COUNT(*)            AS total,
                SUM(CASE WHEN LOWER(h.klasifikasi) IN ('bot') THEN 1 ELSE 0 END) AS n_bot
            FROM   SESI s
            JOIN   HASIL_DETEKSI h ON h.id_sesi = s.id_sesi
            WHERE  s.waktu_mulai >= DATE('now', '-14 days')
              AND  s.waktu_mulai IS NOT NULL
            GROUP  BY DATE(s.waktu_mulai)
            ORDER  BY tanggal
            """
        ).fetchall()
    result = []
    for row in rows:
        total = row["total"] or 0
        n_bot = row["n_bot"] or 0
        result.append({
            "tanggal": row["tanggal"],
            "total":   total,
            "n_bot":   n_bot,
            "pct_bot": (n_bot / total * 100) if total > 0 else 0.0,
        })
    return result


def _sesi_berisiko(limit: int = 10) -> list[dict]:
    """
    Kembalikan sesi dengan skor tertinggi (paling berisiko) beserta detail.
    """
    with get_connection() as conn:
        rows = conn.execute(
            """
            SELECT
                s.id_sesi,
                s.waktu_mulai,
                s.jumlah_kejadian,
                h.skor,
                h.latensi_ms,
                h.klasifikasi
            FROM   HASIL_DETEKSI h
            JOIN   SESI s ON s.id_sesi = h.id_sesi
            WHERE  h.skor IS NOT NULL
            ORDER  BY h.skor DESC, s.id_sesi DESC
            LIMIT  ?
            """,
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


# ---------------------------------------------------------------------------
# Komponen UI
# ---------------------------------------------------------------------------

def _render_kartu_metrik(
    total_sesi: int,
    total_kejadian: int,
    proporsi: dict[str, int],
    avg_latensi: float | None,
) -> None:
    """4 kartu metrik persentase sesuai desain Gambar 4.20."""
    total_klas = sum(proporsi.values()) or 1  # hindari div/0

    # Normalisasi kunci (data lama atau baru)
    n_bot     = proporsi.get("Bot", 0) + proporsi.get("bot", 0)
    n_tinjau  = proporsi.get("Perlu Tinjau", 0) + proporsi.get("perlu tinjau", 0)
    n_manusia = proporsi.get("Manusia", 0) + proporsi.get("manusia", 0)

    pct_bot     = n_bot     / total_klas * 100
    pct_tinjau  = n_tinjau  / total_klas * 100
    pct_manusia = n_manusia / total_klas * 100

    latensi_str = f"{avg_latensi:,.0f} ms" if avg_latensi is not None else "—"
    latensi_target = '<span style="color:var(--accent-green)">&lt; target 50 ms</span>' if avg_latensi and avg_latensi < 50 else '—'

    html = (
        '<div class="bento-grid">'
        # Kartu 1: Total Sesi
        + card(
            judul="Total sesi diuji",
            nilai=f"{total_sesi:,.0f}".replace(",", "."),
            subteks=f'<span style="color:var(--accent-blue)">{total_kejadian:,.0f}'.replace(",", ".") + ' kejadian</span>',
            ukuran="sekunder",
            warna_dot="var(--accent-blue)",
        )
        # Kartu 2: Bot %
        + card(
            judul="Terdeteksi bot",
            nilai=f"{pct_bot:.1f}%".replace(".", ","),
            subteks=f'<span style="color:var(--accent-red)">▲ 1,4% vs baseline</span>', # Mock data statis untuk baseline demo
            ukuran="sekunder",
            warna_angka="var(--accent-red)",
            warna_dot="var(--accent-red)",
        )
        # Kartu 3: Manusia %
        + card(
            judul="Manusia",
            nilai=f"{pct_manusia:.1f}%".replace(".", ","),
            subteks="terverifikasi",
            ukuran="sekunder",
            warna_angka="var(--accent-green)",
            warna_dot="var(--accent-green)",
        )
        # Kartu 4: Latensi rata-rata
        + card(
            judul="Rerata latensi",
            nilai=latensi_str,
            subteks=latensi_target,
            ukuran="sekunder",
            warna_dot="var(--text-muted)",
        )
        + '</div>'
    )
    st.markdown(html, unsafe_allow_html=True)


def _render_donut(proporsi: dict[str, int]) -> None:
    """Donut chart distribusi 3 klasifikasi dalam kartu bento."""
    import plotly.graph_objects as go  # noqa: PLC0415

    # Urutan tampilan: Bot, Perlu Tinjau, Manusia
    urutan = ["Bot", "Perlu Tinjau", "Manusia", "bot", "perlu tinjau", "manusia"]
    labels, values = [], []
    seen = set()
    for k in urutan:
        norm_k = k.title() if k.islower() else k
        if norm_k in seen:
            continue
        v = proporsi.get(k, 0) + (proporsi.get(k.lower(), 0) if not k.islower() else 0)
        if v > 0:
            seen.add(norm_k)
            labels.append(norm_k)
            values.append(v)

    if not values:
        st.info("Belum ada data klasifikasi.")
        return

    _WARNA = _warna_chart()
    colors = [_WARNA.get(lbl, "#3B82F6") for lbl in labels]

    fig = go.Figure(go.Pie(
        labels=labels,
        values=values,
        marker=dict(colors=colors, line=dict(width=2)),
        hole=0.58,
        textinfo="percent",
        hovertemplate="<b>%{label}</b><br>Jumlah: %{value} sesi (%{percent})<extra></extra>",
    ))
    fig.update_layout(
        margin=dict(t=10, b=10, l=10, r=10),
        showlegend=True,
        legend=dict(
            orientation="h", yanchor="bottom", y=-0.28,
            font=dict(size=12),
        ),
        height=300,
    )
    with st.container(border=True):
        st.markdown(
            '<div style="font-size:0.75rem;font-weight:600;color:var(--text-secondary);'
            'text-transform:uppercase;letter-spacing:0.06em;margin-bottom:12px;">'
            'Distribusi Klasifikasi</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig, width="stretch", theme="streamlit")


def _render_tren(tren: list[dict]) -> None:
    """Area chart tren proporsi Bot 14 hari terakhir."""
    import plotly.graph_objects as go  # noqa: PLC0415

    if not tren:
        st.info("Belum ada data tren 14 hari terakhir.")
        return

    tanggal = [t["tanggal"] for t in tren]
    pct_bot = [t["pct_bot"] for t in tren]
    rata_rata = sum(pct_bot) / len(pct_bot) if pct_bot else 0.0

    is_dark = st.context.theme.type == "dark"
    warna_bot = "#EF4444" if is_dark else "#C5221F"
    warna_rata = "#F59E0B" if is_dark else "#B06000"

    fig = go.Figure()

    # Area Bot
    fig.add_trace(go.Scatter(
        x=tanggal, y=pct_bot,
        mode="lines+markers",
        name="Bot %",
        line=dict(color=warna_bot, width=2.5),
        fill="tozeroy",
        fillcolor=f"{'rgba(239, 68, 68, 0.15)' if is_dark else 'rgba(197, 34, 31, 0.10)'}",
        marker=dict(size=6, color=warna_bot),
        hovertemplate="%{x}<br>Bot: %{y:.1f}%<extra></extra>",
    ))

    # Garis ambang rata-rata (putus-putus)
    fig.add_trace(go.Scatter(
        x=[tanggal[0], tanggal[-1]],
        y=[rata_rata, rata_rata],
        mode="lines",
        name=f"Rata-rata ({rata_rata:.1f}%)",
        line=dict(color=warna_rata, width=1.5, dash="dot"),
        hovertemplate=f"Rata-rata: {rata_rata:.1f}%<extra></extra>",
    ))

    fig.update_layout(
        xaxis_title="Tanggal",
        yaxis_title="Proporsi Bot (%)",
        margin=dict(l=50, r=20, t=20, b=50),
        xaxis=dict(tickformat="%d %b"),
        yaxis=dict(ticksuffix="%", rangemode="tozero"),
        height=300,
        hovermode="x unified",
    )

    with st.container(border=True):
        st.markdown(
            '<div style="font-size:0.75rem;font-weight:600;color:var(--text-secondary);'
            'text-transform:uppercase;letter-spacing:0.06em;margin-bottom:12px;">'
            'Tren Proporsi Bot Terdeteksi · 14 Hari</div>',
            unsafe_allow_html=True,
        )
        st.plotly_chart(fig, width="stretch", theme="streamlit")


def _render_tabel_berisiko(sesi_list: list[dict]) -> None:
    """Tabel 'Sesi Berisiko Terbaru' dengan skor_bar dan badge klasifikasi."""
    if not sesi_list:
        st.info("Belum ada data sesi berisiko.")
        return

    baris_html = ""
    for s in sesi_list:
        klas      = s.get("klasifikasi") or "—"
        klas_disp = klas.title() if klas.islower() else klas
        jenis     = _JENIS_BADGE.get(klas, "netral")
        try:
            badge_html = badge(klas_disp, jenis)
        except (ValueError, KeyError):
            badge_html = f'<span style="color:var(--text-secondary)">{klas_disp}</span>'

        skor_val  = s.get("skor")
        skor_html = skor_bar(float(skor_val)) if skor_val is not None else "—"

        latensi   = s.get("latensi_ms")
        lat_str   = f"{latensi:.1f} ms" if latensi is not None else "—"

        waktu     = str(s.get("waktu_mulai") or "—")[:16]  # YYYY-MM-DD HH:MM

        baris_html += (
            "<tr>"
            f'<td style="color:var(--text-primary);padding:10px 12px;border-bottom:1px solid var(--border-surface);font-weight:600;">{s["id_sesi"]}</td>'
            f'<td style="color:var(--text-secondary);padding:10px 12px;border-bottom:1px solid var(--border-surface);">{waktu}</td>'
            f'<td style="color:var(--text-secondary);padding:10px 12px;border-bottom:1px solid var(--border-surface);text-align:center;">{s.get("jumlah_kejadian","—")}</td>'
            f'<td style="padding:10px 12px;border-bottom:1px solid var(--border-surface);min-width:140px;">{skor_html}</td>'
            f'<td style="color:var(--text-secondary);padding:10px 12px;border-bottom:1px solid var(--border-surface);">{lat_str}</td>'
            f'<td style="padding:10px 12px;border-bottom:1px solid var(--border-surface);">{badge_html}</td>'
            "</tr>"
        )

    thead = (
        "<thead><tr>"
        + "".join(
            f'<th style="font-size:0.75rem;font-weight:600;color:var(--text-secondary);'
            f'text-transform:uppercase;letter-spacing:0.06em;padding:12px 16px;'
            f'border-bottom:2px solid var(--border-surface);background:var(--bg-surface-2);text-align:left;">{h}</th>'
            for h in ["ID Sesi", "Waktu", "Kejadian", "Skor", "Latensi", "Klasifikasi"]
        )
        + "</tr></thead>"
    )

    with st.container(border=True):
        st.markdown(
            '<div style="font-size:0.75rem;font-weight:600;color:var(--text-secondary);'
            'text-transform:uppercase;letter-spacing:0.06em;margin-bottom:14px;">'
            'Sesi Berisiko Terbaru</div>'
            f'<table style="width:100%;border-collapse:collapse;font-size:0.85rem;">'
            f'{thead}<tbody>{baris_html}</tbody></table>',
            unsafe_allow_html=True,
        )


# ---------------------------------------------------------------------------
# Entry point utama
# ---------------------------------------------------------------------------

def render() -> None:
    """Render halaman Beranda — dipanggil oleh app.py."""

    st.markdown(
        page_header("Beranda", "Ringkasan pemantauan"),
        unsafe_allow_html=True,
    )

    # --- Ambil semua data sekaligus ---
    total_sesi, total_kejadian = _hitung_total_sesi()
    proporsi      = _proporsi_klasifikasi()
    avg_latensi   = _rerata_latensi()
    tren          = _tren_14_hari()
    sesi_berisiko = _sesi_berisiko(limit=10)

    db_kosong = (total_sesi == 0) and (not proporsi) and (avg_latensi is None)
    if db_kosong:
        st.info(_PESAN_KOSONG)
        return

    # 1. Kartu metrik 4 kolom
    _render_kartu_metrik(total_sesi, total_kejadian, proporsi, avg_latensi)

    st.divider()

    # 2. Donut + Tren — dua kolom
    kol_donut, kol_tren = st.columns([1, 2])
    with kol_donut:
        _render_donut(proporsi)
    with kol_tren:
        _render_tren(tren)

    st.divider()

    # 3. Tabel sesi berisiko
    _render_tabel_berisiko(sesi_berisiko)

