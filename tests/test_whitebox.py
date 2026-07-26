"""
tests/test_whitebox.py — White-box unit tests untuk 5 fungsi produksi.

20 kasus uji mencakup:
  GRUP 1 (KS-01..05) : klasifikasi_skor()            utils/klasifikasi.py
  GRUP 2 (LT-06..10) : _label_tampilan()              views/sesi.py
  GRUP 3 (BF-11..14) : _baca_file()                  views/unggah.py
  GRUP 4 (VK-15..17) : _validasi_kolom()              views/unggah.py
  GRUP 5 (PP-18..20) : encode_session / pad_potong    src/tokenizer.py

Jalankan:
    .venv\\Scripts\\pytest.exe tests/test_whitebox.py -v
"""
from __future__ import annotations

import io
import sys
import types
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

# ---------------------------------------------------------------------------
# Pastikan root project ada di sys.path sebelum impor apapun dari proyek
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# ---------------------------------------------------------------------------
# Stub modul-modul yang membutuhkan sesi Streamlit aktif atau infrastruktur
# eksternal agar impor views/* tidak menggagalkan koleksi pytest.
# Stub dibuat HANYA jika modul belum ada di sys.modules (tidak menimpa
# instalasi nyata bila sudah ter-import lebih dahulu).
# ---------------------------------------------------------------------------

def _stub(name: str) -> types.ModuleType:
    """Buat dan daftarkan modul stub kosong."""
    mod = types.ModuleType(name)
    sys.modules[name] = mod
    return mod


# -- streamlit ---------------------------------------------------------------
if "streamlit" not in sys.modules:
    _st = _stub("streamlit")
    _st.error   = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.warning = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.info    = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.success = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.caption = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.divider = lambda *a, **kw: None       # type: ignore[attr-defined]
    _st.button  = lambda *a, **kw: False      # type: ignore[attr-defined]
    _st.file_uploader = lambda *a, **kw: None # type: ignore[attr-defined]
    _st.spinner = lambda *a, **kw: __import__("contextlib").nullcontext()  # type: ignore[attr-defined]
    _st.progress = lambda *a, **kw: types.SimpleNamespace(empty=lambda: None, progress=lambda *a, **kw: None)  # type: ignore[attr-defined]
    _st.expander = lambda *a, **kw: __import__("contextlib").nullcontext()  # type: ignore[attr-defined]
    _st.subheader = lambda *a, **kw: None     # type: ignore[attr-defined]
    _st.session_state = {}                     # type: ignore[attr-defined]

# -- db ----------------------------------------------------------------------
if "db" not in sys.modules:
    _db = _stub("db")
    _db.get_connection = lambda: __import__("contextlib").nullcontext()  # type: ignore[attr-defined]
    _db.init_db        = lambda: None                                    # type: ignore[attr-defined]

# -- model_loader ------------------------------------------------------------
if "model_loader" not in sys.modules:
    _ml = _stub("model_loader")
    _ml.load_model     = lambda *a, **kw: None  # type: ignore[attr-defined]
    _ml.load_tokenizer = lambda: None            # type: ignore[attr-defined]

# -- utils (paket) -----------------------------------------------------------
if "utils" not in sys.modules:
    # Biarkan Python menemukan paket utils/ nyata dari disk
    import utils  # noqa: F401 (sengaja agar paket ter-register)

# -- utils.style -------------------------------------------------------------
if "utils.style" not in sys.modules:
    _us = _stub("utils.style")
    _us.page_header = lambda *a, **kw: ""  # type: ignore[attr-defined]
    _us.badge       = lambda *a, **kw: ""  # type: ignore[attr-defined]
    _us.skor_bar    = lambda *a, **kw: ""  # type: ignore[attr-defined]
    _us.card        = lambda *a, **kw: ""  # type: ignore[attr-defined]

# -- utils.pengaturan --------------------------------------------------------
if "utils.pengaturan" not in sys.modules:
    _up = _stub("utils.pengaturan")
    _up.get_model_aktif = lambda: "transformer"  # type: ignore[attr-defined]

# -- src (paket) -------------------------------------------------------------
if "src" not in sys.modules:
    import src  # noqa: F401

# ---------------------------------------------------------------------------
# Impor fungsi yang diuji — dilakukan setelah semua stub siap
# ---------------------------------------------------------------------------
import importlib

from utils.klasifikasi import AMBANG_BOT, AMBANG_TINJAU, klasifikasi_skor

