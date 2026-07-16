"""Unit test rule engine (PLAN BE6): 3 cabang aturan + kasus batas PRD §7.5."""

from app.forecasting import ForecastResult
from app.rule_engine import buat_rekomendasi, rekomendasi_data_belum_cukup
from app.schemas import Aksi


def fc(daily_mean: float, sigma: float = 0.0, horizon: int = 7) -> ForecastResult:
    return ForecastResult(
        daily_mean=daily_mean,
        total=daily_mean * horizon,
        sigma_horizon=sigma,
        horizon=horizon,
    )


def test_tambah_order_saat_understock():
    # F_eff = 70, B = 0, stok 40 -> tambah 30
    r = buat_rekomendasi("S1", "Susu", stok=40, shelf_life=None, fc=fc(10))
    assert r.aksi == Aksi.TAMBAH_ORDER
    assert r.jumlah_unit == 30


def test_kurangi_order_saat_overstock():
    # F_eff = 70, B = 0, stok 100 -> kurangi 30
    r = buat_rekomendasi("S1", "Roti", stok=100, shelf_life=30, fc=fc(10))
    assert r.aksi == Aksi.KURANGI_ORDER
    assert r.jumlah_unit == 30


def test_stok_aman_dalam_toleransi_buffer():
    # F_eff = 70, sigma 5 -> B = 6.4; stok 72 dalam [63.6, 76.4] -> aman
    r = buat_rekomendasi("S1", "Sabun", stok=72, shelf_life=None, fc=fc(10, sigma=5))
    assert r.aksi == Aksi.STOK_AMAN
    assert r.jumlah_unit is None


def test_shelf_life_pendek_memotong_horizon_permintaan():
    # daily 10, H=7, tapi L=3 -> F_eff = 30; stok 60 -> kurangi 30 + pesan kadaluarsa
    r = buat_rekomendasi("S1", "Roti", stok=60, shelf_life=3, fc=fc(10))
    assert r.aksi == Aksi.KURANGI_ORDER
    assert r.jumlah_unit == 30
    assert "kadaluarsa" in r.alasan


def test_kasus_batas_stok_nol():
    # stok 0, F_eff = 70 -> tambah 70
    r = buat_rekomendasi("S1", "Susu", stok=0, shelf_life=None, fc=fc(10))
    assert r.aksi == Aksi.TAMBAH_ORDER
    assert r.jumlah_unit == 70


def test_kasus_batas_shelf_life_nol():
    # L=0 -> F_eff = 0: semua stok berlebih -> kurangi seluruh stok
    r = buat_rekomendasi("S1", "Roti", stok=20, shelf_life=0, fc=fc(10))
    assert r.aksi == Aksi.KURANGI_ORDER
    assert r.jumlah_unit == 20


def test_kasus_batas_shelf_life_nol_stok_nol_aman():
    r = buat_rekomendasi("S1", "Roti", stok=0, shelf_life=0, fc=fc(10))
    assert r.aksi == Aksi.STOK_AMAN


def test_non_perishable_tanpa_shelf_life():
    r = buat_rekomendasi("S1", "Sabun", stok=70, shelf_life=None, fc=fc(10))
    assert r.aksi == Aksi.STOK_AMAN
    assert r.sisa_umur_simpan_hari is None


def test_data_belum_cukup():
    r = rekomendasi_data_belum_cukup("S1", "Baru", stok=5, shelf_life=None, hari_tersedia=3)
    assert r.aksi == Aksi.DATA_BELUM_CUKUP
    assert r.forecast_permintaan is None
    assert r.jumlah_unit is None
