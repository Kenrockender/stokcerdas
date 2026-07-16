"""StokCerdas API — skeleton (PLAN.md BE2).

Status scaffold: endpoint menerima CSV, memvalidasi kolom wajib secara minimal,
dan mengembalikan rekomendasi PLACEHOLDER dengan logika naive sederhana.

TODO (fase berikutnya, lihat PLAN.md):
- BE4: validasi CSV lengkap sesuai PRD §7.4 (batas ukuran/SKU, format tanggal,
  riwayat minimum, pelaporan baris di-skip) → modul terpisah `validation.py`
- BE5: rule engine sesuai formula PRD §10 → modul terpisah `rule_engine.py`
- BE8: modul inference yang me-load checkpoint fine-tuned → `inference.py`
"""

import io

import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .schemas import (
    Aksi,
    RecommendationResponse,
    Rekomendasi,
    Ringkasan,
)

app = FastAPI(
    title="StokCerdas API",
    description=(
        "Rekomendasi pengadaan stok berbasis forecasting AI untuk UMKM retail. "
        "Satu endpoint sinkron: upload CSV riwayat penjualan → rekomendasi per SKU."
    ),
    version="0.1.0",
)

# FE dev server & container FE memanggil BE lintas origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.post(
    "/api/recommendations",
    response_model=RecommendationResponse,
    responses={400: {"description": "Input CSV tidak valid (pesan menjelaskan masalahnya)"}},
)
async def create_recommendations(
    file: UploadFile = File(..., description="CSV riwayat penjualan (lihat contoh di data/demo/)"),
) -> RecommendationResponse:
    raw = await file.read()

    if len(raw) > config.MAX_FILE_SIZE_MB * 1024 * 1024:
        raise HTTPException(
            status_code=400,
            detail=f"Ukuran file melebihi batas {config.MAX_FILE_SIZE_MB} MB.",
        )

    try:
        df = pd.read_csv(io.BytesIO(raw))
    except Exception:
        raise HTTPException(
            status_code=400,
            detail="File tidak bisa dibaca sebagai CSV. Pastikan format CSV dengan delimiter koma dan encoding UTF-8.",
        )

    missing = [c for c in config.REQUIRED_COLUMNS if c not in df.columns]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Kolom wajib tidak ditemukan: {', '.join(missing)}. "
                f"Kolom yang dibutuhkan: {', '.join(config.REQUIRED_COLUMNS)}."
            ),
        )

    n_sku = df["sku_id"].nunique()
    if n_sku > config.MAX_SKU:
        raise HTTPException(
            status_code=400,
            detail=f"Jumlah SKU ({n_sku}) melebihi batas {config.MAX_SKU} SKU per file.",
        )

    # ------------------------------------------------------------------
    # PLACEHOLDER — logika naive sementara agar alur E2E bisa diuji.
    # Akan diganti: inference model fine-tuned (BE8) + rule engine (BE5).
    # ------------------------------------------------------------------
    rekomendasi: list[Rekomendasi] = []
    n_belum_cukup = 0

    for sku_id, grp in df.groupby("sku_id", sort=False):
        nama = str(grp["nama_produk"].iloc[-1])
        stok = int(grp["stok_saat_ini"].iloc[-1])
        shelf_life = None
        if "sisa_umur_simpan_hari" in grp.columns and pd.notna(
            grp["sisa_umur_simpan_hari"].iloc[-1]
        ):
            shelf_life = int(grp["sisa_umur_simpan_hari"].iloc[-1])

        if grp["tanggal"].nunique() < config.MIN_HISTORY_DAYS:
            n_belum_cukup += 1
            rekomendasi.append(
                Rekomendasi(
                    sku_id=str(sku_id),
                    nama_produk=nama,
                    aksi=Aksi.DATA_BELUM_CUKUP,
                    horizon_hari=config.FORECAST_HORIZON_DAYS,
                    stok_saat_ini=stok,
                    sisa_umur_simpan_hari=shelf_life,
                    alasan=(
                        f"Riwayat penjualan kurang dari {config.MIN_HISTORY_DAYS} hari — "
                        "belum cukup untuk forecast, gunakan estimasi manual dulu."
                    ),
                )
            )
            continue

        # forecast naive: rata-rata penjualan harian x horizon
        forecast = round(float(grp["qty_terjual"].mean()) * config.FORECAST_HORIZON_DAYS)
        selisih = forecast - stok

        if selisih > 0:
            aksi, jumlah = Aksi.TAMBAH_ORDER, selisih
            alasan = (
                f"Proyeksi permintaan {config.FORECAST_HORIZON_DAYS} hari ({forecast} unit) "
                f"melebihi stok saat ini ({stok} unit)."
            )
        elif selisih < 0:
            aksi, jumlah = Aksi.KURANGI_ORDER, -selisih
            alasan = (
                f"Stok saat ini ({stok} unit) melebihi proyeksi permintaan "
                f"{config.FORECAST_HORIZON_DAYS} hari ({forecast} unit)."
            )
            if shelf_life is not None and shelf_life <= config.FORECAST_HORIZON_DAYS:
                alasan += f" Sisa umur simpan {shelf_life} hari — risiko kadaluarsa."
        else:
            aksi, jumlah = Aksi.STOK_AMAN, None
            alasan = "Stok saat ini sudah sesuai proyeksi permintaan."

        rekomendasi.append(
            Rekomendasi(
                sku_id=str(sku_id),
                nama_produk=nama,
                aksi=aksi,
                forecast_permintaan=forecast,
                horizon_hari=config.FORECAST_HORIZON_DAYS,
                stok_saat_ini=stok,
                sisa_umur_simpan_hari=shelf_life,
                jumlah_unit=jumlah,
                alasan=alasan,
            )
        )

    return RecommendationResponse(
        ringkasan=Ringkasan(
            total_sku=n_sku,
            sku_data_belum_cukup=n_belum_cukup,
            baris_diskip=0,
            catatan=["Hasil dari logika placeholder (baseline naive) — model fine-tuned menyusul."],
        ),
        rekomendasi=rekomendasi,
    )
