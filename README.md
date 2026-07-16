# StokCerdas (nama sementara)

Sistem rekomendasi pengadaan stok berbasis forecasting AI untuk UMKM retail — submission **AIC COMPFEST 18** (Smart Commerce).

Upload riwayat penjualan (CSV) → forecast permintaan 7–14 hari per SKU (model time-series fine-tuned) → rule engine membandingkan forecast vs stok & sisa umur simpan → rekomendasi pengadaan dalam bahasa natural.

> **Status: aplikasi jalan end-to-end dengan forecaster baseline.** Validasi input, rule engine (formula PRD §10), dan pilihan dataset demo sudah final; forecaster naive akan di-swap ke model Chronos fine-tuned tanpa mengubah kode lain (set env `MODEL_BACKEND=chronos` + checkpoint di `model/checkpoints/`). Progres: [PLAN.md](PLAN.md).

## Menjalankan (Docker — cara yang dipakai juri)

Prasyarat: Docker + Docker Compose.

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API docs (Swagger): http://localhost:8000/docs

Lalu upload contoh CSV dari [`data/demo/`](data/demo/) di halaman utama, **atau klik tombol dataset demo** — tidak perlu menyiapkan file sendiri.

## Menjalankan tanpa Docker (untuk development)

Backend:

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows; Linux/Mac: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Frontend:

```bash
cd frontend
npm install
npm run dev
```

Test backend:

```bash
cd backend
pip install -r requirements-dev.txt
python -m pytest tests
```

## Perilaku input & catatan teknis

- Baris dengan nilai negatif/non-angka atau duplikat (sku_id + tanggal) di-skip dan dilaporkan di ringkasan; tanggal salah format atau kolom wajib hilang menolak file dengan pesan yang menyebut baris/kolomnya.
- SKU dengan riwayat < 14 hari mendapat status "data belum cukup" (tidak di-forecast diam-diam).
- Tanggal tanpa baris dianggap tidak ada penjualan (0 unit) — asumsi wajar untuk catatan kasir.
- Rekomendasi mengikuti formula PRD §10: safety stock `B = z × σ_e` (service level ~90%), horizon permintaan efektif dipotong ke `min(7 hari, sisa umur simpan)` untuk produk perishable. Parameter di [`backend/app/config.py`](backend/app/config.py).
- Backend forecaster dipilih via env `MODEL_BACKEND`: `naive` (default saat ini) atau `chronos` (checkpoint fine-tuned).

## Format CSV input

| Kolom | Wajib | Keterangan |
|---|---|---|
| `sku_id` | ya | ID unik produk |
| `nama_produk` | ya | Nama produk |
| `tanggal` | ya | Format `YYYY-MM-DD`, satu baris per hari per SKU |
| `qty_terjual` | ya | Unit terjual hari itu (integer ≥ 0) |
| `stok_saat_ini` | ya | Stok sekarang (dibaca dari baris terakhir per SKU) |
| `sisa_umur_simpan_hari` | opsional | Kosong = non-perishable |

Batasan: maks. 200 SKU, 5 MB, riwayat minimal 14 hari per SKU. Contoh valid: [`data/demo/demo_toko_kelontong.csv`](data/demo/demo_toko_kelontong.csv).

## Struktur Repo

```
frontend/            Next.js (single page: upload → hasil)
backend/             FastAPI (endpoint sinkron + rule engine)
model/training/      Script/notebook fine-tuning (offline, di luar Docker)
model/checkpoints/   Checkpoint hasil fine-tuning (di-mount ke backend)
data/demo/           Dataset demo untuk dicoba juri
PRD.md               Product requirements
tech-stack.md        Arsitektur & justifikasi teknologi
PLAN.md              Rencana eksekusi & pembagian task
```

## Dataset & Atribusi

Model di-fine-tune di atas [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) (Dingdong-Inc, CC BY 4.0):

```
@article{2025freshretailnet-50k,
  title={FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail},
  author={Yangyang Wang, Jiawei Gu, Li Long, Xin Li, Li Shen, Zhouyu Fu, Xiangjun Zhou, Xu Jiang},
  year={2025}
}
```
