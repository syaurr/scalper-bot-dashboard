"""
views/tentang.py — Halaman Tentang (statis).

Menampilkan ringkasan sistem ScalperGuard: tujuan PoC, aktor sistem,
dan disclaimer read-only demonstrasi.
"""

from __future__ import annotations

import streamlit as st

# pyrefly: ignore [missing-import]
from utils.style import page_header


def render() -> None:
    """Render halaman Tentang — dipanggil oleh app.py."""

    st.markdown(
        page_header("Tentang", "Ringkasan sistem ScalperGuard"),
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="bento" style="padding: 24px 28px; margin-bottom: 16px;">
            <div style="font-size:1.15rem; font-weight:700; color:var(--text-primary); font-family:var(--font-heading); margin-bottom:10px;">
                Tujuan Proof-of-Concept
            </div>
            <p style="font-size:0.92rem; color:var(--text-secondary); line-height:1.7; margin:0;">
                ScalperGuard adalah sistem <em>proof-of-concept</em> untuk mendeteksi bot scalper
                pada sesi transaksi tiket secara otomatis. Bot scalper adalah program otomatis yang
                memborong tiket dalam jumlah besar sebelum pembeli biasa sempat mendapatkannya,
                lalu menjualnya kembali di atas harga normal. Dashboard ini memperlihatkan cara
                empat arsitektur model pembelajaran mesin — Transformer, LSTM, GRU, dan XGBoost —
                dapat dievaluasi dan dibandingkan kinerjanya untuk tugas deteksi tersebut.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="bento" style="padding: 24px 28px; margin-bottom: 16px;">
            <div style="font-size:1.15rem; font-weight:700; color:var(--text-primary); font-family:var(--font-heading); margin-bottom:16px;">
                Aktor Sistem
            </div>
            <div style="display:flex; gap:24px; flex-wrap:wrap;">
                <div style="flex:1; min-width:200px;">
                    <div style="font-size:0.95rem; font-weight:600; color:var(--accent-blue); margin-bottom:8px;">
                        Pembeli Tiket / Pengguna Web
                    </div>
                    <p style="font-size:0.88rem; color:var(--text-secondary); line-height:1.6; margin:0;">
                        Pengguna akhir yang melakukan sesi kunjungan dan transaksi di platform
                        penjualan tiket. Data sesi mereka menjadi masukan bagi sistem deteksi.
                    </p>
                </div>
                <div style="flex:1; min-width:200px;">
                    <div style="font-size:0.95rem; font-weight:600; color:var(--accent-green); margin-bottom:8px;">
                        Tim IT Penyedia Tiket
                    </div>
                    <p style="font-size:0.88rem; color:var(--text-secondary); line-height:1.6; margin:0;">
                        Pengelola dashboard ini. Mengunggah data sesi, memantau hasil deteksi,
                        memilih model aktif, dan menindaklanjuti sesi yang terdeteksi sebagai bot.
                    </p>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        """
        <div class="bento" style="
            border-color: var(--border-disc, #FDE293);
            background: var(--bg-disc, #FEF7E0);
            padding: 22px 28px;
        ">
            <div style="font-size:0.9rem; font-weight:700; color:var(--accent-yellow); margin-bottom:8px; text-transform:uppercase; letter-spacing:0.05em;">
                Disclaimer
            </div>
            <p style="font-size:0.88rem; color:var(--text-secondary); line-height:1.6; margin:0;">
                Dashboard ini bersifat <strong style="color:var(--text-primary);">read-only demonstrasi</strong>,
                bukan sistem produksi. Tidak ada mekanisme pemblokiran otomatis yang terhubung ke
                platform tiket nyata. Seluruh data yang digunakan adalah data uji yang dihasilkan
                untuk keperluan penelitian. Hasil deteksi tidak boleh digunakan sebagai dasar
                tindakan nyata terhadap pengguna tanpa validasi lebih lanjut dari tim yang
                berwenang.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div style="height:24px;"></div>',
        unsafe_allow_html=True,
    )

    st.markdown(
        '<div style="font-size:0.78rem; color:var(--text-muted); text-align:center;">'
        "ScalperGuard · Proof-of-Concept · Dashboard Deteksi Bot Scalper"
        "</div>",
        unsafe_allow_html=True,
    )

