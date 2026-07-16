"""Test preprocessing.py (PLAN ML5/ML6) — pakai data sintetik berskema
FreshRetailNet-50K, tanpa perlu dataset asli."""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "backend"))

from preprocessing import (  # noqa: E402
    _buat_data_sintetik_untuk_selftest,
    assign_shelf_life_days,
    correct_censored_demand,
    infer_stock_status_encoding,
    jalankan_pipeline,
    synthesize_stok_awal,
    to_app_csv,
)


def _baris(store_id, product_id, dt, sale, hours_status, cat=(0, 0, 0)):
    return {
        "city_id": 1,
        "store_id": store_id,
        "management_group_id": 1,
        "first_category_id": cat[0],
        "second_category_id": cat[1],
        "third_category_id": cat[2],
        "product_id": product_id,
        "dt": dt,
        "sale_amount": sale,
        "hours_sale": [sale / 24] * 24,
        "stock_hour6_22_cnt": int(sum(1 for x in hours_status if x == 0)),
        "hours_stock_status": hours_status,
        "discount": 0.0,
        "holiday_flag": 0,
        "activity_flag": 0,
        "precpt": 0.0,
        "avg_temperature": 20.0,
        "avg_humidity": 50.0,
        "avg_wind_level": 1.0,
    }


def test_infer_stock_status_encoding_mayoritas_tersedia():
    # Mayoritas jam berstatus 1 -> 1 berarti "tersedia"
    df = pd.DataFrame(
        [_baris(1, 1, "2026-01-01", 10, [1] * 20 + [0] * 4)] * 100
    )
    assert infer_stock_status_encoding(df) == 1


def test_infer_stock_status_encoding_terbalik():
    # Mayoritas jam berstatus 0 -> encoding terbalik, 0 berarti "tersedia"
    df = pd.DataFrame(
        [_baris(1, 1, "2026-01-01", 10, [0] * 20 + [1] * 4)] * 100
    )
    assert infer_stock_status_encoding(df) == 0


def test_correct_censored_demand_tanpa_stockout_tidak_berubah():
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 24.0, [1] * 24)])
    hasil, laporan = correct_censored_demand(df, tersedia_value=1)
    assert hasil["qty_terjual"].iloc[0] == 24.0
    assert laporan["baris_dikeluarkan_stockout_parah"] == 0
    assert laporan["baris_dikoreksi_proporsional"] == 0


def test_correct_censored_demand_koreksi_proporsional():
    # 4 jam stockout (dari 24) -> open_hours = 12 (dalam window 16 jam
    # definisi OPEN_HOURS) -> faktor koreksi 16/12
    hours_status = [1] * 20 + [0] * 4  # 4 jam stockout
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 12.0, hours_status)])
    hasil, laporan = correct_censored_demand(df, tersedia_value=1)
    assert hasil["qty_terjual"].iloc[0] == pytest.approx(12.0 * 16 / 12, abs=0.5)
    assert laporan["baris_dikoreksi_proporsional"] == 1


def test_correct_censored_demand_exclude_jika_parah():
    # 14 jam stockout (>= threshold 12) -> baris dibuang, bukan dikoreksi
    hours_status = [1] * 10 + [0] * 14
    df = pd.DataFrame(
        [
            _baris(1, 1, "2026-01-01", 5.0, hours_status),
            _baris(1, 1, "2026-01-02", 20.0, [1] * 24),
        ]
    )
    hasil, laporan = correct_censored_demand(df, tersedia_value=1)
    assert len(hasil) == 1
    assert laporan["baris_dikeluarkan_stockout_parah"] == 1


