"""Parameter statis rule engine & batasan input (PRD §7.4, §10).

Semua parameter didefinisikan di satu tempat supaya mudah diaudit
(batasan MVP: parameter statis saat demonstrasi).
"""

import os
from pathlib import Path

# --- Rule engine (PRD §10) ---
# Horizon forecast (hari)
FORECAST_HORIZON_DAYS = 7
# Faktor service level untuk safety stock: z = 1.28 ~ service level 90%
SERVICE_LEVEL_Z = 1.28

# --- Forecaster ---
# "naive" (baseline) | "chronos" (checkpoint fine-tuned, BE9)
MODEL_BACKEND = os.getenv("MODEL_BACKEND", "naive")
CHECKPOINT_DIR = Path(os.getenv("CHECKPOINT_DIR", "model/checkpoints"))
# Jendela moving average untuk baseline naive
NAIVE_MA_WINDOW_DAYS = 7

# --- Batasan input CSV (PRD §7.4) ---
MAX_SKU = 200
MAX_FILE_SIZE_MB = 5
MIN_HISTORY_DAYS = 14

REQUIRED_COLUMNS = [
    "sku_id",
    "nama_produk",
    "tanggal",
    "qty_terjual",
    "stok_saat_ini",
]
OPTIONAL_COLUMNS = ["sisa_umur_simpan_hari"]

DATE_FORMAT = "%Y-%m-%d"

# --- Dataset demo ---
# Container: workdir /app, mount ./data/demo -> /app/data/demo
# Dev lokal: cwd = backend/, data ada di ../data/demo
_DEMO_CANDIDATES = [Path("data/demo"), Path("../data/demo")]
DEMO_DIR = next((p for p in _DEMO_CANDIDATES if p.is_dir()), _DEMO_CANDIDATES[0])
