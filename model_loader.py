"""
model_loader.py — Loader model checkpoint dan tokenizer dari folder models/.

Mendukung format:
  - PyTorch  : .pt  (Transformer, LSTM, GRU)
  - XGBoost  : .pkl (XGBClassifier via joblib) / .json .ubj .model (Booster, fallback)
  - Tokenizer: .pkl (objek Tokenizer yang sudah fit, disimpan via pickle.dump())

Fungsi utama:
  load_model(nama_model)  -> objek model yang sudah dimuat ke memory.
  load_tokenizer()        -> objek Tokenizer yang sudah fit dari data training.
  Tidak berisi logika inferensi — hanya memuat artefak dari disk.
"""

from pathlib import Path
from typing import Any

# Root folder tempat semua checkpoint disimpan
MODELS_DIR = Path(__file__).parent / "models"

# Pemetaan nama model ke nama file checkpoint
MODEL_FILES: dict[str, str] = {
    "transformer": "transformer_best.pt",
    "lstm":        "lstm_best.pt",
    "gru":         "gru_best.pt",
    "xgboost":     "xgboost_best.pkl",    # XGBClassifier sklearn via joblib.dump()
}


def load_model(nama_model: str) -> Any:
    """
    Memuat checkpoint model dari folder models/ dan mengembalikan objek model.

    Parameter
    ---------
    nama_model : str
        Kunci model yang didukung: 'transformer', 'lstm', 'gru', 'xgboost'.
        Pencocokkan case-insensitive.

    Kembalian
    ---------
    Any
        Objek model yang sudah dimuat (torch.nn.Module atau xgboost.Booster).

    Raises
    ------
    ValueError
        Jika nama_model tidak dikenali.
    FileNotFoundError
        Jika file checkpoint tidak ditemukan di folder models/.
    """
    key = nama_model.strip().lower()

    if key not in MODEL_FILES:
        raise ValueError(
            f"Model '{nama_model}' tidak dikenal. "
            f"Pilihan yang tersedia: {list(MODEL_FILES.keys())}"
        )

    checkpoint_path = MODELS_DIR / MODEL_FILES[key]

    if not checkpoint_path.exists():
        raise FileNotFoundError(
            f"Checkpoint tidak ditemukan: {checkpoint_path.resolve()}\n"
            "Pastikan file ada di folder models/ sebelum menjalankan inferensi."
        )

    # --- PyTorch models (.pt) — isi file adalah state_dict, bukan objek utuh ---
    if checkpoint_path.suffix == ".pt":
        try:
            import torch  # noqa: PLC0415
        except ImportError as exc:
            raise ImportError(
                "PyTorch belum terinstal. Jalankan: pip install torch"
            ) from exc

        # Hyperparameter yang sama dipakai saat training
        _HP_SHARED = dict(
            n_aksi=10, n_jeda=22, n_kategori=52, n_harga=12,
            dim=128, dropout=0.1, maxlen=128,
        )

        if key == "transformer":
            from src.model import DetectorModel  # noqa: PLC0415
            model = DetectorModel(
                **_HP_SHARED,
                n_head=4, n_layers=2, ff=256,
            )
        elif key == "lstm":
            from src.baselines import LSTMDetector  # noqa: PLC0415
            model = LSTMDetector(**_HP_SHARED, n_layers=1)
        else:  # key == "gru"
            from src.baselines import GRUDetector  # noqa: PLC0415
            model = GRUDetector(**_HP_SHARED, n_layers=1)

        state_dict = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
        model.load_state_dict(state_dict)
        model.eval()
        return model


    # --- XGBoost sklearn (.pkl) — XGBClassifier disimpan via joblib.dump() ---
    if checkpoint_path.suffix == ".pkl" and key == "xgboost":
        try:
            import xgboost as xgb  # noqa: PLC0415
            model = xgb.XGBClassifier()
            model.load_model(str(checkpoint_path))
            return model
        except Exception:
            # Fallback jika ternyata itu pickle lama dari joblib
            try:
                import joblib  # noqa: PLC0415
            except ImportError as exc:
                raise ImportError(
                    "joblib belum terinstal. Jalankan: pip install joblib"
                ) from exc
            return joblib.load(checkpoint_path)

    if checkpoint_path.suffix == ".pkl":
        try:
            import joblib  # noqa: PLC0415
        except ImportError as exc:
            raise ImportError(
                "joblib belum terinstal. Jalankan: pip install joblib"
            ) from exc

        return joblib.load(checkpoint_path)

    # --- XGBoost Booster mentah (.json / .ubj / .model) — fallback ---
    if checkpoint_path.suffix in {".json", ".ubj", ".model"}:
        try:
            import xgboost as xgb  # noqa: PLC0415
        except ImportError as exc:
            raise ImportError(
                "XGBoost belum terinstal. Jalankan: pip install xgboost"
            ) from exc

        booster = xgb.Booster()
        booster.load_model(str(checkpoint_path))
        return booster

    raise ValueError(
        f"Format file '{checkpoint_path.suffix}' belum didukung oleh load_model()."
    )


