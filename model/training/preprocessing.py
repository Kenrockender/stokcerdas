"""Preprocessing FreshRetailNet-50K -> kontrak CSV backend (PLAN ML5/ML6).

Skema sumber (dikonfirmasi dari dataset card HuggingFace + arXiv:2505.16319,
lalu DIVERIFIKASI ULANG langsung di data asli — lihat README.md):

    city_id, store_id, management_group_id,
    first_category_id, second_category_id, third_category_id, product_id,
    dt (str, "YYYY-MM-DD"),
    sale_amount (float, penjualan harian SETELAH NORMALISASI GLOBAL),
    hours_sale (list[24] float, breakdown per jam, juga ternormalisasi),
    stock_hour6_22_cnt (int, jumlah JAM STOCKOUT antara 06:00-22:00),
    hours_stock_status (list[24] biner, 1 = STOCKOUT, 0 = tersedia),
    discount, holiday_flag, activity_flag,
    precpt, avg_temperature, avg_humidity, avg_wind_level.

Dua fakta di atas TIDAK ditebak, tapi dibuktikan di data (16 Juli 2026):

1. `hours_stock_status`: dataset card hanya menyebut "hourly out-of-stock
   status" tanpa menjelaskan arah encoding. Dibuktikan dengan mencocokkan
   jumlah bit di jendela jam 6-22 terhadap `stock_hour6_22_cnt` (yang oleh
   card didefinisikan eksplisit sebagai jumlah jam out-of-stock):
   bit 1 = stockout cocok 100.0%, bit 0 = stockout hanya 2.84%.
   Cek silang independen: rata-rata `hours_sale` saat bit=1 adalah 0.005
   vs 0.055 saat bit=0 (11x lebih rendah) — konsisten dengan stockout.

2. `sale_amount` bukan hitungan unit: card menyebut "daily sales amount
   after global normalization (Multiplied by a specific coefficient)".
   Median penjualan harian per SKU hanya 0.66 dan nilainya bukan kelipatan
   0.1 (mis. 0.07, 0.14, 0.17). Karena koefisiennya GLOBAL (satu konstanta
   untuk seluruh dataset), seluruh struktur relatif antar-SKU/waktu utuh —
   lihat SALE_AMOUNT_SCALE di bawah.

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
    1. verify_stock_status_encoding - buktikan encoding vs stock_hour6_22_cnt
    2. correct_censored_demand      - koreksi/exclude hari yang stockout parah
    3. assign_shelf_life_days       - sintesis shelf-life dari tier perishability
    4. synthesize_stok_awal         - sintesis stok_saat_ini dari pola stockout
    5. to_app_csv                   - skala + bulatkan, keluarkan CSV kontrak §7.4
"""

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

# ---------------------------------------------------------------------------
# ASUMSI YANG DIKALIBRASI (dokumentasikan alasan tiap angka; sesuaikan
# setelah tim benar-benar melihat distribusi dataset asli — lihat README).
# ---------------------------------------------------------------------------

# Jendela jam buka sesuai definisi stock_hour6_22_cnt di sumber: jam 6..21
# (16 jam). PENTING: hitungan stockout WAJIB dibatasi ke jendela ini. Bit di
# luar jendela (malam) mayoritas bernilai 1 karena toko tutup/belum restock —
# menghitung 24 jam membuat 9.7% baris punya "jam buka <= 0" lalu ter-clip ke
# 1, menghasilkan faktor koreksi 16x yang menggelembungkan permintaan.
# Diukur langsung di train.parquet: rata-rata jam stockout 5.88 (24 jam, salah)
# vs 3.10 (jendela 6-22, benar).
OPEN_HOUR_START, OPEN_HOUR_END = 6, 22
OPEN_HOURS = OPEN_HOUR_END - OPEN_HOUR_START  # 16

# Nilai bit yang berarti STOCKOUT. Dibuktikan 100% cocok terhadap kolom
# stock_hour6_22_cnt (lihat docstring modul); tetap diverifikasi ulang saat
# runtime oleh verify_stock_status_encoding() agar tidak diam-diam salah bila
# sumber berubah.
STOCKOUT_BIT = 1

