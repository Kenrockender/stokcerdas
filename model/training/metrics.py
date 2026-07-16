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
