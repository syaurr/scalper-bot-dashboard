"""
utils/klasifikasi.py — Konstanta ambang batas dan fungsi klasifikasi skor.

Semua modul yang perlu menentukan label Bot / Perlu Tinjau / Manusia
harus mengimpor dari sini agar ambang batas cukup diubah di satu tempat.
"""

# Ambang batas 3 tingkat klasifikasi
AMBANG_BOT:    float = 0.70  # skor >= 0.70 → "Bot"
AMBANG_TINJAU: float = 0.30  # skor <= 0.30 → "Manusia"; antara → "Perlu Tinjau"


def klasifikasi_skor(skor: float) -> str:
    """Kembalikan label 3 tingkat berdasarkan skor inferensi.

    Keluaran yang mungkin (persis seperti yang disimpan ke DB):
      - "Bot"         — skor >= AMBANG_BOT  (0.70)
      - "Manusia"     — skor <= AMBANG_TINJAU (0.30)
      - "Perlu Tinjau" — selain itu
    """
    if skor >= AMBANG_BOT:
        return "Bot"
    if skor <= AMBANG_TINJAU:
        return "Manusia"
    return "Perlu Tinjau"