# Censored demand (ML5): hari dengan stockout >= threshold ini terlalu parah
# untuk dikoreksi secara andal (sisa jam buka terlalu sedikit, noise besar
# saat diskalakan) -> dikeluarkan dari data training, bukan dikoreksi.
EXCLUDE_IF_STOCKOUT_HOURS_GE = 12  # >=12 dari 16 jam buka stockout -> exclude
# Di bawah itu tapi masih stockout (>0 jam) -> koreksi proporsional sederhana:
# demand_koreksi = sale_amount * OPEN_HOURS / jam_tersedia
# Asumsi: laju permintaan per jam konstan sepanjang jam buka (naif, dicatat
# sebagai limitasi -- lihat README, bagian "Limitasi").

# Skala penjualan (lihat docstring modul): sumber sudah dinormalisasi global
# dengan koefisien rahasia, sehingga satuan fisiknya tidak diketahui dan
# median penjualan harian per SKU hanya 0.66 — kalau langsung dibulatkan ke
# integer sesuai kontrak §7.4, hampir semua hari kolaps jadi 0/1 dan datanya
# rusak. Karena koefisien sumber bersifat GLOBAL (satu konstanta), mengalikan
# ulang dengan konstanta global kita sendiri TIDAK mengubah struktur relatif
# apa pun (rasio antar-SKU, pola musiman, tren) — hanya memilih skala lain
# yang terbaca wajar sebagai "unit terjual" untuk konteks UMKM.
# Nilai 20 dipilih supaya median SKU ~13 unit/hari (skala warung realistis);
# ini keputusan presentasi, bukan klaim tentang satuan asli. Didokumentasikan
# transparan di proposal.
SALE_AMOUNT_SCALE = 20.0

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
#
# Dikalibrasi terhadap dataset acuan PRD §8.1 -- Kaggle "Retail Store Inventory
# Forecasting Dataset" (punya kolom `Inventory Level` eksplisit). Diukur ulang
# lewat `calibrate_days_of_cover.py` (reproducible, 17 Juli 2026):
#     per observasi harian: min 0.34 | p5 0.53 | median 2.00 | p95 3.50 | max 3.95
#     per SKU (rata-rata) : median 2.02 | std 0.051
#
# TEMUAN: dataset acuan itu TIDAK LAYAK dipakai sebagai anchor ABSOLUT, karena
#   (a) std antar-SKU cuma 0.051 dan SETIAP kategori mendarat di ~2.00 persis
#       -> jelas sintetik dengan aturan stok tetap (~2x penjualan harian);
#       sebaran flat-nya artefak generator, bukan perilaku ritel nyata;
#   (b) mode ritelnya beda jauh dari persona kita -- cover ~2 hari adalah pola
#       peritel yang restock harian, sedangkan target produk ini toko kelontong
#       yang order MINGGUAN (karena itu horizon forecast = 7 hari);
#   (c) kategorinya Electronics/Furniture/Toys/Clothing -- siklus pengadaannya
#       tidak sebanding dengan warung.
# Bukti (c) bahwa memakainya sebagai anchor absolut merusak: dengan cover
# dibatasi <=3.5 hari sementara rule engine membandingkan ke permintaan 7 hari,
# TIDAK MUNGKIN ada SKU yang kelebihan stok -- 100% rekomendasi jadi "tambah
# order" dan cabang "risiko kadaluarsa" tidak pernah tereksekusi.
#
# KEPUTUSAN: acuan dipakai untuk RASIO SEBARAN relatifnya saja (masih
# informatif: seberapa lebar cover antar-observasi), sedangkan TITIK TENGAHnya
# di-anchor ke siklus order persona produk ini (mingguan = FORECAST_HORIZON).
# Variasi antar-SKU tetap dari sinyal NYATA FreshRetailNet (frekuensi stockout,
# lihat STOCKOUT_FREQ_PERCENTILE_SERING) -- ini kontribusi kita dan justru
# lebih berdasar daripada acuan sintetiknya.
DOC_SPREAD_RATIO_LOW = 0.27   # p5/median acuan  = 0.53 / 2.00
DOC_SPREAD_RATIO_HIGH = 1.75  # p95/median acuan = 3.50 / 2.00
DOC_CENTER_DAYS = 7.0         # satu siklus order persona (toko kelontong, mingguan)