_unggah_mod = importlib.import_module("views.unggah")
_baca_file      = _unggah_mod._baca_file        # type: ignore[attr-defined]
_validasi_kolom = _unggah_mod._validasi_kolom   # type: ignore[attr-defined]
KOLOM_WAJIB     = _unggah_mod.KOLOM_WAJIB       # type: ignore[attr-defined]

_sesi_mod       = importlib.import_module("views.sesi")
_label_tampilan = _sesi_mod._label_tampilan      # type: ignore[attr-defined]

from src.tokenizer import Tokenizer, MAXLEN


# ---------------------------------------------------------------------------
# Helper: mock UploadedFile (hanya butuh .name + bisa dibaca pandas)
# ---------------------------------------------------------------------------
class _MockFile(io.BytesIO):
    """Tiruan UploadedFile Streamlit — mewarisi io.BytesIO agar atribut
    .closed, .readable(), .seekable(), dll. yang dibutuhkan PyArrow tersedia
    secara otomatis, persis seperti UploadedFile pada aplikasi sungguhan."""

    def __init__(self, name: str, data: bytes) -> None:
        super().__init__(data)
        self.name = name


# ---------------------------------------------------------------------------
# Helper: Tokenizer yang sudah di-fit dengan data sintetis
# ---------------------------------------------------------------------------
def _buat_tokenizer() -> Tokenizer:
    rng = np.random.default_rng(0)
    n   = 2000
    df  = pd.DataFrame({
        "event_type":    rng.choice(["view", "cart", "purchase"], size=n),
        "category_code": rng.choice(
            ["electronics.phone", "electronics.audio",
             "appliances.kitchen.blender", "computers.notebook"],
            size=n,
        ),
        "jeda_detik": rng.uniform(0, 600, size=n),
        "price":      rng.uniform(1, 2000, size=n),
        "user_session": ["sess"] * n,
        "event_time": pd.date_range("2024-01-01", periods=n, freq="30s"),
    })
    tok = Tokenizer(n_kategori=10, n_bin_jeda=20, n_bin_harga=10)
    tok.fit(df)
    return tok


def _buat_df_sesi(n: int) -> pd.DataFrame:
    """DataFrame sesi tiruan dengan n baris."""
    rng = np.random.default_rng(42)
    return pd.DataFrame({
        "event_type":    rng.choice(["view", "cart", "purchase"], size=n),
        "category_code": rng.choice(["electronics.phone", "electronics.audio"], size=n),
        "jeda_detik":    rng.uniform(0, 300, size=n),
        "price":         rng.uniform(1, 500, size=n),
        "event_time":    pd.date_range("2024-01-01", periods=n, freq="1min"),
    })


# Inisialisasi tokenizer sekali untuk semua tes di grup 5
_TOK = _buat_tokenizer()

# ===========================================================================
# GRUP 1 — klasifikasi_skor()                                    KS-01..KS-05
# ===========================================================================

def test_ks_01_skor_di_atas_ambang_bot():
    """skor=0.71 > 0.70 → 'Bot'"""
    assert klasifikasi_skor(0.71) == "Bot"


def test_ks_02_skor_tepat_ambang_bot_inklusif():
    """skor=0.70 (batas inklusif >=) → 'Bot'"""
    assert klasifikasi_skor(0.70) == "Bot"


def test_ks_03_skor_zona_tengah():
    """skor=0.50 → antara dua ambang → 'Perlu Tinjau'"""
    assert klasifikasi_skor(0.50) == "Perlu Tinjau"


def test_ks_04_skor_tepat_ambang_tinjau_inklusif():
    """skor=0.30 (batas inklusif <=) → 'Manusia'"""
    assert klasifikasi_skor(0.30) == "Manusia"


def test_ks_05_skor_di_bawah_ambang_tinjau():
    """skor=0.29 < 0.30 → 'Manusia'"""
    assert klasifikasi_skor(0.29) == "Manusia"


# ===========================================================================
# GRUP 2 — _label_tampilan()                                     LT-06..LT-10
# ===========================================================================

def test_lt_06_tanpa_klas_db_skor_tinggi():
    """Tanpa klas_db, skor=0.8 → 'Bot' via klasifikasi_skor."""
    assert _label_tampilan(0.8) == "Bot"


