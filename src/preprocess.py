import os

import numpy as np
import pandas as pd

BARIS_PER_BERKAS = 1_500_000
AMBANG_RATA_JEDA = 0.5
AMBANG_STD_JEDA = 0.1
AMBANG_VOLUME = 500


def muat_mentah(jalur_oct, jalur_nov, nrows=BARIS_PER_BERKAS):
    df_oct = pd.read_csv(jalur_oct, nrows=nrows, parse_dates=["event_time"])
    df_nov = pd.read_csv(jalur_nov, nrows=nrows, parse_dates=["event_time"])
    df = pd.concat([df_oct, df_nov], ignore_index=True)
    df = df.drop(columns=["category_id"], errors="ignore")
    return df


def sesionisasi(df):
    return df.sort_values(["user_session", "event_time"]).reset_index(drop=True)


def hitung_jeda(df):
    df["jeda_detik"] = df.groupby("user_session")["event_time"].diff().dt.total_seconds()
    df["jeda_norm"] = np.log1p(df["jeda_detik"].fillna(0))
    return df


def saring_heuristik(df):
    sesi_stat = df.groupby("user_session")["jeda_detik"].agg(["mean", "std", "count"])
    sesi_valid = sesi_stat[
        (sesi_stat["mean"] > AMBANG_RATA_JEDA)
        & (sesi_stat["std"] > AMBANG_STD_JEDA)
        & (sesi_stat["count"] < AMBANG_VOLUME)
    ].index
    return df[df["user_session"].isin(sesi_valid)].copy()


def praproses(jalur_oct, jalur_nov, jalur_keluaran="data/processed/human_sessions.parquet"):
    df = muat_mentah(jalur_oct, jalur_nov)
    df = sesionisasi(df)
    df = hitung_jeda(df)
    df_human = saring_heuristik(df)
    os.makedirs(os.path.dirname(jalur_keluaran), exist_ok=True)
    df_human.to_parquet(jalur_keluaran, index=False)
    return df_human