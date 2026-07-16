"""Evaluasi baseline naive dengan time-based split (PLAN ML3).

Pakai:
    python baseline_eval.py <file.csv> [--horizon 7]

CSV mengikuti kontrak PRD §7.4 (sku_id, tanggal, qty_terjual, ...).
Split: `horizon` hari terakhir per SKU = test, sisanya = train (time-based,
bukan random — PRD §8.3). Angka yang dihasilkan baseline ini adalah
pembanding wajib untuk model fine-tuned (kriteria sukses PRD §9).

Baseline yang dievaluasi:
  - ma7      : moving average 7 hari terakhir data train
  - snaive7  : same-day-last-week (musiman mingguan)
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).parent))
from metrics import semua_metrik  # noqa: E402


def deret_harian(grp: pd.DataFrame) -> pd.Series:
    s = grp.set_index("tanggal")["qty_terjual"].astype(float)
    idx = pd.date_range(s.index.min(), s.index.max(), freq="D")
    return s.reindex(idx, fill_value=0.0)


def forecast_ma(train: np.ndarray, horizon: int, window: int = 7) -> np.ndarray:
    return np.full(horizon, train[-window:].mean())


def forecast_snaive(train: np.ndarray, horizon: int, season: int = 7) -> np.ndarray:
    musim_terakhir = train[-season:]
    ulang = np.tile(musim_terakhir, horizon // season + 1)
    return ulang[:horizon]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--horizon", type=int, default=7)
    args = ap.parse_args()

    df = pd.read_csv(args.csv, parse_dates=["tanggal"])
    hasil: dict[str, list[dict]] = {"ma7": [], "snaive7": []}
    n_skip = 0

    for sku_id, grp in df.groupby("sku_id"):
        s = deret_harian(grp.sort_values("tanggal"))
        # butuh train >= 2 musim + test horizon supaya MASE terdefinisi
        if len(s) < args.horizon + 14:
            n_skip += 1
            continue
        train = s.values[: -args.horizon]
        test = s.values[-args.horizon :]
        hasil["ma7"].append(semua_metrik(test, forecast_ma(train, args.horizon), train))
        hasil["snaive7"].append(
            semua_metrik(test, forecast_snaive(train, args.horizon), train)
        )

    if not hasil["ma7"]:
        print("Tidak ada SKU dengan riwayat cukup untuk evaluasi.")
        return

    print(f"File      : {args.csv}")
    print(f"Horizon   : {args.horizon} hari (time-based split, test = ujung deret)")
    print(f"SKU dinilai: {len(hasil['ma7'])} (di-skip karena riwayat pendek: {n_skip})")
    print()
    print(f"{'baseline':<10} {'MASE':>8} {'WAPE':>8} {'MAE':>8} {'RMSE':>8}   (rata-rata antar SKU)")
    for nama, rows in hasil.items():
        agg = {k: np.nanmean([r[k] for r in rows]) for k in rows[0]}
        print(
            f"{nama:<10} {agg['MASE']:>8.3f} {agg['WAPE']:>8.3f} "
            f"{agg['MAE']:>8.3f} {agg['RMSE']:>8.3f}"
        )
    print()
    print("Target model fine-tuned (PRD §9): MASE < 1 dan WAPE >= 10% lebih baik")
    print("dari baseline terbaik di atas, pada data validasi yang sama.")


if __name__ == "__main__":
    main()
