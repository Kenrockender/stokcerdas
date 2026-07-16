"""Forecaster berbasis checkpoint Chronos fine-tuned (PLAN BE8/BE9).

Dipakai saat env MODEL_BACKEND=chronos. Dependensi berat (torch,
chronos-forecasting) sengaja TIDAK ada di requirements.txt scaffold —
tambahkan saat swap model (BE9):

    pip install chronos-forecasting torch

Checkpoint hasil fine-tuning (model/training) diletakkan di
`model/checkpoints/` dan di-mount ke container (docker-compose.yml).
"""

import math
from pathlib import Path

import pandas as pd

from .forecasting import ForecastResult


class ChronosForecaster:
    def __init__(self, checkpoint_dir: Path):
        try:
            import torch  # noqa: F401
            from chronos import BaseChronosPipeline
        except ImportError as e:
            raise RuntimeError(
                "MODEL_BACKEND=chronos membutuhkan paket 'chronos-forecasting' "
                "dan 'torch'. Tambahkan ke backend/requirements.txt lalu rebuild "
                "image (PLAN BE9)."
            ) from e

        if not any(checkpoint_dir.glob("*")):
            raise RuntimeError(
                f"Tidak ada checkpoint di {checkpoint_dir}. Jalankan fine-tuning "
                f"(model/training) lalu simpan checkpoint ke folder tsb."
            )
        # Bobot statis: di-load sekali saat startup, tidak retrain saat runtime
        # (batasan MVP "parameter statis saat demonstrasi").
        self._pipeline = BaseChronosPipeline.from_pretrained(str(checkpoint_dir))

    def forecast(self, daily_qty: pd.Series, horizon: int) -> ForecastResult:
        import torch

        context = torch.tensor(daily_qty.values, dtype=torch.float32)
        # Kuantil per langkah: median sebagai titik, (q90-q10)/2.56 ~ sigma harian
        quantiles, _ = self._pipeline.predict_quantiles(
            context=context.unsqueeze(0),
            prediction_length=horizon,
            quantile_levels=[0.1, 0.5, 0.9],
        )
        q = quantiles[0]  # (horizon, 3)
        median_per_hari = q[:, 1].clamp(min=0)
        sigma_per_hari = ((q[:, 2] - q[:, 0]) / 2.56).clamp(min=0)

        total = float(median_per_hari.sum())
        sigma_horizon = float(math.sqrt(float((sigma_per_hari**2).sum())))

        return ForecastResult(
            daily_mean=total / horizon,
            total=total,
            sigma_horizon=sigma_horizon,
            horizon=horizon,
        )
