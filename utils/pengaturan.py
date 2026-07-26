"""
utils/pengaturan.py — Persistensi pilihan model aktif.

Fungsi publik:
    get_model_aktif() -> str
        Baca data/pengaturan_model.json dan kembalikan nama model aktif.
        Kembalikan "transformer" (default bawaan) jika file belum ada.

    set_model_aktif(nama: str) -> None
        Tulis {"model_aktif": nama} ke data/pengaturan_model.json.
        Direktori data/ dibuat otomatis jika belum ada.
"""

from __future__ import annotations

import json
from pathlib import Path

_FILE_PENGATURAN = Path(__file__).parent.parent / "data" / "pengaturan_model.json"
_DEFAULT_MODEL = "transformer"
_MODEL_VALID = {"transformer", "lstm", "gru", "xgboost"}


def get_model_aktif() -> str:
    """
    Kembalikan nama model aktif yang tersimpan.

    Mengembalikan ``"transformer"`` jika file pengaturan belum ada atau
    nilai yang tersimpan tidak dikenal.
    """
    if not _FILE_PENGATURAN.exists():
        return _DEFAULT_MODEL
    try:
        data = json.loads(_FILE_PENGATURAN.read_text(encoding="utf-8"))
        nama = str(data.get("model_aktif", _DEFAULT_MODEL))
        return nama if nama in _MODEL_VALID else _DEFAULT_MODEL
    except (json.JSONDecodeError, OSError):
        return _DEFAULT_MODEL


def set_model_aktif(nama: str) -> None:
    """
    Simpan nama model aktif ke file pengaturan.

    Parameter
    ---------
    nama : str
        Salah satu dari: "transformer", "lstm", "gru", "xgboost".

    Raises
    ------
    ValueError
        Jika ``nama`` bukan salah satu nama model yang valid.
    """
    if nama not in _MODEL_VALID:
        raise ValueError(
            f"Nama model '{nama}' tidak valid. Pilihan: {sorted(_MODEL_VALID)}"
        )
    _FILE_PENGATURAN.parent.mkdir(parents=True, exist_ok=True)
    _FILE_PENGATURAN.write_text(
        json.dumps({"model_aktif": nama}, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
