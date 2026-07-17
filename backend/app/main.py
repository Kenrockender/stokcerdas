"""StokCerdas API — endpoint sinkron tunggal (PRD §7.2).

Alur: CSV (upload atau dataset demo) -> validasi (validation.py)
-> forecast per SKU (forecasting.py, backend dipilih via MODEL_BACKEND)
-> rule engine deterministik (rule_engine.py) -> JSON rekomendasi.
"""

import pandas as pd
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware

from . import config
from .forecasting import get_forecaster, to_daily_series
from .rule_engine import buat_rekomendasi, rekomendasi_data_belum_cukup
from .schemas import RecommendationResponse, Rekomendasi, Ringkasan
from .validation import parse_and_validate

app = FastAPI(
    title="StokCerdas API",
    description=(
        "Rekomendasi pengadaan stok berbasis forecasting AI untuk UMKM retail. "
        "Satu endpoint sinkron: upload CSV riwayat penjualan → rekomendasi per SKU."
    ),
    version="0.2.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

# Model di-load sekali saat startup, bobot statis selama runtime (batasan MVP)
forecaster = get_forecaster()


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "model_backend": config.MODEL_BACKEND}


@app.get("/api/demo-datasets")
def list_demo_datasets() -> dict:
    """Dataset demo bawaan — fallback bila user/juri tidak punya file (PRD §6).

    Tiap entri membawa `label` yang menyatakan asal-usulnya (data nyata vs
    ilustrasi) supaya UI bisa menampilkannya tanpa menebak dari nama file.
    """
    datasets = []
    for p in sorted(config.DEMO_DIR.glob("*.csv")):
        info = config.DEMO_DATASET_INFO.get(p.name, {})
        datasets.append({"file": p.name, "label": info.get("label", p.stem)})
    return {"datasets": datasets}


def _baca_demo(nama: str) -> bytes:
    # Hanya nama file yang memang ada di folder demo (tanpa path) yang diterima
    valid = {p.name: p for p in config.DEMO_DIR.glob("*.csv")}
    if nama not in valid:
        raise HTTPException(
            status_code=400,
            detail=f"Dataset demo '{nama}' tidak ditemukan. "
            f"Pilihan: {', '.join(valid) or '(kosong)'}.",
        )
    return valid[nama].read_bytes()


@app.post(
    "/api/recommendations",
    response_model=RecommendationResponse,
    responses={400: {"description": "Input tidak valid (pesan menjelaskan masalahnya)"}},
)
async def create_recommendations(
    file: UploadFile | None = File(None, description="CSV riwayat penjualan"),
    demo_dataset: str | None = Form(None, description="Nama file dari /api/demo-datasets"),
) -> RecommendationResponse:
    if file is None and demo_dataset is None:
        raise HTTPException(
            status_code=400,
            detail="Upload file CSV atau pilih salah satu dataset demo.",
        )

    raw = _baca_demo(demo_dataset) if demo_dataset else await file.read()

    # Inference + rule engine adalah kerja CPU berat (detik, bukan milidetik).
    # Menjalankannya langsung di dalam `async def` akan MEMBEKUKAN event loop
    # sampai selesai — server berhenti melayani request lain, termasuk health
    # check. Dilempar ke threadpool supaya loop tetap hidup.
    return await run_in_threadpool(_proses, raw, demo_dataset)


def _proses(raw: bytes, demo_dataset: str | None) -> RecommendationResponse:
    v = parse_and_validate(raw)

    # Dikumpulkan dulu, baru diramal sekali jalan: model neural jauh lebih
    # cepat saat di-batch (lihat BATCH_SIZE di chronos_forecaster.py).
    rekomendasi: list[Rekomendasi] = []
    n_belum_cukup = 0
    antre: list[tuple[str, str, int, int | None]] = []
    deret = []

    for sku_id, grp in v.df.groupby("sku_id", sort=False):
        nama = str(grp["nama_produk"].iloc[-1])
        stok = int(grp["stok_saat_ini"].iloc[-1])
        shelf_raw = (
            grp["sisa_umur_simpan_hari"].iloc[-1]
            if "sisa_umur_simpan_hari" in grp.columns
            else None
        )
        shelf = int(shelf_raw) if pd.notna(shelf_raw) else None

        hari_tersedia = int(grp["tanggal"].nunique())
        if hari_tersedia < config.MIN_HISTORY_DAYS:
            n_belum_cukup += 1
            rekomendasi.append(
                rekomendasi_data_belum_cukup(
                    str(sku_id), nama, stok, shelf, hari_tersedia
                )
            )
            continue

        antre.append((str(sku_id), nama, stok, shelf))
        deret.append(to_daily_series(grp))

    if deret:
        forecasts = forecaster.forecast_batch(deret, config.FORECAST_HORIZON_DAYS)
        for (sku_id, nama, stok, shelf), fc in zip(antre, forecasts):
            rekomendasi.append(buat_rekomendasi(sku_id, nama, stok, shelf, fc))

    catatan = list(v.catatan)
    if demo_dataset:
        info = config.DEMO_DATASET_INFO.get(demo_dataset)
        if info:
            catatan.insert(0, info["catatan"])
    # Pengguna berhak tahu forecast-nya dari mana — jangan sampai hasil moving
    # average disangka hasil AI, atau sebaliknya.
    if config.MODEL_BACKEND == "naive":
        catatan.append(
            "Forecast memakai baseline naive (moving average), bukan model AI — "
            "jalankan dengan MODEL_BACKEND=chronos untuk memakai model fine-tuned."
        )
    else:
        catatan.append(
            "Forecast memakai Chronos-T5-mini yang di-fine-tune di atas data "
            "FreshRetailNet-50K."
        )

    return RecommendationResponse(
        ringkasan=Ringkasan(
            total_sku=len(rekomendasi),
            sku_data_belum_cukup=n_belum_cukup,
            baris_diskip=v.baris_diskip,
            catatan=catatan,
        ),
        rekomendasi=rekomendasi,
    )