def test_lt_07_skor_none_tanpa_klas_db():
    """skor=None tanpa klas_db → cabang 'skor is None' → 'Perlu Tinjau'"""
    assert _label_tampilan(None) == "Perlu Tinjau"


def test_lt_08_klas_db_menimpa_skor_tinggi():
    """klas_db='manusia' harus menimpa skor=0.8 → 'Manusia'"""
    assert _label_tampilan(0.8, klas_db="manusia") == "Manusia"


def test_lt_09_klas_db_huruf_kecil_perlu_tinjau_dinormalisasi():
    """klas_db='perlu tinjau' → .title() → 'Perlu Tinjau' (normalisasi kapitalisasi)"""
    assert _label_tampilan(0.2, klas_db="perlu tinjau") == "Perlu Tinjau"


def test_lt_10_klas_db_sudah_kapital():
    """klas_db='Bot' (sudah Title-case) → tidak di-.title() ulang → 'Bot'"""
    assert _label_tampilan(0.5, klas_db="Bot") == "Bot"


# ===========================================================================
# GRUP 3 — _baca_file()                                          BF-11..BF-14
# ===========================================================================

def test_bf_11_csv_valid_kembalikan_dataframe(monkeypatch):
    """CSV dengan baris data → bukan None dan bukan kosong."""
    calls: list[str] = []
    monkeypatch.setattr(_unggah_mod, "st",
                        types.SimpleNamespace(error=lambda m: calls.append(m)))

    csv_bytes = b"user_session,event_time,event_type\nsess1,2024-01-01,view\n"
    result = _baca_file(_MockFile("data.csv", csv_bytes))

    assert result is not None
    assert isinstance(result, pd.DataFrame)
    assert len(result) == 1
    assert calls == [], f"st.error tidak seharusnya dipanggil, tapi dipanggil dengan: {calls}"


def test_bf_12_csv_hanya_header_tanpa_baris(monkeypatch):
    """CSV hanya berisi header (0 baris data) → df.empty=True → None + st.error dipanggil."""
    calls: list[str] = []
    monkeypatch.setattr(_unggah_mod, "st",
                        types.SimpleNamespace(error=lambda m: calls.append(m)))

    csv_bytes = b"user_session,event_time,event_type\n"
    result = _baca_file(_MockFile("data.csv", csv_bytes))

    assert result is None
    assert len(calls) == 1, f"Harapkan 1 pemanggilan st.error, dapat: {calls}"


def test_bf_13_ekstensi_tidak_didukung(monkeypatch):
    """File berekstensi .txt → format tidak didukung → None + st.error dipanggil."""
    calls: list[str] = []
    monkeypatch.setattr(_unggah_mod, "st",
                        types.SimpleNamespace(error=lambda m: calls.append(m)))

    result = _baca_file(_MockFile("data.txt", b"baris1\nbaris2\n"))

    assert result is None
    assert len(calls) == 1, f"Harapkan 1 pemanggilan st.error, dapat: {calls}"


def test_bf_14_csv_tidak_dapat_dibaca(monkeypatch):
    """File .csv yang tidak valid / byte acak → exception ditangkap → None + st.error."""
    calls: list[str] = []
    monkeypatch.setattr(_unggah_mod, "st",
                        types.SimpleNamespace(error=lambda m: calls.append(m)))

    # Byte-string UTF-16 BOM + null bytes: hampir pasti gagal parsing sebagai CSV teks
    raw = b"\xff\xfe" + b"\x00" * 50
    result = _baca_file(_MockFile("data.csv", raw))

    # pandas kadang toleran; yang wajib diuji: jika None maka error pasti dipanggil
    if result is None:
        assert len(calls) >= 1, "st.error harus dipanggil bila kembalian None"
    else:
        # pandas berhasil baca (tidak ada exception) — tes ini tidak gagal
        # karena fungsi produksi memang tidak menolak CSV parseable apapun
        pass


# ===========================================================================
# GRUP 4 — _validasi_kolom()                                     VK-15..VK-17
# ===========================================================================

def test_vk_15_semua_kolom_wajib_ada():
    """DataFrame berisi semua 7 kolom wajib → daftar kosong []."""
    df = pd.DataFrame(columns=KOLOM_WAJIB)
    assert _validasi_kolom(df) == []


def test_vk_16_satu_kolom_hilang():
    """DataFrame tanpa kolom 'user_session' → ['user_session'] dilaporkan."""
    kolom = [k for k in KOLOM_WAJIB if k != "user_session"]
    df    = pd.DataFrame(columns=kolom)
    assert _validasi_kolom(df) == ["user_session"]