# ---------------------------------------------------------------------------
# Tokenizer loader
# ---------------------------------------------------------------------------

TOKENIZER_PATH = MODELS_DIR / "tokenizer.pkl"


def load_tokenizer():
    """
    Memuat objek Tokenizer yang sudah di-fit dari file models/tokenizer.pkl.

    File dihasilkan saat training dengan:
        import pickle
        with open("models/tokenizer.pkl", "wb") as f:
            pickle.dump(tokenizer, f)

    Kembalian
    ---------
    src.tokenizer.Tokenizer
        Objek tokenizer siap pakai — encode_session() dapat langsung dipanggil
        tanpa fit() ulang.

    Raises
    ------
    FileNotFoundError
        Jika models/tokenizer.pkl belum ada.
    """
    if not TOKENIZER_PATH.exists():
        raise FileNotFoundError(
            f"Tokenizer tidak ditemukan: {TOKENIZER_PATH.resolve()}\n"
            "Pastikan file models/tokenizer.pkl sudah di-generate saat training."
        )

    import pickle  # noqa: PLC0415

    with open(TOKENIZER_PATH, "rb") as f:
        return pickle.load(f)


# ---------------------------------------------------------------------------
# Inferensi transformer dengan attention weights
# ---------------------------------------------------------------------------

def infer_transformer_dengan_attention(
    model,
    tokens_terenkode: dict,
) -> tuple[float, list[float]]:
    """
    Menjalankan forward pass DetectorModel dengan return_attention=True.

    Parameter
    ---------
    model : DetectorModel
        Model yang sudah dimuat via load_model("transformer") dan dalam mode eval().
    tokens_terenkode : dict
        Output encode_session() dari Tokenizer, berisi kunci:
        "jenis_aksi", "jeda_waktu", "kategori_produk", "tingkat_harga".

    Kembalian
    ---------
    tuple[float, list[float]]
        (skor_sigmoid, list_bobot_attention_per_kejadian)
        skor_sigmoid : float antara 0-1 (probabilitas bot)
        list_bobot   : list float sepanjang jumlah kejadian asli (tanpa padding),
                       masing-masing adalah bobot attention rata-rata antar head
                       dari self-attention layer terakhir.

    Raises
    ------
    TypeError
        Jika model bukan DetectorModel (tidak punya forward(return_attention=...)).
    """
    try:
        import torch  # noqa: PLC0415
    except ImportError as exc:
        raise ImportError("PyTorch belum terinstal.") from exc

    aksi      = torch.tensor(tokens_terenkode["jenis_aksi"],      dtype=torch.long).unsqueeze(0)
    jeda      = torch.tensor(tokens_terenkode["jeda_waktu"],      dtype=torch.long).unsqueeze(0)
    kategori  = torch.tensor(tokens_terenkode["kategori_produk"], dtype=torch.long).unsqueeze(0)
    harga     = torch.tensor(tokens_terenkode["tingkat_harga"],   dtype=torch.long).unsqueeze(0)

    with torch.no_grad():
        logit, bobot = model(aksi, jeda, kategori, harga, return_attention=True)

    skor = float(torch.sigmoid(logit).item())
    return skor, bobot
