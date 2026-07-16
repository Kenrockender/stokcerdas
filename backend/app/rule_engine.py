"""Rule engine deterministik (PLAN BE5) — formula PRD §10.

Business logic murni, terpisah tegas dari model AI supaya mudah diaudit:
  - F_eff  = permintaan efektif = daily_mean x min(H, L)
             (untuk perishable, permintaan yang relevan hanya yang bisa
             terjual sebelum kadaluarsa; non-perishable: L' = H)
  - B      = z x sigma_horizon (safety stock, service level ~90%)
  - Tambah : S < F_eff - B  -> X = ceil(F_eff - S + B)
  - Kurangi: S > F_eff + B  -> X = ceil(S - F_eff - B)
  - Aman   : |S - F_eff| <= B
"""

import math

from . import config
from .forecasting import ForecastResult
from .schemas import Aksi, Rekomendasi


def buat_rekomendasi(
    sku_id: str,
    nama_produk: str,
    stok: int,
    shelf_life: int | None,
    fc: ForecastResult,
) -> Rekomendasi:
    horizon_efektif = fc.horizon if shelf_life is None else min(fc.horizon, shelf_life)
    f_eff = fc.daily_mean * horizon_efektif
    buffer = config.SERVICE_LEVEL_Z * fc.sigma_horizon

    forecast_bulat = round(fc.total)
    perishable_ketat = shelf_life is not None and shelf_life < fc.horizon

    if stok < f_eff - buffer:
        jumlah = max(1, math.ceil(f_eff - stok + buffer))
        alasan = (
            f"Tambah order {jumlah} unit — stok saat ini ({stok}) di bawah "
            f"proyeksi permintaan {horizon_efektif} hari ({round(f_eff)} unit) "
            f"plus stok pengaman ({math.ceil(buffer)} unit)."
        )
        if perishable_ketat:
            alasan += (
                f" Order dibatasi ke kebutuhan {horizon_efektif} hari karena "
                f"sisa umur simpan hanya {shelf_life} hari."
            )
        aksi, jumlah_unit = Aksi.TAMBAH_ORDER, jumlah
    elif stok > f_eff + buffer:
        jumlah = max(1, math.ceil(stok - f_eff - buffer))
        alasan = (
            f"Kurangi order {jumlah} unit — stok saat ini ({stok}) melebihi "
            f"proyeksi permintaan {horizon_efektif} hari ({round(f_eff)} unit) "
            f"plus stok pengaman ({math.ceil(buffer)} unit)."
        )
        if perishable_ketat:
            alasan += (
                f" Sisa umur simpan {shelf_life} hari — kelebihan stok berisiko "
                f"kadaluarsa sebelum terjual."
            )
        aksi, jumlah_unit = Aksi.KURANGI_ORDER, jumlah
    else:
        alasan = (
            f"Stok saat ini ({stok}) sudah sesuai proyeksi permintaan "
            f"{horizon_efektif} hari ({round(f_eff)} unit, toleransi "
            f"±{math.ceil(buffer)} unit) — tidak perlu perubahan order."
        )
        aksi, jumlah_unit = Aksi.STOK_AMAN, None

    return Rekomendasi(
        sku_id=sku_id,
        nama_produk=nama_produk,
        aksi=aksi,
        forecast_permintaan=forecast_bulat,
        horizon_hari=fc.horizon,
        stok_saat_ini=stok,
        sisa_umur_simpan_hari=shelf_life,
        jumlah_unit=jumlah_unit,
        alasan=alasan,
    )


def rekomendasi_data_belum_cukup(
    sku_id: str,
    nama_produk: str,
    stok: int,
    shelf_life: int | None,
    hari_tersedia: int,
) -> Rekomendasi:
    return Rekomendasi(
        sku_id=sku_id,
        nama_produk=nama_produk,
        aksi=Aksi.DATA_BELUM_CUKUP,
        forecast_permintaan=None,
        horizon_hari=config.FORECAST_HORIZON_DAYS,
        stok_saat_ini=stok,
        sisa_umur_simpan_hari=shelf_life,
        jumlah_unit=None,
        alasan=(
            f"Riwayat penjualan baru {hari_tersedia} hari (minimal "
            f"{config.MIN_HISTORY_DAYS} hari) — belum cukup untuk forecast "
            f"yang layak. Gunakan estimasi manual dulu."
        ),
    )
