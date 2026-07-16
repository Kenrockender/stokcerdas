"""Preprocessing FreshRetailNet-50K -> kontrak CSV backend (PLAN ML5/ML6).

Skema sumber (dikonfirmasi dari dataset card HuggingFace + arXiv:2505.16319,
BUKAN diasumsikan — lihat README.md di folder ini untuk detail verifikasi):

    city_id, store_id, management_group_id,
    first_category_id, second_category_id, third_category_id, product_id,
    dt (str, "YYYY-MM-DD"),
    sale_amount (float, total penjualan harian),
    hours_sale (list[24] float, breakdown per jam),
    stock_hour6_22_cnt (int, jumlah JAM stockout antara 06:00-22:00),
    hours_stock_status (list[24] biner, status stok per jam),
    discount, holiday_flag, activity_flag,
    precpt, avg_temperature, avg_humidity, avg_wind_level.

PENTING: dataset sudah berlevel HARIAN (satu baris = satu hari), bukan
hourly mentah yang perlu diagregasi — array `hours_sale`/`hours_stock_status`
hanya breakdown di DALAM satu baris harian. PRD §8.3 langkah 1 sebelumnya
menyebut "agregasi hourly ke harian"; itu tidak akurat dan sudah dikoreksi
di PRD (lihat commit terkait).

Tidak ada kolom nama produk maupun nama kategori tekstual di dataset asli
(hanya ID numerik first/second/third_category_id) — nama_produk & tingkat
"keperishable-an" DISINTESIS di sini dari sinyal yang ada (pola penjualan +
stockout), bukan dari semantik kategori yang memang tidak tersedia. Ini
adalah keterbatasan yang didokumentasikan secara eksplisit (PRD §8.1),
bukan kelalaian.

Alur modul ini (PLAN ML5 -> ML6 -> kontrak §7.4):
    1. infer_stock_status_encoding  - tentukan encoding 0/1 secara empiris
    2. correct_censored_demand      - koreksi/exclude hari yang stockout parah
    3. assign_shelf_life_days       - sintesis shelf-life dari tier perishability
    4. synthesize_stok_awal         - sintesis stok_saat_ini dari pola stockout
    5. to_app_csv                   - keluarkan CSV sesuai kontrak §7.4
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# ASUMSI YANG DIKALIBRASI (dokumentasikan alasan tiap angka; sesuaikan
# setelah tim benar-benar melihat distribusi dataset asli — lihat README).
# ---------------------------------------------------------------------------

# Jendela jam buka yang dipakai definisi stock_hour6_22_cnt sumber (06-22 = 16 jam)
OPEN_HOURS = 16

# Censored demand (ML5): hari dengan stockout >= threshold ini terlalu parah
# untuk dikoreksi secara andal (sisa jam buka terlalu sedikit, noise besar
# saat diskalakan) -> dikeluarkan dari data training, bukan dikoreksi.
EXCLUDE_IF_STOCKOUT_HOURS_GE = 12  # >=12 dari 16 jam buka stockout -> exclude
# Di bawah itu tapi masih stockout (>0 jam) -> koreksi proporsional sederhana:
# demand_koreksi = sale_amount * OPEN_HOURS / jam_tersedia
# Asumsi: laju permintaan per jam konstan sepanjang jam buka (naif, dicatat
# sebagai limitasi -- lihat README, bagian "Limitasi").

# Shelf-life synthesis (ML6): tier perishability dari skor gabungan
# (coefficient of variation penjualan + frekuensi stockout) per kategori
# first_category_id, dipetakan ke range hari. TIDAK memakai nama kategori
# (tidak tersedia di sumber) -- proxy berbasis perilaku data, didokumentasikan
# sebagai keterbatasan. Kuartil skor tertinggi = paling volatile/mudah
# stockout = diasumsikan paling cepat rusak.
SHELF_LIFE_TIERS_DAYS: list[tuple[float, tuple[int, int] | None]] = [
    (0.75, (1, 3)),    # kuartil teratas skor perishability -> sangat cepat rusak
    (0.50, (4, 7)),
    (0.25, (8, 21)),
    (0.00, None),      # kuartil terendah -> diperlakukan non-perishable
]

# stok_saat_ini synthesis (ML6): "days of cover" = stok_saat_ini / avg_demand_harian.
# Referensi range diturunkan dari pola umum dataset inventory ritel publik
# (mis. Kaggle "Retail Store Inventory Forecasting Dataset", PRD §8.1) --
# BELUM dikalibrasi presisi ke distribusi asli Kaggle tsb (butuh akses
# internet/Kaggle API yang tidak tersedia saat modul ini ditulis). TODO tim:
# unduh dataset itu, cek kolom `Inventory Level`, sesuaikan dua konstanta ini.
DAYS_OF_COVER_RANGE_SERING_STOCKOUT = (0.5, 3.0)   # toko sering kehabisan stok
DAYS_OF_COVER_RANGE_JARANG_STOCKOUT = (3.0, 10.0)  # toko jarang kehabisan stok
STOCKOUT_FREQ_THRESHOLD_SERING = 0.15  # >15% hari ada stockout -> "sering"

RANDOM_SEED = 42


def infer_stock_status_encoding(df: pd.DataFrame, sample_size: int = 5000) -> int:
    """Tentukan nilai mana di `hours_stock_status` yang berarti "tersedia".

    Dataset card tidak menjelaskan arah encoding secara eksplisit. Asumsi:
    toko retail secara mayoritas waktu BERSTOK (bukan stockout) -- jadi nilai
    dengan proporsi lebih tinggi di seluruh array adalah "tersedia" (1 dalam
    hasil fungsi ini berarti "kode X = tersedia", dikembalikan sebagai X).

    Return: 1 jika bit 1 berarti "tersedia" (0 = stockout), atau 0 jika
    sebaliknya (bit 0 = tersedia, 1 = stockout).
    """
    sample = df["hours_stock_status"].sample(
        min(sample_size, len(df)), random_state=RANDOM_SEED
    )
    all_bits = np.concatenate([np.asarray(x) for x in sample])
    mean_bit = all_bits.mean()
    tersedia_value = 1 if mean_bit >= 0.5 else 0
    return tersedia_value


def correct_censored_demand(
    df: pd.DataFrame, tersedia_value: int
) -> tuple[pd.DataFrame, dict]:
    """Koreksi/exclude permintaan yang ter-censor akibat stockout (ML5).

    - stockout_hours = OPEN_HOURS - stock_hour6_22_cnt jika stock_hour6_22_cnt
      dihitung sbg "jam TERSEDIA"; sumber menamainya "stockout_cnt" secara
      literal (nama kolom `stock_hour6_22_cnt` ambigu di card) -- di sini kita
      HITUNG ULANG jam stockout langsung dari `hours_stock_status` (lebih
      dapat diverifikasi) alih-alih memercayai `stock_hour6_22_cnt` mentah.
    - >= EXCLUDE_IF_STOCKOUT_HOURS_GE jam stockout -> baris dibuang (censoring
      terlalu berat untuk dikoreksi andal).
    - 0 < stockout < threshold -> qty_terjual dikoreksi naik proporsional.
    - 0 jam stockout -> tidak berubah.
    """
    hours = np.stack(df["hours_stock_status"].apply(np.asarray).to_numpy())
    stockout_hours = (hours != tersedia_value).sum(axis=1)

    exclude_mask = stockout_hours >= EXCLUDE_IF_STOCKOUT_HOURS_GE
    n_excluded = int(exclude_mask.sum())

    df = df.loc[~exclude_mask].copy()
    stockout_hours = stockout_hours[~exclude_mask]

    open_hours = OPEN_HOURS - stockout_hours
    open_hours = np.clip(open_hours, 1, OPEN_HOURS)  # hindari div-by-zero
    faktor_koreksi = OPEN_HOURS / open_hours

    n_dikoreksi = int((stockout_hours > 0).sum())
    df["qty_terjual"] = (df["sale_amount"].to_numpy() * faktor_koreksi).round()

    laporan = {
        "baris_dikeluarkan_stockout_parah": n_excluded,
        "baris_dikoreksi_proporsional": n_dikoreksi,
        "tersedia_value_terdeteksi": int(tersedia_value),
    }
    return df, laporan


def _tier_hari(skor_percentile: float) -> tuple[int, int] | None:
    for batas, rentang in SHELF_LIFE_TIERS_DAYS:
        if skor_percentile >= batas:
            return rentang
    return None


def assign_shelf_life_days(df: pd.DataFrame, rng: np.random.Generator) -> pd.Series:
    """Sintesis sisa_umur_simpan_hari per (store_id, product_id) — PRD §8.1/§8.3.

    Skor perishability per first_category_id = rata-rata (CV penjualan +
    frekuensi stockout) di kategori tsb, lalu di-rank jadi persentil.
    Kategori dengan skor tinggi (penjualan volatil, sering stockout) diberi
    shelf-life pendek; skor rendah (stabil, jarang stockout) -> non-perishable.
    """
    per_sku = df.groupby(["store_id", "product_id", "first_category_id"]).agg(
        cv_penjualan=("qty_terjual", lambda s: s.std() / s.mean() if s.mean() else 0),
        freq_stockout=("ada_stockout", "mean"),
    )
    per_kategori = per_sku.groupby("first_category_id").agg(
        cv_penjualan=("cv_penjualan", "mean"),
        freq_stockout=("freq_stockout", "mean"),
    )
    skor = per_kategori["cv_penjualan"].rank(pct=True) * 0.5 + per_kategori[
        "freq_stockout"
    ].rank(pct=True) * 0.5
    tier_per_kategori = skor.apply(_tier_hari)

    hasil = {}
    for (store_id, product_id, cat), _ in per_sku.iterrows():
        rentang = tier_per_kategori.loc[cat]
        if rentang is None:
            hasil[(store_id, product_id)] = None
        else:
            lo, hi = rentang
            hasil[(store_id, product_id)] = int(rng.integers(lo, hi + 1))
    # dtype=object eksplisit: mencegah pandas meng-upcast dict campuran
    # int/None ke float64 (yang diam-diam mengubah None jadi NaN)
    return pd.Series(hasil, name="sisa_umur_simpan_hari", dtype=object)


def synthesize_stok_awal(
    df: pd.DataFrame, rng: np.random.Generator
) -> pd.Series:
    """Sintesis stok_saat_ini per (store_id, product_id) — PRD §8.1/§8.3.

    stok_saat_ini = avg_demand_harian (7 hari terakhir) x days_of_cover,
    dengan days_of_cover disampel dari range yang bergantung pada frekuensi
    stockout historis SKU tsb (lihat konstanta DAYS_OF_COVER_RANGE_*).
    """
    hasil = {}
    for (store_id, product_id), grp in df.groupby(["store_id", "product_id"]):
        grp = grp.sort_values("dt")
        avg_demand = grp["qty_terjual"].tail(7).mean()
        freq_stockout = grp["ada_stockout"].mean()

        lo, hi = (
            DAYS_OF_COVER_RANGE_SERING_STOCKOUT
            if freq_stockout >= STOCKOUT_FREQ_THRESHOLD_SERING
            else DAYS_OF_COVER_RANGE_JARANG_STOCKOUT
        )
        days_of_cover = rng.uniform(lo, hi)
        hasil[(store_id, product_id)] = max(0, round(avg_demand * days_of_cover))
    return pd.Series(hasil, name="stok_saat_ini")


def to_app_csv(df: pd.DataFrame, rng: np.random.Generator) -> pd.DataFrame:
    """Rakit dataframe akhir sesuai kontrak backend PRD §7.4."""
    shelf = assign_shelf_life_days(df, rng)
    stok = synthesize_stok_awal(df, rng)

    out = df.copy()
    out["sku_id"] = out["store_id"].astype(str) + "_" + out["product_id"].astype(str)
    # Tidak ada nama produk asli di sumber -> label sintetik dari ID kategori,
    # didokumentasikan sebagai keterbatasan (bukan nama produk sungguhan).
    out["nama_produk"] = (
        "Produk "
        + out["first_category_id"].astype(str)
        + "-"
        + out["second_category_id"].astype(str)
        + "-"
        + out["third_category_id"].astype(str)
        + " (SKU "
        + out["product_id"].astype(str)
        + ")"
    )
    out["tanggal"] = out["dt"]

    key = list(zip(out["store_id"], out["product_id"]))
    out["stok_saat_ini"] = [stok.get(k, 0) for k in key]
    out["sisa_umur_simpan_hari"] = [shelf.get(k) for k in key]

    kolom = [
        "sku_id",
        "nama_produk",
        "tanggal",
        "qty_terjual",
        "stok_saat_ini",
        "sisa_umur_simpan_hari",
    ]
    return out[kolom].sort_values(["sku_id", "tanggal"]).reset_index(drop=True)


def jalankan_pipeline(df_raw: pd.DataFrame, seed: int = RANDOM_SEED) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)

    tersedia_value = infer_stock_status_encoding(df_raw)
    df, laporan_censoring = correct_censored_demand(df_raw, tersedia_value)

    hours = np.stack(df["hours_stock_status"].apply(np.asarray).to_numpy())
    df["ada_stockout"] = (hours != tersedia_value).any(axis=1)

    hasil = to_app_csv(df, rng)
    laporan = {
        "baris_input": len(df_raw),
        "baris_setelah_censoring": len(df),
        "sku_unik": hasil["sku_id"].nunique(),
        **laporan_censoring,
    }
    return hasil, laporan


def _buat_data_sintetik_untuk_selftest(n_sku: int = 5, n_hari: int = 30) -> pd.DataFrame:
    """Data sintetik dengan skema PERSIS sama seperti FreshRetailNet-50K,
    dipakai untuk self-test tanpa perlu mengunduh dataset asli."""
    rng = np.random.default_rng(0)
    rows = []
    tanggal = pd.date_range("2026-01-01", periods=n_hari)
    for sku_i in range(n_sku):
        store_id, product_id = 100 + sku_i // 2, 200 + sku_i
        base_demand = rng.uniform(5, 30)
        for d in tanggal:
            hours_sale = np.clip(rng.poisson(base_demand / 16, 24), 0, None).astype(float)
            # simulasikan stockout acak di jam-jam belakangan pada ~20% hari
            hours_status = np.ones(24, dtype=int)
            if rng.random() < 0.2:
                mulai = rng.integers(14, 22)
                hours_status[mulai:] = 0
                hours_sale[mulai:] = 0
            rows.append(
                {
                    "city_id": 1,
                    "store_id": store_id,
                    "management_group_id": 1,
                    "first_category_id": sku_i % 3,
                    "second_category_id": sku_i % 5,
                    "third_category_id": sku_i,
                    "product_id": product_id,
                    "dt": d.strftime("%Y-%m-%d"),
                    "sale_amount": float(hours_sale.sum()),
                    "hours_sale": hours_sale.tolist(),
                    "stock_hour6_22_cnt": int((hours_status[6:22] == 0).sum()),
                    "hours_stock_status": hours_status.tolist(),
                    "discount": 0.0,
                    "holiday_flag": 0,
                    "activity_flag": 0,
                    "precpt": 0.0,
                    "avg_temperature": 20.0,
                    "avg_humidity": 50.0,
                    "avg_wind_level": 1.0,
                }
            )
    return pd.DataFrame(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument(
        "input",
        nargs="?",
        type=Path,
        help="Parquet hasil download_freshretailnet.py. Kosongkan untuk --self-test.",
    )
    ap.add_argument("--out", type=Path, default=Path("../../data/demo/preprocessed.csv"))
    ap.add_argument(
        "--self-test",
        action="store_true",
        help="Jalankan pipeline di data sintetik (skema sama) tanpa dataset asli.",
    )
    args = ap.parse_args()

    if args.self_test or args.input is None:
        print("Mode self-test: memakai data sintetik berskema FreshRetailNet-50K.")
        df_raw = _buat_data_sintetik_untuk_selftest()
    else:
        df_raw = pd.read_parquet(args.input)

    hasil, laporan = jalankan_pipeline(df_raw)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    hasil.to_csv(args.out, index=False)

    print(f"Tersimpan: {args.out} ({len(hasil)} baris, {laporan['sku_unik']} SKU)")
    print("Laporan preprocessing:")
    for k, v in laporan.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