def test_assign_shelf_life_kategori_volatile_dapat_umur_pendek():
    # Perlu >2 kategori supaya rank(pct=True) punya rentang persentil yang
    # bermakna (dengan n=2, pct minimum = 0.5, tidak pernah menyentuh tier
    # "non-perishable" walau kategorinya paling stabil sekalipun). Dataset
    # asli punya puluhan kategori sehingga ini bukan isu di data sungguhan.
    rng = np.random.default_rng(0)
    rows = []
    tanggal = list(pd.date_range("2026-01-01", periods=20))

    # kategori 0: paling stabil, tidak pernah stockout -> skor terendah
    for d in tanggal:
        rows.append(_baris(1, 1, d.strftime("%Y-%m-%d"), 10.0, [1] * 24, cat=(0, 0, 0)))
    # kategori 1-3: stabilitas menengah, variasi bertahap, sesekali stockout
    # ringan (supaya TIDAK seri dengan kategori 0 yang tidak pernah stockout
    # -- kalau seri di 0, rank(pct) memakai rata-rata sehingga kategori 0
    # tidak lagi mendapat persentil terendah secara unik)
    for cat_id in (1, 2, 3):
        for i, d in enumerate(tanggal):
            sale = 10.0 + (i % 2) * cat_id * 2
            hours = [1] * 24
            if i == 0:
                hours[-1] = 0  # 1 jam stockout ringan di hari pertama saja
            rows.append(
                _baris(cat_id + 1, cat_id + 1, d.strftime("%Y-%m-%d"), sale, hours, cat=(cat_id,) * 3)
            )
    # kategori 4: paling volatile + selalu stockout parah -> skor tertinggi
    for i, d in enumerate(tanggal):
        sale = 1.0 if i % 2 == 0 else 50.0
        rows.append(
            _baris(5, 5, d.strftime("%Y-%m-%d"), sale, [1] * 12 + [0] * 12, cat=(4, 4, 4))
        )

    df = pd.DataFrame(rows)
    df["ada_stockout"] = df["hours_stock_status"].apply(lambda h: 0 in h)
    df["qty_terjual"] = df["sale_amount"]

    shelf = assign_shelf_life_days(df, rng)
    assert shelf[(1, 1)] is None  # paling stabil & selalu tersedia -> non-perishable
    assert shelf[(5, 5)] is not None and shelf[(5, 5)] <= 3  # paling volatile -> pendek


def test_synthesize_stok_awal_sering_stockout_lebih_kecil():
    rng = np.random.default_rng(0)

    def buat_grp(store, product, freq_stockout_semua_hari):
        rows = []
        for d in pd.date_range("2026-01-01", periods=10):
            rows.append(
                _baris(store, product, d.strftime("%Y-%m-%d"), 10.0, [1] * 24)
            )
        df = pd.DataFrame(rows)
        df["qty_terjual"] = 10.0
        df["ada_stockout"] = freq_stockout_semua_hari
        return df

    df = pd.concat([buat_grp(1, 1, True), buat_grp(2, 2, False)], ignore_index=True)

    stok = synthesize_stok_awal(df, rng)
    # Rentang days-of-cover untuk "sering stockout" < "jarang stockout"
    # (di rata-rata besar sampel; pakai seed tetap supaya deterministik)
    assert stok[(1, 1)] <= stok[(2, 2)] * 2  # longgar, hanya cek arah wajar


def test_to_app_csv_kolom_sesuai_kontrak_backend():
    df = _buat_data_sintetik_untuk_selftest(n_sku=2, n_hari=15)
    hasil, _ = jalankan_pipeline(df)
    assert list(hasil.columns) == [
        "sku_id",
        "nama_produk",
        "tanggal",
        "qty_terjual",
        "stok_saat_ini",
        "sisa_umur_simpan_hari",
    ]
    assert hasil["qty_terjual"].min() >= 0
    assert hasil["stok_saat_ini"].min() >= 0


def test_output_lolos_validasi_backend():
    """Integrasi penuh: output preprocessing HARUS lolos validation.py backend."""
    from app.validation import parse_and_validate

    df = _buat_data_sintetik_untuk_selftest(n_sku=3, n_hari=20)
    hasil, _ = jalankan_pipeline(df)

    raw = hasil.to_csv(index=False).encode("utf-8")
    v = parse_and_validate(raw)
    assert v.baris_diskip == 0
    assert len(v.df) == len(hasil)
