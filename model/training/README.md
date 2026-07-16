# Model Training (offline)

Notebook/script fine-tuning dijalankan **di luar** runtime Docker (PRD §9, tech-stack §4).

Rencana isi (lihat PLAN.md):
- `01_eda.ipynb` — EDA FreshRetailNet-50K (ML1)
- `02_baseline.ipynb` — baseline naive + harness metrik MASE/WAPE (ML3)
- Script preprocessing + sintesis stok/shelf-life (ML5–ML6)
- Script fine-tuning Chronos (ML7)

Checkpoint hasil fine-tuning disimpan ke `../checkpoints/` dan di-mount ke container backend.