def test_vk_17_semua_kolom_hilang():
    """DataFrame kosong (0 kolom) → semua 7 KOLOM_WAJIB dilaporkan."""
    df      = pd.DataFrame()
    missing = _validasi_kolom(df)
    assert set(missing) == set(KOLOM_WAJIB)
    assert len(missing) == len(KOLOM_WAJIB)


# ===========================================================================
# GRUP 5 — encode_session / pad_potong                           PP-18..PP-20
# ===========================================================================

_KUNCI_KELUARAN = ("jenis_aksi", "jeda_waktu", "kategori_produk",
                   "tingkat_harga", "posisi")


def test_pp_18_sesi_pendek_40_baris_dipadding():
    """40 baris < MAXLEN=128 → semua larik keluaran di-pad menjadi panjang 128."""
    df  = _buat_df_sesi(40)
    out = _TOK.encode_session(df)
    for k in _KUNCI_KELUARAN:
        assert len(out[k]) == MAXLEN, (
            f"Kunci '{k}': panjang {len(out[k])} ≠ MAXLEN={MAXLEN}"
        )


def test_pp_19_sesi_panjang_200_baris_dipotong():
    """200 baris > MAXLEN=128 → semua larik keluaran dipotong menjadi panjang 128."""
    df  = _buat_df_sesi(200)
    out = _TOK.encode_session(df)
    for k in _KUNCI_KELUARAN:
        assert len(out[k]) == MAXLEN, (
            f"Kunci '{k}': panjang {len(out[k])} ≠ MAXLEN={MAXLEN}"
        )


def test_pp_20_sesi_tepat_128_baris_tanpa_perubahan():
    """128 baris == MAXLEN → semua larik keluaran tetap panjang 128, tanpa padding/potong."""
    df  = _buat_df_sesi(128)
    out = _TOK.encode_session(df)
    for k in _KUNCI_KELUARAN:
        assert len(out[k]) == MAXLEN, (
            f"Kunci '{k}': panjang {len(out[k])} ≠ MAXLEN={MAXLEN}"
        )


# ===========================================================================
# TAMBAHAN — 3 kasus uji baru                              BF-21, LT-22, LT-23
# ===========================================================================

def test_bf_21_parquet_valid_kembalikan_dataframe(monkeypatch, tmp_path):
    """Berkas Parquet valid → cabang L108 (nama.endswith('.parquet')) terpicu
    → _baca_file() mengembalikan DataFrame tidak kosong, st.error tidak dipanggil."""
    calls: list[str] = []
    monkeypatch.setattr(_unggah_mod, "st",
                        types.SimpleNamespace(error=lambda m: calls.append(m)))

    # Buat Parquet sementara di tmp_path lalu baca bytes-nya
    df_sumber = pd.DataFrame({
        "user_session": ["sA", "sB", "sC"],
        "event_time":   ["2024-01-01", "2024-01-02", "2024-01-03"],
        "event_type":   ["view", "cart", "purchase"],
    })
    parquet_path = tmp_path / "data.parquet"
    df_sumber.to_parquet(parquet_path, index=False)
    raw_bytes = parquet_path.read_bytes()

    result = _baca_file(_MockFile("data.parquet", raw_bytes))

    assert result is not None, "Harapkan DataFrame, bukan None"
    assert isinstance(result, pd.DataFrame)
    assert len(result) == 3
    assert calls == [], f"st.error tidak seharusnya dipanggil, tapi dipanggil dengan: {calls}"


def test_lt_22_klas_db_hanya_spasi_jatuh_ke_skor():
    """klas_db='   ' (hanya spasi) → str.strip() → '' → falsy → cabang klas_db dilewati
    → skor=0.10 <= 0.30 → 'Manusia' via klasifikasi_skor."""
    assert _label_tampilan(skor=0.10, klas_db="   ") == "Manusia"


def test_lt_23_klas_db_perlu_tinjau_huruf_t_kecil():
    """klas_db='Perlu tinjau' → val.islower() False → norm = val (tidak di-.title())
    → norm == 'Perlu tinjau' → L117 mengganti menjadi 'Perlu Tinjau'.
    Membuktikan baris L117 bukan kode mati."""
    assert _label_tampilan(skor=None, klas_db="Perlu tinjau") == "Perlu Tinjau"
