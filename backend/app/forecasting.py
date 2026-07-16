"""Modul forecasting dengan interface tunggal (PLAN BE7/BE8).

Semua forecaster mengembalikan `ForecastResult` yang sama, sehingga swap
baseline naive -> model fine-tuned (BE9) hanya mengganti implementasi via
env `MODEL_BACKEND`, tanpa menyentuh rule engine / endpoint.
"""

import math
from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from . import config


@dataclass
class ForecastResult:
    """Hasil forecast satu SKU pada horizon H hari."""

    daily_mean: float      # estimasi permintaan harian
    total: float           # estimasi total permintaan selama horizon
    sigma_horizon: float   # deviasi standar error forecast pada level horizon
    horizon: int


class Forecaster(Protocol):
    def forecast(self, daily_qty: pd.Series, horizon: int) -> ForecastResult: ...


def to_daily_series(grp: pd.DataFrame) -> pd.Series:
    """Riwayat satu SKU -> deret harian kontinu.

    Tanggal tanpa baris dianggap tidak ada penjualan (0) — asumsi wajar untuk
    catatan kasir toko; didokumentasikan di README.
    """
    s = grp.set_index("tanggal")["qty_terjual"].astype(float)
    idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
    return s.reindex(idx, fill_value=0.0)


class NaiveForecaster:
    """Baseline: moving average `NAIVE_MA_WINDOW_DAYS` hari terakhir.

    sigma_horizon diestimasi dari residual backtest satu-langkah rolling mean
    di riwayat (proxy "deviasi standar error forecast" PRD §10), diskalakan
    sqrt(H) dengan asumsi error harian independen.
    """

    def forecast(self, daily_qty: pd.Series, horizon: int) -> ForecastResult:
        window = min(config.NAIVE_MA_WINDOW_DAYS, len(daily_qty))
        daily_mean = float(daily_qty.tail(window).mean())

        pred = daily_qty.rolling(window, min_periods=1).mean().shift(1)
        resid = (daily_qty - pred).dropna()
        if len(resid) >= 2:
            sigma_daily = float(resid.std(ddof=1))
        else:  # riwayat sangat pendek: pakai variabilitas data mentah
            sigma_daily = float(daily_qty.std(ddof=0))
        sigma_horizon = sigma_daily * math.sqrt(horizon)

        return ForecastResult(
            daily_mean=daily_mean,
            total=daily_mean * horizon,
            sigma_horizon=sigma_horizon,
            horizon=horizon,
        )


def get_forecaster() -> Forecaster:
    """Pilih backend forecaster dari config (env MODEL_BACKEND)."""
    if config.MODEL_BACKEND == "chronos":
        # Import lazy: dependensi torch/chronos hanya dibutuhkan saat dipakai
        from .chronos_forecaster import ChronosForecaster

        return ChronosForecaster(config.CHECKPOINT_DIR)
    return NaiveForecaster()