# SKU yang historisnya sering stockout memegang cover lebih tipis dari median.
DAYS_OF_COVER_RANGE_SERING_STOCKOUT = (DOC_CENTER_DAYS * DOC_SPREAD_RATIO_LOW, DOC_CENTER_DAYS)
DAYS_OF_COVER_RANGE_JARANG_STOCKOUT = (DOC_CENTER_DAYS, DOC_CENTER_DAYS * DOC_SPREAD_RATIO_HIGH)

# Batas "sering stockout" ditentukan RELATIF terhadap distribusi data yang
# sedang diproses (persentil), bukan angka absolut. Versi sebelumnya memakai
# tebakan absolut 0.15 yang ternyata menggolongkan 99% SKU sebagai "sering"
# di data asli -- distribusi sebenarnya freq_stockout adalah 0.13-0.71
# (median 0.38), karena fresh grocery memang rutin sold-out menjelang tutup.
# Median split membuat pembagiannya bermakna (~50/50) dan otomatis menyesuaikan
# bila subset data diganti.
STOCKOUT_FREQ_PERCENTILE_SERING = 0.5

RANDOM_SEED = 42


def _stockout_hours_in_window(df: pd.DataFrame) -> np.ndarray:
    """Jumlah jam stockout per baris, DIBATASI ke jendela jam buka 6-22."""
    hours = np.stack(df["hours_stock_status"].apply(np.asarray).to_numpy())
    window = hours[:, OPEN_HOUR_START:OPEN_HOUR_END]
    return (window == STOCKOUT_BIT).sum(axis=1)


def verify_stock_status_encoding(df: pd.DataFrame, sample_size: int = 20000) -> dict:
    """Buktikan arah encoding `hours_stock_status` terhadap `stock_hour6_22_cnt`.

    Card mendefinisikan `stock_hour6_22_cnt` secara eksplisit sebagai "jumlah
    jam out-of-stock antara 06:00-22:00", jadi kolom itu bisa dipakai sebagai
    kunci jawaban: hitung bit di jendela 6-22 untuk kedua arah dan lihat mana
    yang cocok. Ini menggantikan heuristik "nilai mayoritas = tersedia" yang
    dipakai sebelumnya — heuristik itu kebetulan benar di dataset ini, tapi
    rapuh (akan salah bila mayoritas waktu justru stockout).

    Raise bila STOCKOUT_BIT ternyata tidak cocok, supaya perubahan diam-diam
    di sumber tidak lolos jadi data rusak.
    """
    sample = df.head(min(sample_size, len(df)))
    hours = np.stack(sample["hours_stock_status"].apply(np.asarray).to_numpy())
    window = hours[:, OPEN_HOUR_START:OPEN_HOUR_END]
    cnt = sample["stock_hour6_22_cnt"].to_numpy()

    cocok = {bit: float(((window == bit).sum(axis=1) == cnt).mean()) for bit in (0, 1)}
    if cocok[STOCKOUT_BIT] < 0.99:
        raise ValueError(
            "Encoding hours_stock_status tidak sesuai asumsi: "
            f"bit {STOCKOUT_BIT} hanya cocok {cocok[STOCKOUT_BIT]:.1%} terhadap "
            f"stock_hour6_22_cnt (bit {1 - STOCKOUT_BIT}: {cocok[1 - STOCKOUT_BIT]:.1%}). "
            "Periksa ulang skema sumber sebelum melanjutkan."
        )
    return {
        "encoding_stockout_bit": STOCKOUT_BIT,
        "encoding_cocok_vs_stock_hour6_22_cnt": round(cocok[STOCKOUT_BIT], 4),
    }


