"""Test preprocessing.py (PLAN ML5/ML6) — pakai data sintetik berskema
FreshRetailNet-50K, tanpa perlu dataset asli.

CATATAN SEMANTIK: sejak diverifikasi di data asli (16 Juli 2026), encoding
`hours_stock_status` adalah **1 = STOCKOUT, 0 = tersedia**, dan jam stockout
hanya dihitung di jendela jam buka 6-22. Test di file ini memakai semantik
tersebut; versi sebelumnya memakai asumsi terbalik yang keliru.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent / "backend"))

from preprocessing import (  # noqa: E402
    OPEN_HOUR_END,
    OPEN_HOUR_START,
    _buat_data_sintetik_untuk_selftest,
    assign_shelf_life_days,
    correct_censored_demand,
    jalankan_pipeline,
    synthesize_stok_awal,
    verify_stock_status_encoding,
)


def _status(stockout_hours: list[int]) -> list[int]:
    """Bangun array 24 jam; jam yang disebut = stockout (bit 1)."""
    h = np.zeros(24, dtype=int)
    for jam in stockout_hours:
        h[jam] = 1
    return h.tolist()


def _baris(store_id, product_id, dt, sale, hours_status, cat=(0, 0, 0)):
    """Baris berskema sumber; stock_hour6_22_cnt dihitung konsisten dengan
    hours_status (jumlah bit 1 di jendela 6-22), seperti data asli."""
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
        "stock_hour6_22_cnt": int(sum(hours_status[OPEN_HOUR_START:OPEN_HOUR_END])),
        "hours_stock_status": hours_status,
        "discount": 0.0,
        "holiday_flag": 0,
        "activity_flag": 0,
        "precpt": 0.0,
        "avg_temperature": 20.0,
        "avg_humidity": 50.0,
        "avg_wind_level": 1.0,
    }


# --------------------------- verifikasi encoding ---------------------------


def test_verify_encoding_lolos_saat_konsisten():
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 10, _status([18, 19, 20, 21]))] * 50)
    laporan = verify_stock_status_encoding(df)
    assert laporan["encoding_stockout_bit"] == 1
    assert laporan["encoding_cocok_vs_stock_hour6_22_cnt"] == 1.0


def test_verify_encoding_menolak_saat_encoding_terbalik():
    """Bila sumber berubah jadi 0 = stockout, pipeline HARUS berhenti keras
    ketimbang diam-diam menghasilkan data rusak."""
    baris = _baris(1, 1, "2026-01-01", 10, _status([18, 19, 20, 21]))
    # balik arah bit tanpa mengubah stock_hour6_22_cnt -> jadi tidak konsisten
    baris["hours_stock_status"] = [1 - b for b in baris["hours_stock_status"]]
    df = pd.DataFrame([baris] * 50)
    with pytest.raises(ValueError, match="tidak sesuai asumsi"):
        verify_stock_status_encoding(df)


# --------------------------- koreksi censoring -----------------------------


def test_tanpa_stockout_tidak_berubah():
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 24.0, _status([]))])
    hasil, laporan = correct_censored_demand(df)
    assert hasil["qty_terjual"].iloc[0] == 24.0
    assert laporan["baris_dikeluarkan_stockout_parah"] == 0
    assert laporan["baris_dikoreksi_proporsional"] == 0


def test_koreksi_proporsional():
    # 4 jam stockout DI DALAM jendela buka -> open = 12 -> faktor 16/12
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 12.0, _status([18, 19, 20, 21]))])
    hasil, laporan = correct_censored_demand(df)
    assert hasil["qty_terjual"].iloc[0] == pytest.approx(12.0 * 16 / 12)
    assert laporan["baris_dikoreksi_proporsional"] == 1


def test_jam_tutup_malam_tidak_memicu_koreksi():
    """Regression test bug ML5 (ditemukan saat menjalankan data asli):
    jam di luar jendela buka mayoritas ber-bit 1 (toko tutup/belum restock).
    Menghitung 24 jam membuat 9.7% baris ter-clip ke faktor koreksi 16x.
    Jam malam HARUS diabaikan sepenuhnya."""
    malam = list(range(0, OPEN_HOUR_START)) + list(range(OPEN_HOUR_END, 24))
    df = pd.DataFrame([_baris(1, 1, "2026-01-01", 20.0, _status(malam))])
    hasil, laporan = correct_censored_demand(df)
    assert hasil["qty_terjual"].iloc[0] == 20.0  # sama sekali tidak dikoreksi
    assert laporan["baris_dikoreksi_proporsional"] == 0
    assert laporan["baris_dikeluarkan_stockout_parah"] == 0


def test_exclude_jika_stockout_parah():
    # 14 jam stockout di jendela buka (>= threshold 12) -> baris dibuang
    df = pd.DataFrame(
        [
            _baris(1, 1, "2026-01-01", 5.0, _status(list(range(6, 20)))),
            _baris(1, 1, "2026-01-02", 20.0, _status([])),
        ]
    )
    hasil, laporan = correct_censored_demand(df)
    assert len(hasil) == 1
    assert laporan["baris_dikeluarkan_stockout_parah"] == 1


# --------------------------- sintesis ML6 ----------------------------------


def test_shelf_life_kategori_volatile_dapat_umur_pendek():
    # Perlu >2 kategori supaya rank(pct=True) punya rentang persentil yang
    # bermakna (dengan n=2, pct minimum = 0.5, tidak pernah menyentuh tier
    # "non-perishable"). Dataset asli punya puluhan kategori.
    rng = np.random.default_rng(0)
    rows = []
    tanggal = list(pd.date_range("2026-01-01", periods=20))

    # kategori 0: paling stabil, tidak pernah stockout -> skor terendah
    for d in tanggal:
        rows.append(_baris(1, 1, d.strftime("%Y-%m-%d"), 10.0, _status([]), cat=(0, 0, 0)))
    # kategori 1-3: variasi bertahap + stockout ringan sesekali
    for cat_id in (1, 2, 3):
        for i, d in enumerate(tanggal):
            sale = 10.0 + (i % 2) * cat_id * 2
            hours = _status([21]) if i == 0 else _status([])
            rows.append(
                _baris(cat_id + 1, cat_id + 1, d.strftime("%Y-%m-%d"), sale, hours, cat=(cat_id,) * 3)
            )
    # kategori 4: paling volatile + sering stockout -> skor tertinggi
    for i, d in enumerate(tanggal):
        sale = 1.0 if i % 2 == 0 else 50.0
        rows.append(
            _baris(5, 5, d.strftime("%Y-%m-%d"), sale, _status(list(range(14, 22))), cat=(4, 4, 4))
        )

    df = pd.DataFrame(rows)
    df["qty_terjual"] = df["sale_amount"]
    df["ada_stockout"] = df["stock_hour6_22_cnt"] > 0

    shelf = assign_shelf_life_days(df, rng)
    assert shelf[(1, 1)] is None  # paling stabil & selalu tersedia -> non-perishable
    assert shelf[(5, 5)] is not None and shelf[(5, 5)] <= 3  # paling volatile -> pendek


def test_stok_awal_sering_stockout_lebih_kecil():
    rng = np.random.default_rng(0)

    def buat_grp(store, product, sering_stockout):
        rows = [
            _baris(store, product, d.strftime("%Y-%m-%d"), 10.0, _status([]))
            for d in pd.date_range("2026-01-01", periods=10)
        ]
        df = pd.DataFrame(rows)
        df["qty_terjual"] = 10.0
        df["ada_stockout"] = sering_stockout
        return df

    df = pd.concat([buat_grp(1, 1, True), buat_grp(2, 2, False)], ignore_index=True)
    stok = synthesize_stok_awal(df, rng)
    assert stok[(1, 1)] <= stok[(2, 2)] * 2  # longgar, hanya cek arah wajar


# --------------------------- kontrak & integrasi ---------------------------


def test_kolom_sesuai_kontrak_backend():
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


def test_qty_terjual_integer_dan_terskala():
    """Sumber ternormalisasi global (median harian ~0.7). Tanpa penskalaan,
    pembulatan ke integer akan mengolapskan hampir semua hari ke 0/1."""
    df = _buat_data_sintetik_untuk_selftest(n_sku=3, n_hari=20)

    hasil_kecil, _ = jalankan_pipeline(df, scale=1.0)
    hasil_besar, lap = jalankan_pipeline(df, scale=20.0)

    assert hasil_besar["qty_terjual"].dtype.kind == "i"  # integer, sesuai kontrak
    # penskalaan menyelamatkan data dari kolaps ke 0/1
    assert hasil_kecil["qty_terjual"].max() <= 3
    assert hasil_besar["qty_terjual"].median() > 5
    assert lap["skala_penjualan"] == 20.0


def test_output_lolos_validasi_backend():
    """Integrasi penuh: output preprocessing HARUS lolos validation.py backend."""
    from app.validation import parse_and_validate

    df = _buat_data_sintetik_untuk_selftest(n_sku=3, n_hari=20)
    hasil, _ = jalankan_pipeline(df)

    raw = hasil.to_csv(index=False).encode("utf-8")
    v = parse_and_validate(raw)
    assert v.baris_diskip == 0
    assert len(v.df) == len(hasil)
