"""Evaluasi Chronos (zero-shot / fine-tuned) vs baseline (PLAN ML7/ML9).

Memakai SPLIT YANG PERSIS SAMA dengan baseline_eval.py — train = s[:-horizon],
test = s[-horizon:] — supaya angka model dan baseline apple-to-apple. Metrik
juga dari modul yang sama (metrics.py: MASE/WAPE/MAE/RMSE).

Sekaligus mengukur LATENSI INFERENCE di device yang dipilih. Ini bukan
formalitas: juri menjalankan produk lewat `docker compose` di CPU, sedangkan
Chronos-T5 bersifat autoregresif (sampling banyak jalur per deret), sehingga
kelayakan NFR §11 ("hitungan detik") harus dibuktikan di CPU, bukan diasumsikan
dari kecepatan GPU.

Pakai:
    # zero-shot pretrained (pembanding "sebelum fine-tune")
    python eval_chronos.py ../../data/preprocessed_real.csv --model amazon/chronos-t5-mini

    # hasil fine-tuning
    python eval_chronos.py ../../data/preprocessed_real.csv --checkpoint ../checkpoints/chronos-finetuned
"""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import torch

sys.path.insert(0, str(Path(__file__).parent))
from baseline_eval import deret_harian, forecast_ma, forecast_snaive  # noqa: E402
from metrics import agregat_lintas_sku, semua_metrik  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path, help="CSV hasil preprocessing.py")
    ap.add_argument("--model", default="amazon/chronos-t5-mini")
    ap.add_argument("--checkpoint", type=Path, default=None, help="checkpoint fine-tuned")
    ap.add_argument("--horizon", type=int, default=7)
    ap.add_argument("--device", default=None, help="cuda | cpu (default: auto)")
    ap.add_argument("--num-samples", type=int, default=20)
    ap.add_argument("--batch-size", type=int, default=32)
    ap.add_argument("--seed", type=int, default=42)
    args = ap.parse_args()

    from chronos import BaseChronosPipeline

    # Chronos-T5 meramal dengan MENYAMPEL banyak jalur lalu mengambil kuantil,
    # jadi hasilnya stokastik: checkpoint yang sama bisa berbeda ~2% WAPE
    # antar-run. Tanpa seed tetap, selisih antar-eksperimen sebesar itu tidak
    # bisa dibedakan dari derau -- kami sempat tertipu oleh ini.
    torch.manual_seed(args.seed)

    device = args.device or ("cuda" if torch.cuda.is_available() else "cpu")
    sumber = str(args.checkpoint) if args.checkpoint else args.model
    label = "fine-tuned" if args.checkpoint else "zero-shot"

    print(f"Model     : {sumber} ({label})")
    print(f"Device    : {device} | num_samples={args.num_samples}")

    df = pd.read_csv(args.csv, parse_dates=["tanggal"])

    # split identik baseline_eval.py
    konteks, aktual, latih = [], [], []
    for _, grp in df.groupby("sku_id"):
        s = deret_harian(grp.sort_values("tanggal"))
        if len(s) < args.horizon + 14:
            continue
        konteks.append(s.values[: -args.horizon])
        aktual.append(s.values[-args.horizon :])
        latih.append(s.values[: -args.horizon])
    print(f"SKU       : {len(konteks)} (horizon {args.horizon} hari, split = ujung deret)\n")

    pipeline = BaseChronosPipeline.from_pretrained(sumber, device_map=device)

    mulai = time.time()
    prediksi = []
    for i in range(0, len(konteks), args.batch_size):
        batch = [torch.tensor(c, dtype=torch.float32) for c in konteks[i : i + args.batch_size]]
        q, _ = pipeline.predict_quantiles(
            inputs=batch,
            prediction_length=args.horizon,
            quantile_levels=[0.1, 0.5, 0.9],
            num_samples=args.num_samples,
        )
        # median (q50) sebagai prediksi titik, dijaga non-negatif (unit terjual)
        prediksi.extend(q[:, :, 1].clamp(min=0).cpu().numpy())
    durasi = time.time() - mulai

    hasil = {"chronos": [], "ma7": [], "snaive7": []}
    for pred, akt, tr in zip(prediksi, aktual, latih):
        hasil["chronos"].append(semua_metrik(akt, pred, tr))
        hasil["ma7"].append(semua_metrik(akt, forecast_ma(tr, args.horizon), tr))
        hasil["snaive7"].append(semua_metrik(akt, forecast_snaive(tr, args.horizon), tr))

    # Dua agregasi dilaporkan berdampingan -- macro saja pernah menyesatkan
    # kami (lihat metrics.agregat_lintas_sku).
    A_all = np.array(aktual)
    agg = {}
    for nama, rows in hasil.items():
        pred_all = {
            "chronos": np.array(prediksi),
            "ma7": np.array([forecast_ma(t, args.horizon) for t in latih]),
            "snaive7": np.array([forecast_snaive(t, args.horizon) for t in latih]),
        }[nama]
        agg[nama] = agregat_lintas_sku(rows, A_all, pred_all)

    print(f"{'model':<12} {'MASE':>7} {'WAPEmac':>8} | {'WAPEmic':>8} {'MAEmic':>8}   "
          f"(macro = rata2 per SKU | micro = global/terbobot volume)")
    for nama, a in agg.items():
        tanda = "  <- " + label if nama == "chronos" else ""
        print(f"{nama:<12} {a['MASE_macro']:>7.3f} {a['WAPE_macro']:>8.3f} | "
              f"{a['WAPE_micro']:>8.3f} {a['MAE_micro']:>8.2f}{tanda}")

    b, c = agg["ma7"], agg["chronos"]
    print(f"\nvs baseline ma7:")
    for k, nama in (("WAPE_macro", "WAPE macro"), ("WAPE_micro", "WAPE micro"), ("MASE_macro", "MASE")):
        d = (b[k] - c[k]) / b[k] * 100
        print(f"  {nama:<11} {b[k]:.3f} -> {c[k]:.3f}  ({d:+.1f}%)"
              f"{'  <- MENANG' if d > 0 else '  <- KALAH'}")

    print("\nCATATAN: micro-WAPE adalah definisi baku WAPE dan paling dekat dengan")
    print("dampak rupiah. Klaim keunggulan HARUS menyebut agregasi mana yang dipakai.")

    per_sku_ms = durasi / max(1, len(konteks)) * 1000
    print(f"\nLatensi inference di {device}: {durasi:.1f}s untuk {len(konteks)} SKU "
          f"({per_sku_ms:.0f} ms/SKU)")
    print(f"  proyeksi 12 SKU (dataset demo): {per_sku_ms * 12 / 1000:.1f}s")
    print(f"  proyeksi 200 SKU (batas atas)  : {per_sku_ms * 200 / 1000:.1f}s  "
          f"{'<- LANGGAR NFR §11' if per_sku_ms * 200 / 1000 > 10 else ''}")


if __name__ == "__main__":
    main()