def correct_censored_demand(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Koreksi/exclude permintaan yang ter-censor akibat stockout (ML5).

    Jam stockout dihitung ulang dari `hours_stock_status` di jendela jam buka
    (6-22) — bukan 24 jam, dan bukan memercayai `stock_hour6_22_cnt` mentah
    (walau keduanya sudah dibuktikan identik oleh verify_stock_status_encoding).

    - >= EXCLUDE_IF_STOCKOUT_HOURS_GE jam stockout -> baris dibuang (censoring
      terlalu berat untuk dikoreksi andal).
    - 0 < stockout < threshold -> qty dikoreksi naik proporsional.
    - 0 jam stockout -> tidak berubah.

    qty_terjual sengaja dibiarkan FLOAT di sini; pembulatan ke integer sesuai
    kontrak §7.4 dilakukan sekali saja di to_app_csv() setelah penskalaan,
    supaya tidak ada kuantisasi ganda.
    """
    stockout_hours = _stockout_hours_in_window(df)

    exclude_mask = stockout_hours >= EXCLUDE_IF_STOCKOUT_HOURS_GE
    n_excluded = int(exclude_mask.sum())

    df = df.loc[~exclude_mask].copy()
    stockout_hours = stockout_hours[~exclude_mask]

    open_hours = np.clip(OPEN_HOURS - stockout_hours, 1, OPEN_HOURS)
    faktor_koreksi = OPEN_HOURS / open_hours

    n_dikoreksi = int((stockout_hours > 0).sum())
    df["qty_terjual"] = df["sale_amount"].to_numpy() * faktor_koreksi
    df["ada_stockout"] = stockout_hours > 0

    laporan = {
        "baris_dikeluarkan_stockout_parah": n_excluded,
        "baris_dikoreksi_proporsional": n_dikoreksi,
        "rata_jam_stockout_jendela_buka": round(float(stockout_hours.mean()), 2),
        "faktor_koreksi_maks": round(float(faktor_koreksi.max()), 2),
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
    dengan days_of_cover disampel dari range yang bergantung pada seberapa
    sering SKU tsb stockout RELATIF terhadap SKU lain di data yang sama
    (median split; lihat STOCKOUT_FREQ_PERCENTILE_SERING).
    """
    freq_per_sku = df.groupby(["store_id", "product_id"])["ada_stockout"].mean()
    ambang = float(freq_per_sku.quantile(STOCKOUT_FREQ_PERCENTILE_SERING))

    hasil = {}
    for (store_id, product_id), grp in df.groupby(["store_id", "product_id"]):
        grp = grp.sort_values("dt")
        avg_demand = grp["qty_terjual"].tail(7).mean()

        lo, hi = (
            DAYS_OF_COVER_RANGE_SERING_STOCKOUT
            if freq_per_sku[(store_id, product_id)] >= ambang
            else DAYS_OF_COVER_RANGE_JARANG_STOCKOUT
        )
        days_of_cover = rng.uniform(lo, hi)
        hasil[(store_id, product_id)] = max(0, round(avg_demand * days_of_cover))
    return pd.Series(hasil, name="stok_saat_ini")


def to_app_csv(
    df: pd.DataFrame, rng: np.random.Generator, scale: float = SALE_AMOUNT_SCALE
) -> pd.DataFrame:
    """Rakit dataframe akhir sesuai kontrak backend PRD §7.4.

    Penskalaan (lihat SALE_AMOUNT_SCALE) dan pembulatan ke integer dilakukan
    di sini — satu kali, di ujung pipeline, setelah koreksi censoring.
    """
    df = df.copy()
    df["qty_terjual"] = df["qty_terjual"] * scale

    shelf = assign_shelf_life_days(df, rng)
    stok = synthesize_stok_awal(df, rng)

    out = df
    out["qty_terjual"] = out["qty_terjual"].round().clip(lower=0).astype(int)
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


def jalankan_pipeline(
    df_raw: pd.DataFrame,
    seed: int = RANDOM_SEED,
    scale: float = SALE_AMOUNT_SCALE,
) -> tuple[pd.DataFrame, dict]:
    rng = np.random.default_rng(seed)

    laporan_encoding = verify_stock_status_encoding(df_raw)
    df, laporan_censoring = correct_censored_demand(df_raw)
    hasil = to_app_csv(df, rng, scale)

    laporan = {
        "baris_input": len(df_raw),
        "baris_setelah_censoring": len(df),
        "sku_unik": hasil["sku_id"].nunique(),
        "skala_penjualan": scale,
        "median_qty_harian": float(hasil["qty_terjual"].median()),
        **laporan_encoding,
        **laporan_censoring,
    }
    return hasil, laporan


def _buat_data_sintetik_untuk_selftest(n_sku: int = 5, n_hari: int = 30) -> pd.DataFrame:
    """Data sintetik dengan skema & SEMANTIK sama seperti FreshRetailNet-50K
    (1 = stockout, 0 = tersedia; skala penjualan ternormalisasi kecil),
    dipakai untuk self-test tanpa perlu mengunduh dataset asli."""
    rng = np.random.default_rng(0)
    rows = []
    tanggal = pd.date_range("2026-01-01", periods=n_hari)
    for sku_i in range(n_sku):
        store_id, product_id = 100 + sku_i // 2, 200 + sku_i
        # skala kecil meniru normalisasi global sumber (median harian ~0.7)
        base_demand = rng.uniform(0.3, 1.5)
        for d in tanggal:
            hours_sale = np.zeros(24)
            jam_buka = slice(OPEN_HOUR_START, OPEN_HOUR_END)
            hours_sale[jam_buka] = rng.gamma(2.0, base_demand / 32, OPEN_HOURS)
            # 0 = tersedia (default); malam di luar jam buka ditandai stockout
            # seperti data asli (toko tutup / belum restock)
            hours_status = np.zeros(24, dtype=int)
            hours_status[:OPEN_HOUR_START] = 1
            hours_status[OPEN_HOUR_END:] = 1
            # simulasikan kehabisan stok di jam belakangan pada ~20% hari
            if rng.random() < 0.2:
                mulai = rng.integers(14, OPEN_HOUR_END)
                hours_status[mulai:OPEN_HOUR_END] = 1
                hours_sale[mulai:OPEN_HOUR_END] = 0.0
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
                    "sale_amount": float(hours_sale.sum().round(2)),
                    "hours_sale": hours_sale.round(2).tolist(),
                    "stock_hour6_22_cnt": int(
                        (hours_status[OPEN_HOUR_START:OPEN_HOUR_END] == STOCKOUT_BIT).sum()
                    ),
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
    ap.add_argument(
        "--max-stores",
        type=int,
        default=None,
        help="Batasi jumlah toko (dataset penuh 898 toko x 865 SKU = 4.5 juta baris).",
    )
    ap.add_argument(
        "--max-sku",
        type=int,
        default=None,
        help="Batasi jumlah SKU (product_id) yang diambil.",
    )
    ap.add_argument(
        "--scale",
        type=float,
        default=SALE_AMOUNT_SCALE,
        help=f"Faktor skala penjualan (default {SALE_AMOUNT_SCALE}; sumber ternormalisasi global).",
    )
    args = ap.parse_args()

    if args.self_test or args.input is None:
        print("Mode self-test: memakai data sintetik berskema FreshRetailNet-50K.")
        df_raw = _buat_data_sintetik_untuk_selftest()
    else:
        df_raw = pd.read_parquet(args.input)
        if args.max_stores is not None:
            toko = sorted(df_raw["store_id"].unique())[: args.max_stores]
            df_raw = df_raw[df_raw["store_id"].isin(toko)]
        if args.max_sku is not None:
            sku = sorted(df_raw["product_id"].unique())[: args.max_sku]
            df_raw = df_raw[df_raw["product_id"].isin(sku)]
        print(f"Memproses {len(df_raw)} baris dari {args.input} ...")

    hasil, laporan = jalankan_pipeline(df_raw, scale=args.scale)

    args.out.parent.mkdir(parents=True, exist_ok=True)
    hasil.to_csv(args.out, index=False)

    print(f"Tersimpan: {args.out} ({len(hasil)} baris, {laporan['sku_unik']} SKU)")
    print("Laporan preprocessing:")
    for k, v in laporan.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
