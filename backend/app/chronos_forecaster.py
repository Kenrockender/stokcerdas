"""Forecaster berbasis Chronos-T5 fine-tuned (PLAN BE8/BE9).

Dipakai saat env MODEL_BACKEND=chronos. Bobot statis: dimuat sekali saat
startup, tidak pernah retrain saat runtime (batasan MVP "parameter statis
saat demonstrasi").

Sumber bobot dicoba berurutan (lihat config):
  1. CHECKPOINT_DIR lokal — diisi Dockerfile SAAT BUILD, jadi runtime tidak
     butuh internet sama sekali.
  2. CHRONOS_MODEL_ID — repo Model di HuggingFace Hub, diunduh saat startup.
     Ini jalur cadangan untuk dev; TIDAK diandalkan saat penjurian.

Checkpoint (~79 MB) tidak dimasukkan ke git karena terlalu besar; cara
mereproduksinya ada di model/training/README.md.
"""

import math
from pathlib import Path

import pandas as pd

from .forecasting import ForecastResult

# Kuantil yang diminta: q10/q50/q90. q50 (median) dipakai sebagai prediksi
# titik karena median meminimalkan MAE; jarak q90-q10 dipakai menaksir sigma.
QUANTILES = [0.1, 0.5, 0.9]
# q90-q10 mencakup ~80% massa; untuk distribusi normal itu 2.56 sigma.
Z_SPAN_80 = 2.56
# Jumlah jalur yang disampel Chronos per deret. Lebih banyak = kuantil lebih
# stabil tapi lebih lambat; 20 (default Chronos) sudah cukup untuk satu request.
# Evaluasi offline memakai 100 demi menekan derau pengukuran — itu wajar karena
# tidak ada pengguna yang menunggu (lihat model/training/README.md).
NUM_SAMPLES = 20

# SKU diramal per batch, bukan satu-satu. Ini bukan mikro-optimasi: memanggil
# Chronos per SKU membuat 184 SKU butuh 18 detik di CPU, sedangkan batching
# menekannya ke ~9 detik di mesin yang sama. Juri menjalankan produk di CPU
# lewat docker compose, jadi ini menentukan apakah NFR §11 ("hitungan detik")
# terpenuhi. 32 dipilih agar penggunaan memori tetap wajar untuk batas 200 SKU.
BATCH_SIZE = 32


def _punya_checkpoint(d: Path) -> bool:
    return d.is_dir() and (d / "config.json").exists()


def resolve_sumber(checkpoint_dir: Path, model_id: str) -> tuple[str, str]:
    """Tentukan dari mana bobot dimuat. Return (sumber, asal)."""
    if _punya_checkpoint(checkpoint_dir):
        return str(checkpoint_dir), "lokal (tertanam di image)"
    if model_id:
        return model_id, "HuggingFace Hub"
    raise RuntimeError(
        f"MODEL_BACKEND=chronos tapi bobot tidak ditemukan. Sediakan salah satu:\n"
        f"  - checkpoint di {checkpoint_dir} (lihat model/training/README.md), atau\n"
        f"  - env CHRONOS_MODEL_ID berisi repo Model HuggingFace."
    )


class ChronosForecaster:
    def __init__(self, checkpoint_dir: Path, model_id: str = ""):
        try:
            import torch  # noqa: F401
            from chronos import BaseChronosPipeline
        except ImportError as e:
            raise RuntimeError(
                "MODEL_BACKEND=chronos membutuhkan paket 'torch' dan "
                "'chronos-forecasting'. Keduanya dipasang di image backend; "
                "untuk dev lokal jalankan: pip install -r requirements-model.txt"
            ) from e

        sumber, asal = resolve_sumber(checkpoint_dir, model_id)
        print(f"[chronos] memuat bobot dari {asal}: {sumber}")
        self._pipeline = BaseChronosPipeline.from_pretrained(sumber, device_map="cpu")

    def forecast(self, daily_qty: pd.Series, horizon: int) -> ForecastResult:
        return self.forecast_batch([daily_qty], horizon)[0]

    def forecast_batch(
        self, deret: list[pd.Series], horizon: int
    ) -> list[ForecastResult]:
        import torch

        hasil: list[ForecastResult] = []
        for i in range(0, len(deret), BATCH_SIZE):
            potongan = [
                torch.tensor(s.values, dtype=torch.float32)
                for s in deret[i : i + BATCH_SIZE]
            ]
            quantiles, _ = self._pipeline.predict_quantiles(
                inputs=potongan,
                prediction_length=horizon,
                quantile_levels=QUANTILES,
                num_samples=NUM_SAMPLES,
            )
            for q in quantiles:  # (horizon, 3) per SKU
                hasil.append(self._ke_result(q, horizon))
        return hasil

    @staticmethod
    def _ke_result(q, horizon: int) -> ForecastResult:
        median_per_hari = q[:, 1].clamp(min=0)  # unit terjual tidak pernah negatif
        sigma_per_hari = ((q[:, 2] - q[:, 0]) / Z_SPAN_80).clamp(min=0)

        total = float(median_per_hari.sum())
        # error harian diasumsikan independen -> sigma horizon = akar jumlah ragam
        sigma_horizon = math.sqrt(float((sigma_per_hari**2).sum()))

        return ForecastResult(
            daily_mean=total / horizon,
            total=total,
            sigma_horizon=sigma_horizon,
            horizon=horizon,
        )
