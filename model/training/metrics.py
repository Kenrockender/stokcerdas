"""Metrik evaluasi forecast (PLAN ML3, PRD §12).

Metrik utama: MASE & WAPE (robust untuk demand retail yang intermittent/
banyak nol). MAE & RMSE dilaporkan sebagai pelengkap.

MASE < 1 berarti model lebih baik dari seasonal naive di data training —
kriteria sukses fine-tuning (PRD §9).
"""

import numpy as np


def mae(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.mean(np.abs(y_true - y_pred)))


def rmse(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    return float(np.sqrt(np.mean((y_true - y_pred) ** 2)))


def wape(y_true: np.ndarray, y_pred: np.ndarray) -> float:
    """Weighted Absolute Percentage Error = sum|e| / sum|y|. Skala 0..inf."""
    denom = np.sum(np.abs(y_true))
    if denom == 0:
        return float("nan")
    return float(np.sum(np.abs(y_true - y_pred)) / denom)


def agregat_lintas_sku(
    per_sku: list[dict], y_true_all: np.ndarray, y_pred_all: np.ndarray
) -> dict[str, float]:
    """Gabungkan metrik banyak SKU dengan DUA cara agregasi sekaligus.

    Ini bukan detail kosmetik — perbedaannya sempat menyesatkan kami:

    - **macro** (rata-rata metrik per SKU): tiap SKU berbobot sama, tanpa
      memandang volumenya. Cocok untuk pertanyaan "seberapa baik model untuk
      SKU tipikal?", tapi SKU bervolume sangat kecil punya denominator WAPE
      mungil sehingga nilainya meledak dan mendominasi rata-rata.
    - **micro** (global: sum|e| / sum|y| atas seluruh SKU): ini DEFINISI BAKU
      WAPE, terbobot volume. Menjawab "berapa persen total unit yang salah
      diramal?" — paling dekat dengan dampak rupiah.

    Diukur di data kami: Chronos menang telak di macro-WAPE (0.567 vs 0.632
    milik ma7) TAPI kalah tipis di micro-WAPE (0.520 vs 0.517). Seluruh
    keunggulan macro datang dari 10% SKU terkecil yang cuma menyumbang 2.5%
    volume. Klaim "10% lebih baik" hanya benar di satu cara agregasi, jadi
    KEDUANYA wajib dilaporkan agar kesimpulan tidak menyesatkan.
    """
    hasil = {f"{k}_macro": float(np.nanmean([r[k] for r in per_sku])) for k in per_sku[0]}
    hasil["WAPE_micro"] = wape(y_true_all, y_pred_all)
    hasil["MAE_micro"] = mae(y_true_all, y_pred_all)
    return hasil


def mase(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_train: np.ndarray,
    seasonality: int = 7,
) -> float:
    """Mean Absolute Scaled Error (Hyndman & Koehler, 2006).

    Skala MAE model terhadap MAE seasonal-naive in-sample di data training.
    """
    if len(y_train) <= seasonality:
        return float("nan")
    naive_err = np.mean(np.abs(y_train[seasonality:] - y_train[:-seasonality]))
    if naive_err == 0:
        return float("nan")
    return float(mae(y_true, y_pred) / naive_err)


def semua_metrik(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_train: np.ndarray,
    seasonality: int = 7,
) -> dict[str, float]:
    return {
        "MASE": mase(y_true, y_pred, y_train, seasonality),
        "WAPE": wape(y_true, y_pred),
        "MAE": mae(y_true, y_pred),
        "RMSE": rmse(y_true, y_pred),
    }
