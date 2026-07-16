"""Parameter statis rule engine & batasan input (PRD §7.4, §10).

Semua parameter didefinisikan di satu tempat supaya mudah diaudit
(batasan MVP: parameter statis saat demonstrasi).
"""

# Horizon forecast (hari) — PRD §10
FORECAST_HORIZON_DAYS = 7

# Faktor service level untuk safety stock: z = 1.28 ~ service level 90% — PRD §10
SERVICE_LEVEL_Z = 1.28

# Batasan input CSV — PRD §7.4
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
