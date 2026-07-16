# Model Training (offline)

Fine-tuning dijalankan **di luar** runtime Docker (PRD §9, tech-stack §4). Checkpoint hasilnya disimpan ke `../checkpoints/` dan di-mount ke container backend (aktifkan dengan env `MODEL_BACKEND=chronos`, lihat PLAN BE9).

## Isi folder

| File | Fungsi | Status |
|---|---|---|
| `metrics.py` | MASE / WAPE / MAE / RMSE (PRD §12) | siap dipakai |
| `baseline_eval.py` | Evaluasi baseline naive (ma7, snaive7) dengan time-based split — angka pembanding wajib untuk model fine-tuned | siap dipakai |
| `download_freshretailnet.py` | Download subset FreshRetailNet-50K (butuh `pip install datasets pyarrow`) | siap dipakai |
| `01_eda.ipynb` | EDA dataset (PLAN ML1) | belum |
| Script preprocessing + sintesis stok/shelf-life (PLAN ML5–ML6) | | belum |
| Script fine-tuning Chronos (PLAN ML7) | | belum |

## Alur kerja

```bash
pip install -r ../../backend/requirements.txt datasets pyarrow

# 1. Ambil subset dataset
python download_freshretailnet.py --max-stores 20

# 2. (ML5-ML6) preprocessing: agregasi harian, koreksi censored demand,
#    sintesis stok & shelf-life -> CSV sesuai kontrak PRD §7.4

# 3. Ukur baseline (angka ini masuk proposal)
python baseline_eval.py <hasil_preprocessing.csv>

# 4. (ML7) fine-tune Chronos, evaluasi dengan metrik yang sama,
#    simpan checkpoint ke ../checkpoints/
```

Kriteria sukses fine-tuning (PRD §9): **MASE < 1** dan **WAPE ≥ 10% lebih baik** dari baseline terbaik, pada validasi time-based split yang sama.
