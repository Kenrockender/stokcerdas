"""Bangun dataset demo bawaan repo dari hasil preprocessing data asli (PLAN ML8).

Dataset demo dipakai juri/pengguna yang tidak punya file CSV sendiri (PRD §6),
jadi harus: kecil (cepat diproses, enak dibaca di UI), tapi tetap menampilkan
ragam kondisi stok yang nyata (perlu di-restock / berlebih / aman).

Pemilihan SKU dibuat STRATIFIED, bukan `head(n)`, supaya demo tidak berat
sebelah ke satu jenis rekomendasi saja: SKU diurutkan menurut days-of-cover
(stok / rata-rata permintaan harian) lalu diambil merata dari seluruh rentang,
dengan syarat jumlah SKU perishable maupun non-perishable sama-sama terwakili.

Pakai:
    python build_demo_dataset.py ../../data/preprocessed_real.csv \
        --out ../../data/demo/demo_freshretail_asli.csv --n-sku 12
"""

import argparse
from pathlib import Path

import pandas as pd


def pilih_sku_stratified(df: pd.DataFrame, n_sku: int) -> list[str]:
    """Pilih n_sku yang tersebar merata di seluruh rentang days-of-cover.

    Menjamin minimal 1/3 slot untuk SKU perishable dan 1/3 untuk
    non-perishable bila keduanya tersedia, supaya kartu "risiko kadaluarsa"
    (nilai jual utama produk) pasti muncul di demo.
    """
    per_sku = df.groupby("sku_id").agg(
        stok=("stok_saat_ini", "first"),
        avg_qty=("qty_terjual", "mean"),
        shelf=("sisa_umur_simpan_hari", "first"),
        n_hari=("tanggal", "nunique"),
    )
    # buang SKU dengan riwayat terlalu pendek (backend butuh >= 14 hari)
    per_sku = per_sku[per_sku["n_hari"] >= 14]
    per_sku = per_sku[per_sku["avg_qty"] > 0]
    per_sku["days_of_cover"] = per_sku["stok"] / per_sku["avg_qty"]

    perishable = per_sku[per_sku["shelf"].notna()].sort_values("days_of_cover")
    non_perish = per_sku[per_sku["shelf"].isna()].sort_values("days_of_cover")

    n_perish = min(len(perishable), max(1, n_sku * 2 // 3))
    n_non = min(len(non_perish), n_sku - n_perish)
    n_perish = min(len(perishable), n_sku - n_non)  # isi sisa bila non kurang

    def ambil_merata(sub: pd.DataFrame, n: int) -> list[str]:
        if n <= 0 or sub.empty:
            return []
        # indeks merata dari terendah -> tertinggi days-of-cover
        posisi = [round(i * (len(sub) - 1) / max(1, n - 1)) for i in range(n)]
        return sub.index[sorted(set(posisi))].tolist()

    return ambil_merata(perishable, n_perish) + ambil_merata(non_perish, n_non)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="CSV hasil preprocessing.py")
    ap.add_argument("--out", type=Path, default=Path("../../data/demo/demo_freshretail_asli.csv"))
    ap.add_argument("--n-sku", type=int, default=12)
    args = ap.parse_args()

    df = pd.read_csv(args.input)
    terpilih = pilih_sku_stratified(df, args.n_sku)
    demo = df[df["sku_id"].isin(terpilih)].sort_values(["sku_id", "tanggal"])

    args.out.parent.mkdir(parents=True, exist_ok=True)
    demo.to_csv(args.out, index=False)

    per = demo.groupby("sku_id").agg(
        stok=("stok_saat_ini", "first"),
        avg=("qty_terjual", "mean"),
        shelf=("sisa_umur_simpan_hari", "first"),
    )
    per["days_of_cover"] = (per["stok"] / per["avg"]).round(1)

    print(f"Tersimpan: {args.out}")
    print(f"  {len(demo)} baris, {demo['sku_id'].nunique()} SKU, "
          f"{demo['tanggal'].nunique()} hari, {args.out.stat().st_size / 1024:.0f} KB")
    print(f"  perishable: {int(per['shelf'].notna().sum())} SKU | "
          f"non-perishable: {int(per['shelf'].isna().sum())} SKU")
    print(f"  days-of-cover: {per['days_of_cover'].min()} - {per['days_of_cover'].max()} "
          f"(median {per['days_of_cover'].median()})")


if __name__ == "__main__":
    main()
