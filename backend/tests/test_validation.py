"""Unit test validasi CSV (PLAN BE4) — skenario PRD §7.4."""

import pytest
from fastapi import HTTPException

from app import config
from app.validation import parse_and_validate

HEADER = "sku_id,nama_produk,tanggal,qty_terjual,stok_saat_ini,sisa_umur_simpan_hari"


def csv_bytes(*rows: str) -> bytes:
    return ("\n".join([HEADER, *rows])).encode("utf-8")


def test_file_valid_lolos():
    v = parse_and_validate(csv_bytes(
        "A,Roti,2026-07-01,5,20,4",
        "A,Roti,2026-07-02,6,20,4",
    ))
    assert len(v.df) == 2
    assert v.baris_diskip == 0


def test_kolom_wajib_hilang_ditolak_dengan_nama_kolom():
    raw = "sku_id,tanggal\nA,2026-07-01".encode()
    with pytest.raises(HTTPException) as e:
        parse_and_validate(raw)
    assert e.value.status_code == 400
    assert "nama_produk" in e.value.detail


def test_format_tanggal_salah_ditolak_dengan_nomor_baris():
    with pytest.raises(HTTPException) as e:
        parse_and_validate(csv_bytes("A,Roti,01/07/2026,5,20,4"))
    assert e.value.status_code == 400
    assert "YYYY-MM-DD" in e.value.detail
    assert "baris 2" in e.value.detail


def test_nilai_negatif_diskip_dan_dilaporkan():
    v = parse_and_validate(csv_bytes(
        "A,Roti,2026-07-01,-5,20,4",
        "A,Roti,2026-07-02,6,20,4",
    ))
    assert v.baris_diskip == 1
    assert len(v.df) == 1
    assert any("negatif" in c for c in v.catatan)


def test_duplikat_pakai_baris_terakhir():
    v = parse_and_validate(csv_bytes(
        "A,Roti,2026-07-01,5,20,4",
        "A,Roti,2026-07-01,9,20,4",
    ))
    assert v.baris_diskip == 1
    assert len(v.df) == 1
    assert v.df["qty_terjual"].iloc[0] == 9


def test_file_kosong_ditolak():
    with pytest.raises(HTTPException):
        parse_and_validate(b"")


def test_bukan_csv_ditolak():
    with pytest.raises(HTTPException):
        parse_and_validate(b"\x00\x01\x02binarysampah")


def test_melebihi_batas_sku_ditolak():
    rows = [f"S{i},P{i},2026-07-01,1,1," for i in range(config.MAX_SKU + 1)]
    with pytest.raises(HTTPException) as e:
        parse_and_validate(csv_bytes(*rows))
    assert str(config.MAX_SKU) in e.value.detail


def test_melebihi_batas_ukuran_ditolak():
    raw = b"x" * (config.MAX_FILE_SIZE_MB * 1024 * 1024 + 1)
    with pytest.raises(HTTPException) as e:
        parse_and_validate(raw)
    assert "MB" in e.value.detail


def test_shelf_life_kosong_jadi_non_perishable():
    v = parse_and_validate(csv_bytes("A,Sabun,2026-07-01,5,20,"))
    assert v.df["sisa_umur_simpan_hari"].isna().all()
