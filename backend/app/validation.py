"""Validasi & pembersihan CSV input sesuai kontrak PRD §7.4 (PLAN BE4).

Prinsip: kesalahan struktural (kolom hilang, tanggal salah format, file
kebesaran) menolak file dengan pesan yang menyebut masalahnya; kesalahan
per-baris (duplikat, nilai negatif/non-angka) men-skip baris dan
melaporkannya di ringkasan — tidak pernah error 500 untuk input jelek.
"""

import io
from dataclasses import dataclass, field

import pandas as pd
from fastapi import HTTPException

from . import config


@dataclass
class ValidatedInput:
    """Data bersih siap diproses: terurut per sku_id + tanggal."""

    df: pd.DataFrame
    baris_diskip: int = 0
    catatan: list[str] = field(default_factory=list)


def _reject(pesan: str) -> HTTPException:
    return HTTPException(status_code=400, detail=pesan)


def _baris_excel(index: pd.Index, maks: int = 5) -> str:
    """Nomor baris seperti di editor spreadsheet (header = baris 1)."""
    nomor = [str(i + 2) for i in list(index)[:maks]]
    suffix = ", ..." if len(index) > maks else ""
    return ", ".join(nomor) + suffix


def parse_and_validate(raw: bytes) -> ValidatedInput:
    if len(raw) > config.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise _reject(f"Ukuran file melebihi batas {config.MAX_FILE_SIZE_MB} MB.")
    if len(raw) == 0:
        raise _reject("File kosong.")

    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception:
        raise _reject(
            "File tidak bisa dibaca sebagai CSV. Pastikan format CSV dengan "
            "delimiter koma dan encoding UTF-8."
        )

    missing = [c for c in config.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise _reject(
            f"Kolom wajib tidak ditemukan: {', '.join(missing)}. "
            f"Kolom yang dibutuhkan: {', '.join(config.REQUIRED_COLUMNS)}."
        )

    if df.empty:
        raise _reject("File tidak berisi data (hanya header).")

    # Tanggal salah format = kesalahan struktural -> tolak file (PRD §7.4)
    tanggal = pd.to_datetime(
        df["tanggal"].astype(str).str.strip(),
        format=config.DATE_FORMAT,
        errors="coerce",
    )
    salah_tanggal = df.index[tanggal.isna()]
    if len(salah_tanggal) > 0:
        raise _reject(
            f"Format tanggal salah di baris {_baris_excel(salah_tanggal)}. "
            f"Gunakan format YYYY-MM-DD (contoh: 2026-07-16)."
        )
    df = df.assign(tanggal=tanggal)

    catatan: list[str] = []
    baris_diskip = 0

    # Nilai non-angka / negatif -> skip baris + laporkan
    for col in ("qty_terjual", "stok_saat_ini"):
        df[col] = pd.to_numeric(df[col], errors="coerce")
    invalid = (
        df["qty_terjual"].isna()
        | df["stok_saat_ini"].isna()
        | (df["qty_terjual"] < 0)
        | (df["stok_saat_ini"] < 0)
    )
    if invalid.any():
        n = int(invalid.sum())
        baris_diskip += n
        catatan.append(
            f"{n} baris di-skip karena qty_terjual/stok_saat_ini kosong, "
            f"bukan angka, atau negatif (baris {_baris_excel(df.index[invalid])})."
        )
        df = df[~invalid]

    # Duplikat (sku_id + tanggal) -> pertahankan baris terakhir + laporkan
    dup = df.duplicated(subset=["sku_id", "tanggal"], keep="last")
    if dup.any():
        n = int(dup.sum())
        baris_diskip += n
        catatan.append(
            f"{n} baris duplikat (sku_id + tanggal sama) di-skip; "
            f"baris terakhir yang dipakai."
        )
        df = df[~dup]

    if df.empty:
        raise _reject("Tidak ada baris valid yang tersisa setelah pembersihan data.")

    # Shelf life opsional: non-angka/negatif dianggap kosong (non-perishable)
    if "sisa_umur_simpan_hari" in df.columns:
        shelf = pd.to_numeric(df["sisa_umur_simpan_hari"], errors="coerce")
        rusak = shelf.notna() & (shelf < 0)
        if rusak.any():
            catatan.append(
                f"{int(rusak.sum())} nilai sisa_umur_simpan_hari negatif "
                f"diabaikan (dianggap non-perishable)."
            )
            shelf[rusak] = pd.NA
        df = df.assign(sisa_umur_simpan_hari=shelf)

    n_sku = df["sku_id"].nunique()
    if n_sku > config.MAX_SKU:
        raise _reject(
            f"Jumlah SKU ({n_sku}) melebihi batas {config.MAX_SKU} SKU per file."
        )

    df = df.sort_values(["sku_id", "tanggal"]).reset_index(drop=True)
    return ValidatedInput(df=df, baris_diskip=baris_diskip, catatan=catatan)
