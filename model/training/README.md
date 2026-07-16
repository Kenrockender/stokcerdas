# Model Training (offline)

Fine-tuning dijalankan **di luar** runtime Docker (PRD §9, tech-stack §4). Checkpoint hasilnya disimpan ke `../checkpoints/` dan di-mount ke container backend (aktifkan dengan env `MODEL_BACKEND=chronos`, lihat PLAN BE9).

## Isi folder

| File | Fungsi | Status |
|---|---|---|
| `metrics.py` | MASE / WAPE / MAE / RMSE (PRD §12) | siap dipakai |
| `baseline_eval.py` | Evaluasi baseline naive (ma7, snaive7) dengan time-based split — angka pembanding wajib untuk model fine-tuned | siap dipakai |
| `download_freshretailnet.py` | Download subset FreshRetailNet-50K (butuh `pip install datasets pyarrow`) | siap dipakai |
| `preprocessing.py` | Censored demand correction (ML5) + sintesis stok/shelf-life (ML6) + ekspor ke kontrak CSV backend | siap dipakai — **teruji di data sintetik, belum pernah dijalankan di data asli** (lihat catatan di bawah) |
| `tests/test_preprocessing.py` | 9 test (encoding detection, koreksi censoring, tiering shelf-life, integrasi dengan `validation.py` backend) | lolos semua |
| `01_eda.ipynb` | EDA dataset (PLAN ML1) | belum |
| Script fine-tuning Chronos (PLAN ML7) | | belum |

## ⚠️ Skema dataset — koreksi dari asumsi awal PRD

Diverifikasi langsung dari [dataset card HuggingFace](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) + [paper (arXiv:2505.16319)](https://arxiv.org/abs/2505.16319) pada 16 Juli 2026 — **dataset sudah berlevel harian**, bukan hourly mentah:

```
city_id, store_id, management_group_id,
first_category_id, second_category_id, third_category_id, product_id,
dt (YYYY-MM-DD), sale_amount, hours_sale (array[24]),
stock_hour6_22_cnt, hours_stock_status (array[24] biner),
discount, holiday_flag, activity_flag, precpt, avg_temperature, avg_humidity, avg_wind_level
```

Tidak ada nama produk/kategori tekstual — hanya ID numerik. `preprocessing.py` mengatasi ini dengan:
- **Encoding stockout dideteksi otomatis** (`infer_stock_status_encoding`) — asumsi arah bit tidak di-hardcode, dihitung dari mayoritas nilai di data (`ada`/toko mayoritas waktu berstok).
- **Shelf-life disintesis dari skor perishability** (volatilitas penjualan + frekuensi stockout per kategori), bukan dari nama kategori (memang tidak tersedia).
- Semua asumsi/threshold numerik ada di kepala file `preprocessing.py` dengan komentar alasannya — **kalibrasi ulang setelah tim melihat distribusi data asli** (terutama `DAYS_OF_COVER_RANGE_*`, yang belum dicocokkan presisi ke dataset Kaggle inventory karena butuh Kaggle API).

## Alur kerja

```bash
pip install -r ../../backend/requirements-dev.txt datasets pyarrow

# 0. Verifikasi logika preprocessing tanpa dataset asli (data sintetik berskema sama)
python preprocessing.py --self-test
python -m pytest tests -q

# 1. Ambil subset dataset asli
python download_freshretailnet.py --max-stores 20

# 2. (ML5-ML6) jalankan preprocessing sungguhan
python preprocessing.py ../data_work/freshretailnet_subset_20toko.parquet --out ../../data/preprocessed_full.csv

# 3. Ukur baseline (angka ini masuk proposal)
python baseline_eval.py ../../data/preprocessed_full.csv

# 4. (ML7) fine-tune Chronos, evaluasi dengan metrik yang sama,
#    simpan checkpoint ke ../checkpoints/
```

Kriteria sukses fine-tuning (PRD §9): **MASE < 1** dan **WAPE ≥ 10% lebih baik** dari baseline terbaik, pada validasi time-based split yang sama.
