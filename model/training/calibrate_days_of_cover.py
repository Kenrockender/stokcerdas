"""Kalibrasi konstanta DAYS_OF_COVER_RANGE_* dari dataset referensi (PRD §8.1).

Dataset utama (FreshRetailNet-50K) tidak punya kolom stok, jadi `stok_saat_ini`
harus disintesis. Supaya angkanya tidak asal, PRD §8.1 menetapkan dataset kedua
sebagai acuan range: "Retail Store Inventory Forecasting Dataset" (Kaggle,
sintetik) yang punya kolom `Inventory Level` eksplisit.

Script ini mengukur days-of-cover (Inventory Level / rata-rata Units Sold
harian) di dataset acuan tsb, supaya konstanta di preprocessing.py punya dasar
yang bisa direproduksi juri — bukan tebakan.

Pakai:
    python calibrate_days_of_cover.py ../data_work/retail_store_inventory.csv

TEMUAN PENTING (diukur 17 Juli 2026) — dibaca sebelum memercayai hasilnya:
dataset acuan ini ternyata SANGAT sintetik. Days-of-cover per SKU punya
std hanya 0.05 (median 2.02), dan SETIAP kategori mendarat di ~2.00 persis.
Keseragaman seperti itu tidak mungkin muncul di data ritel nyata — artinya
`Inventory Level` di sana jelas digenerate dengan aturan tetap (~2x rata-rata
penjualan harian + noise).

Konsekuensinya untuk metodologi kita:
  - Dataset acuan HANYA dipakai untuk meng-anchor MAGNITUDE (berapa hari
    stok yang wajar dipegang toko ritel: ~2 hari, sebaran harian 0.34-3.95).
  - Dataset acuan TIDAK dipakai untuk menentukan BENTUK sebaran, karena
    bentuknya artefak generator (flat), bukan perilaku ritel.
  - Variasi antar-SKU pada sintesis kita tetap diturunkan dari sinyal NYATA
    di FreshRetailNet (frekuensi stockout historis) -- itu kontribusi kita,
    dan justru lebih berdasar daripada acuan sintetiknya.
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd


def ukur(df: pd.DataFrame) -> dict:
    avg_harian = df.groupby(["Store ID", "Product ID"])["Units Sold"].transform("mean")
    doc_harian = (df["Inventory Level"] / avg_harian).replace([np.inf, -np.inf], np.nan).dropna()

    per_sku = df.groupby(["Store ID", "Product ID"]).agg(
        inv=("Inventory Level", "mean"), sold=("Units Sold", "mean")
    )
    doc_sku = (per_sku["inv"] / per_sku["sold"]).replace([np.inf, -np.inf], np.nan).dropna()

    return {
        "n_baris": len(df),
        "n_sku": len(per_sku),
        "harian_p5": float(doc_harian.quantile(0.05)),
        "harian_median": float(doc_harian.median()),
        "harian_p95": float(doc_harian.quantile(0.95)),
        "harian_min": float(doc_harian.min()),
        "harian_max": float(doc_harian.max()),
        "sku_median": float(doc_sku.median()),
        "sku_std": float(doc_sku.std()),
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="retail_store_inventory.csv (Kaggle)")
    args = ap.parse_args()

    df = pd.read_csv(args.input)
    m = ukur(df)

    print(f"Dataset acuan: {args.input}")
    print(f"  {m['n_baris']} baris, {m['n_sku']} store-SKU")
    print()
    print("Days-of-cover (Inventory Level / rata-rata Units Sold harian):")
    print(f"  per observasi harian : min {m['harian_min']:.2f} | p5 {m['harian_p5']:.2f} | "
          f"median {m['harian_median']:.2f} | p95 {m['harian_p95']:.2f} | max {m['harian_max']:.2f}")
    print(f"  per SKU (rata-rata)  : median {m['sku_median']:.2f} | std {m['sku_std']:.3f}")
    print()

    if m["sku_std"] < 0.2:
        print("PERINGATAN: std antar-SKU sangat kecil -> dataset acuan ini sintetik")
        print("dengan aturan stok tetap. Pakai HANYA untuk anchor magnitude,")
        print("JANGAN untuk menentukan bentuk sebaran (lihat docstring modul).")
        print()

    print("Rekomendasi konstanta untuk preprocessing.py:")
    print(f"  Rentang total days-of-cover yang wajar ~ ({m['harian_p5']:.1f}, {m['harian_p95']:.1f})")
    print(f"  Titik tengah (anchor magnitude)         ~ {m['harian_median']:.1f} hari")
    print("  -> bagi rentang itu di titik tengah, bedakan menurut frekuensi")
    print("     stockout NYATA dari FreshRetailNet:")
    print(f"     DAYS_OF_COVER_RANGE_SERING_STOCKOUT = ({m['harian_p5']:.1f}, {m['harian_median']:.1f})")
    print(f"     DAYS_OF_COVER_RANGE_JARANG_STOCKOUT = ({m['harian_median']:.1f}, {m['harian_p95']:.1f})")


if __name__ == "__main__":
    main()
