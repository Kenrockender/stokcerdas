# StokCerdas (nama sementara)

Sistem rekomendasi pengadaan stok berbasis forecasting AI untuk UMKM retail — submission **AIC COMPFEST 18** (Smart Commerce).

Upload riwayat penjualan (CSV) → forecast permintaan 7–14 hari per SKU (model time-series fine-tuned) → rule engine membandingkan forecast vs stok & sisa umur simpan → rekomendasi pengadaan dalam bahasa natural.

> **Status: scaffold awal.** Endpoint dan UI sudah jalan end-to-end dengan logika baseline placeholder; model fine-tuned dan rule engine final menyusul (lihat [PLAN.md](PLAN.md)).

## Menjalankan (Docker — cara yang dipakai juri)

Prasyarat: Docker + Docker Compose.

```bash
docker compose up --build
```

- Frontend: http://localhost:3000
- Backend API docs (Swagger): http://localhost:8000/docs

Lalu upload contoh CSV dari [`data/demo/`](data/demo/) di halaman utama.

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
