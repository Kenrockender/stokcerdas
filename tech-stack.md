# Tech Stack — StokCerdas (nama sementara)

Dokumen ini melengkapi [PRD.md](PRD.md). Prinsip pemilihan stack: **modular** (AI/Backend/Frontend terpisah bersih — poin penilaian 25%), **reproducible via Docker Compose**, dan **ramping sesuai batasan MVP** (tidak overbuilt).

## 1. Arsitektur Sistem (level tinggi)

```
┌─────────────────┐      HTTP (sync)      ┌──────────────────────────┐
│   Frontend       │  ───────────────────▶ │   Backend (FastAPI)      │
│   (Next.js)      │ ◀───────────────────  │                          │
│                   │      JSON response     │  ┌────────────────────┐ │
│  - Upload CSV     │                        │  │ Inference module   │ │
│  - Tampilkan hasil│                        │  │ (model fine-tuned, │ │
└─────────────────┘                        │  │  bobot statis)      │ │
                                             │  └─────────┬──────────┘ │
                                             │            │            │
                                             │  ┌─────────▼──────────┐ │
                                             │  │ Rule engine         │ │
                                             │  │ (deterministik)     │ │
                                             │  └────────────────────┘ │
                                             └──────────────────────────┘

Offline (di luar runtime demo, tidak jadi service Docker):
  Notebook/script fine-tuning → checkpoint model → di-mount ke container backend
```

Dua container Docker Compose (`frontend`, `backend`). Tidak ada database service terpisah — dataset demo & checkpoint model di-bundle sebagai file dalam image/volume, sesuai batasan "tidak perlu infrastruktur database terdistribusi".

## 2. Frontend

| Komponen | Pilihan | Alasan |
|---|---|---|
| Framework | Next.js (React) | Standar industri, mudah di-deploy/di-dockerize, cukup untuk 1 halaman |
| Styling | Tailwind CSS | Cepat untuk MVP single-page, tidak perlu desain sistem kompleks |
| State | React state bawaan (useState) | Tidak perlu Redux/Zustand — hanya 1 alur upload→hasil, state global tidak dibutuhkan |
| HTTP client | `fetch` bawaan browser | Tidak perlu axios untuk 1 endpoint |

Catatan: sengaja **tidak** pakai routing multi-halaman, auth library, atau state management berat — sesuai batasan FE di rulebook.

## 3. Backend

| Komponen | Pilihan | Alasan |
|---|---|---|
| Framework | FastAPI (Python) | Cocok untuk expose model ML Python langsung, sinkron by default, auto docs (`/docs`) bagus untuk juri cek API |
| Server | Uvicorn | Standar pasangan FastAPI |
| Validasi input | Pydantic (bawaan FastAPI) | Validasi skema CSV/JSON tanpa nulis parser manual |
| Parsing CSV | pandas | Standar, cukup untuk skala puluhan-ratusan SKU |

Endpoint tunggal utama: `POST /api/recommendations`. Tidak ada job queue (Celery/RQ) — sesuai batasan "tidak perlu background jobs".

## 4. AI / Model Forecasting

| Komponen | Pilihan | Alasan |
|---|---|---|
| Model dasar | Time-series foundation model pretrained ringan (kandidat: Chronos-T5-mini/small, Amazon) | Sudah pretrained di data time-series luas → fine-tuning di dataset sendiri jelas terlihat sebagai "fine-tune", bukan training from scratch — memperkuat kepatuhan pada Ketentuan Khusus #10 |
| Library fine-tuning | HuggingFace `transformers` + `chronos-forecasting` (atau setara) | Dokumentasi fine-tuning tersedia publik, mempercepat implementasi |
| Baseline pembanding | Naive forecast (moving average / same-day-last-week) | Bukti kuantitatif bahwa fine-tuning memberi improvement (MAE/RMSE) — dicantumkan di proposal |
| Rule engine | Python murni (tanpa framework ML) | Business logic (stok vs forecast vs shelf-life) harus transparan & mudah diaudit juri — dipisahkan tegas dari model AI |
| Text output | Template string (bukan LLM generatif) | Menjaga scope MVP tetap ramping; opsi LLM narasi didokumentasikan sebagai *future work* Babak Final |

**Alur fine-tuning (dilakukan offline, di luar runtime container demo):**
1. Load model pretrained.
2. Fine-tune di [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) (real, perishable-focused, sudah berlevel harian — lihat koreksi skema di PRD §8.1 — via HuggingFace `datasets`) + atribut stok/shelf-life hasil sintesis oleh [`model/training/preprocessing.py`](model/training/preprocessing.py) (lihat PRD §8) dengan time-based train/val split.
3. Evaluasi MAE/RMSE vs baseline.
4. Simpan checkpoint → checkpoint inilah yang di-mount/copy ke image backend, dimuat statis saat `docker compose up`.

## 5. Data & Storage

- Tidak ada database service. Dataset demo disimpan sebagai file (CSV/Parquet) dalam repo, di-mount ke container backend.
- Jika ke depan (Babak Final) perlu persistensi ringan, cukup SQLite (single file) — **tidak** perlu Postgres/cluster, sesuai batasan.

## 6. Infra & DevOps

| Komponen | Pilihan | Alasan |
|---|---|---|
| Containerization | Docker + Docker Compose | Wajib per rulebook — panitia menjalankan via `docker compose up` |
| Version control | Git + GitHub (public repo) | Wajib, dengan Conventional Commits (`feat:`, `fix:`, `refactor:`) |
| CI | Tidak wajib untuk tahap ini | Fokus effort ke model & dokumentasi, bukan pipeline CI/CD yang tidak dinilai eksplisit |

Struktur repo yang disarankan:
```
/frontend          → Next.js app
/backend           → FastAPI app + rule engine
/model              
  /training         → notebook/script fine-tuning (dijalankan offline, tidak masuk service Docker)
  /checkpoints       → hasil fine-tuning yang di-load backend
/data/demo          → dataset demo untuk dicoba juri
docker-compose.yml
README.md           → setup guide wajib jelas
PRD.md
tech-stack.md
```

## 7. Justifikasi Ringkas (mapping ke rubrik penilaian)

- **Kesesuaian pemilihan teknologi (bagian dari 25%)**: stack dipilih paling minimal-tapi-cukup di tiap layer — tidak ada tools/infrastruktur yang tidak terpakai.
- **Modularitas arsitektur (bagian dari 25%)**: AI (fine-tuned model), business logic (rule engine), backend (API), frontend (UI) adalah unit terpisah, masing-masing bisa diuji/diganti independen.
- **Kelengkapan dokumentasi teknis (bagian dari 25%)**: README wajib mencakup cara `docker compose up`, cara reproduce fine-tuning (script di `/model/training`), dan struktur repo di atas.
- **Kesiapan MVP untuk Babak Final (15%)**: arsitektur ini sengaja disiapkan modular supaya lapisan LLM narasi (Pendekatan 2) bisa ditambah di Babak Final tanpa perombakan total — cukup menyisipkan service baru di antara rule engine dan response, tanpa mengubah frontend/model forecasting.
