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
# "naive" (baseline) | "chronos" (model fine-tuned). Default sengaja "naive"
# supaya dev bisa menjalankan backend tanpa torch; image Docker menyetel
# MODEL_BACKEND=chronos (lihat docker-compose.yml) sehingga alur juri memakai
# model sungguhan.
MODEL_BACKEND = os.getenv("MODEL_BACKEND", "naive")

# Sumber bobot Chronos, dicoba berurutan:
#   1. CHECKPOINT_DIR bila berisi checkpoint  -> dipakai apa adanya (offline)
#   2. CHRONOS_MODEL_ID (repo Model di HuggingFace Hub) -> diunduh
# Dockerfile mengunduh checkpoint SAAT BUILD ke CHECKPOINT_DIR, sehingga
# `docker compose up` tetap jalan walau juri offline atau HF sedang down.
CHECKPOINT_DIR = Path(os.getenv("CHECKPOINT_DIR", "model/checkpoints/chronos-finetuned"))
CHRONOS_MODEL_ID = os.getenv("CHRONOS_MODEL_ID", "")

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

# Label & asal-usul tiap dataset demo. Ditampilkan apa adanya di UI supaya
# pengguna/juri tahu mana data nyata dan mana yang cuma ilustrasi — jangan
# sampai angka buatan disangka hasil pengukuran sungguhan.
DEMO_DATASET_INFO: dict[str, dict[str, str]] = {
    "demo_toko_kelontong.csv": {
        "label": "Contoh Toko Kelontong (ilustrasi)",
        "catatan": (
            "Dataset ilustrasi: angka penjualan dan nama produk dibuat-buat "
            "untuk contoh alur, bukan data nyata."
        ),
    },
    "demo_freshretail_asli.csv": {
        "label": "Data Nyata FreshRetailNet (12 SKU)",
        "catatan": (
            "Data nyata: subset FreshRetailNet-50K (Dingdong-Inc, CC BY 4.0) "
            "setelah koreksi censored demand. Nama produk berupa ID kategori "
            "karena dataset sumber tidak menyediakan nama; stok & umur simpan "
            "disintesis dari pola stockout historis."
        ),
    },
}
