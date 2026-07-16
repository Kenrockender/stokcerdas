"""Download subset FreshRetailNet-50K + agregasi harian (PLAN ML1/ML2).

CATATAN: dataset penuh berukuran besar (~50 ribu deret hourly x 90 hari).
Script ini mengambil subset terkontrol untuk pengembangan — jumlah toko
dibatasi via --max-stores. Butuh: pip install datasets pyarrow

Pakai:
    python download_freshretailnet.py --max-stores 20 --out ../data_work/

Output: parquet harian per store-SKU dengan kolom yang dibutuhkan pipeline
(sku_id, tanggal, qty_terjual, + kolom stockout untuk penanganan censored
demand di PRD §8.3 poin 2).
"""

import argparse
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--max-stores", type=int, default=20)
    ap.add_argument("--out", type=Path, default=Path("../data_work"))
    args = ap.parse_args()

    try:
        from datasets import load_dataset
    except ImportError:
        raise SystemExit("Butuh paket 'datasets': pip install datasets pyarrow")

    import pandas as pd

    print("Mengunduh FreshRetailNet-50K (streaming, subset)...")
    ds = load_dataset("Dingdong-Inc/FreshRetailNet-50K", split="train", streaming=True)

    rows = []
    toko_terpilih: set = set()
    for rec in ds:
        sid = rec["store_id"]
        if sid not in toko_terpilih:
            if len(toko_terpilih) >= args.max_stores:
                continue
            toko_terpilih.add(sid)
        rows.append(rec)

    df = pd.DataFrame(rows)
    print(f"Terunduh: {len(df)} deret dari {len(toko_terpilih)} toko")
    print(f"Kolom: {list(df.columns)}")

    args.out.mkdir(parents=True, exist_ok=True)
    out_file = args.out / f"freshretailnet_subset_{args.max_stores}toko.parquet"
    df.to_parquet(out_file)
    print(f"Tersimpan: {out_file}")
    print()
    print("Langkah berikutnya (PLAN ML5-ML6):")
    print("  1. Agregasi hourly -> harian per store-SKU")
    print("  2. Masking/koreksi periode stockout (censored demand, PRD §8.3)")
    print("  3. Sintesis stok_saat_ini + sisa_umur_simpan_hari")
    print("  4. Evaluasi baseline: python baseline_eval.py <hasil.csv>")


if __name__ == "__main__":
    main()
