"""Kontrak response API — dibekukan di M1 (PLAN.md BE3).

Perubahan skema setelah M1 harus disepakati semua track (ML/BE/FE),
karena ML dan FE bekerja paralel di atas kontrak ini.
"""

from enum import Enum

from pydantic import BaseModel


class Aksi(str, Enum):
    TAMBAH_ORDER = "tambah_order"
    KURANGI_ORDER = "kurangi_order"
    STOK_AMAN = "stok_aman"
    DATA_BELUM_CUKUP = "data_belum_cukup"


class Rekomendasi(BaseModel):
    sku_id: str
    nama_produk: str
    aksi: Aksi
    # None saat aksi == DATA_BELUM_CUKUP (tidak ada forecast yang layak)
    forecast_permintaan: int | None = None
    horizon_hari: int
    stok_saat_ini: int
    sisa_umur_simpan_hari: int | None = None  # None = non-perishable
    jumlah_unit: int | None = None  # unit tambah/kurangi; None utk stok_aman
    alasan: str


class Ringkasan(BaseModel):
    total_sku: int
    sku_data_belum_cukup: int
    baris_diskip: int
    catatan: list[str] = []


class RecommendationResponse(BaseModel):
    ringkasan: Ringkasan
    rekomendasi: list[Rekomendasi]


class ErrorResponse(BaseModel):
    """Semua error input mengembalikan pesan yang bisa dibaca user awam (PRD §7.4)."""

    detail: str
