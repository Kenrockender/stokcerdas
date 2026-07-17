# PLAN — Rencana Eksekusi StokCerdas (Penyisihan AIC COMPFEST 18)

Dokumen ini menurunkan roadmap [PRD.md](PRD.md) §14 menjadi task konkret yang bisa langsung dibagi ke anggota tim. Basis: PRD Draft v2 + [tech-stack.md](tech-stack.md). Deadline submit internal: **24 Agustus 2026** (deadline resmi 25 Agustus 23.55 WIB hanya cadangan darurat).

**Cara pakai:** tiap task punya ID, output jelas, dan definition of done (DoD). Centang saat selesai. Milestone (M0–M6) adalah gerbang mingguan — kalau gerbang meleset, potong scope sesuai kolom "Jika meleset", jangan geser deadline.

---

## 0. Peran (sesuaikan dengan komposisi tim 3–5 orang)

| Peran | Tanggung jawab | Kode |
|---|---|---|
| ML Engineer | Dataset, preprocessing, baseline, fine-tuning, evaluasi | **ML** |
| Backend Engineer | FastAPI, validasi CSV, rule engine, integrasi model | **BE** |
| Frontend Engineer | Next.js single-page, integrasi API | **FE** |
| PM/Docs (bisa rangkap) | Proposal, video, README, submission, jadwal | **PM** |

Satu orang boleh pegang lebih dari satu kode. Semua anggota: hadir AIC Talks 25 Juli (bonus 1,5%).

---

## M0 — Prasyarat Administratif (DEADLINE KERAS: 18 Juli)

> Tanpa M0, semua fase di bawah tidak relevan. Ini prioritas mutlak hari ini/besok.

- [ ] **A1** — Semua anggota buat akun compfest.id, lengkapi data diri (semua)
- [ ] **A2** — Ketua buat tim (nama maks. 30 karakter) + undang anggota (ketua)
- [ ] **A3** — Upload berkas per orang: KTP/identitas, pas foto ≤ 6 bulan, bukti pelajar aktif (semua)
- [ ] **A4** — Twibbon di feed Instagram (caption `#EncloseTheGap` `#COMPFEST18`, mention 3 teman, tag @compfest) + poster di story dengan tag @compfest; screenshot sebagai bukti unggah (semua)
- [ ] **A5** — Bayar Rp200.000 (Batch 2) sebelum 18 Juli (ketua)
- [ ] **A6** — Ketua isi username Discord, join grup, rename `[Nama Tim] - [Nama]` (ketua, anggota menyusul)
- [ ] **A7** — Hadiri Technical Meeting 18 Juli via Zoom; catat perubahan aturan, tanyakan status GPU credit (min. 1 orang, idealnya semua)

**DoD M0:** dashboard ketua menunjukkan status **TIM TERVERIFIKASI**.

---## Fase 1 — Fondasi (16–22 Juli) → M1

### Track Model (ML)
- [x] **ML1** — Download FreshRetailNet-50K (train+eval parquet di `model/data_work/`, tidak perlu login HF); EDA awal sudah dilakukan lewat script: skema, distribusi penjualan, pola stockout per jam, verifikasi encoding. Temuan lengkap di `model/training/README.md`. **Notebook `01_eda.ipynb` belum ada** — EDA masih berupa script ad-hoc
- [x] **ML2** — Subset kerja: `--max-stores 20 --max-sku 40` → 184 SKU × 90 hari (data sumber sudah harian, agregasi hourly tidak diperlukan — lihat koreksi PRD §8.1)
- [x] **ML3** — Baseline + harness MASE/WAPE jalan di data asli. **Angka tercatat: ma7 MASE 0,949 / WAPE 0,632; snaive7 MASE 1,196 / WAPE 0,782.** Kriteria sukses PRD §9 sudah dikalibrasi ulang (bar lama 'MASE<1' ternyata sudah dicapai baseline tanpa AI)
- [x] **ML4** — Lingkungan fine-tuning: **GPU lokal RTX 4050 (6 GB) sudah cukup** — 3 epoch Chronos-T5-mini ~4 menit. Tidak perlu GPU credit panitia maupun Colab/Kaggle. torch 2.11+cu128 terpasang di venv backend

### Track Aplikasi (BE + FE)
- [x] **BE1** — Inisialisasi repo GitHub **public**, struktur sesuai tech-stack §6, Conventional Commits sejak commit pertama
- [x] **BE2** — Skeleton FastAPI + endpoint `POST /api/recommendations` (dummy response) + `docker-compose.yml` dua service; `docker compose up` → FE bisa fetch BE
- [x] **BE3** — Finalisasi kontrak API (skema request/response JSON) + skema CSV persis PRD §7.4 — **dibekukan setelah M1** supaya ML/FE bisa jalan paralel tanpa saling tunggu
- [x] **FE1** — Skeleton Next.js satu halaman: form upload + tombol submit + area hasil placeholder

**DoD M1 (22 Juli):** `docker compose up` dari clone bersih menampilkan halaman upload yang memanggil BE (respons dummy); baseline + harness metrik menghasilkan angka; kontrak API/CSV dibekukan.
**Jika meleset:** potong ML2 ke subset lebih kecil; FE1 boleh geser ke Fase 2.

---

## Fase 2 — E2E dengan Baseline + Mulai Fine-tuning (23–29 Juli) → M2

### Track Model (ML)
- [x] **ML5** — Penanganan censored demand: `preprocessing.py`, **sudah dijalankan di dataset asli**; 2 bug ditemukan & diperbaiki (jendela jam 24h→6-22 yang menyebabkan koreksi 16×; skala penjualan ternormalisasi). Regression test terkunci
- [x] **ML6** — Sintesis `stok_saat_ini` + `sisa_umur_simpan_hari`; threshold stockout dikalibrasi ke distribusi asli (median split — tebakan absolut 0,15 ternyata menggolongkan 99% SKU "sering stockout"). **Days-of-cover sudah dikalibrasi ke dataset acuan kedua (Kaggle)** via `calibrate_days_of_cover.py` — acuan ternyata sintetik-flat (std 0,051) sehingga hanya rasio sebarannya yang dipakai, titik tengah di-anchor ke siklus order 7 hari (lihat PRD §8.1)
- [x] **ML7** — Fine-tuning Chronos-T5-mini selesai (`finetune_chronos.py`, loop sendiri tanpa gluonts/arrow). Hasil: WAPE micro 0,512 vs ma7 0,517; MAE 15,44 vs 15,59 — **menang tipis**; MASE 0,964 vs 0,949 **kalah**. Dua jebakan metodologi ditemukan & diperbaiki (macro-vs-micro WAPE membalik kesimpulan; prediksi stokastik membuat 'optimasi' LR mengejar derau). Detail: `model/training/README.md`
- [x] **ML8** — Dua dataset demo di `data/demo/`: `demo_freshretail_asli.csv` (12 SKU data nyata, dipilih stratified via `build_demo_dataset.py`) + `demo_toko_kelontong.csv` (ilustrasi). Keduanya membawa catatan asal-usul di UI

### Track Aplikasi (BE + FE)
- [x] **BE4** — Parser + validasi CSV lengkap sesuai §7.4: kolom wajib, format tanggal, batas 200 SKU/5 MB, riwayat < 14 hari → status "data belum cukup"; semua error = pesan jelas, bukan 500
- [x] **BE5** — **Rule engine** sesuai formula PRD §10 (`B = z×σ_e`, `X = max(0, F−S+B)`, cabang kurangi/tambah/aman) + template teks rekomendasi; parameter `H`, `z` di satu file config
- [x] **BE6** — Unit test rule engine: 3 cabang + kasus batas (stok 0, shelf life 0, non-perishable)
- [x] **BE7** — Sambungkan pipeline penuh dengan **baseline naive sebagai model sementara**: upload CSV → forecast → rule engine → JSON
- [x] **FE2** — Render hasil: tabel/card per SKU dengan indikator warna (kurangi/tambah/aman) + ringkasan baris yang di-skip + loading state

### Semua
- [ ] **T1** — **AIC Talks 25 Juli: hadir + isi presensi (bonus 1,5%)**

**DoD M2 (29 Juli):** demo end-to-end jalan dengan model baseline — upload `data/demo/*.csv` → rekomendasi tampil di FE; fine-tuning run pertama selesai (belum harus bagus).
**Jika meleset:** prioritaskan BE4+BE7 (jalur kritis); FE2 boleh sederhana dulu (tabel polos tanpa styling).

---

## Fase 3 — Iterasi Model + Integrasi FE (30 Juli–5 Agustus) → M3

- [x] **ML9** — Iterasi fine-tuning sampai **kriteria sukses PRD §9** (MASE < 1, WAPE ≥ 10% lebih baik dari baseline) atau maksimal 3 iterasi besar; catat semua hasil. **SELESAI**: sapuan lr (5e-6/1e-5/3e-5/1e-4) + epoch 3 vs 8, semua seed 42/100 sampel. Kriteria lama dibatalkan (diturunkan dari metrik macro yang menyesatkan)
- [x] **ML10** — ⚠️ **Keputusan gerbang (5 Agustus):** jika kriteria belum tercapai → jalankan eskalasi §9 berurutan (hyperparameter → koreksi censored demand → ganti varian model). Yang manapun hasilnya, **checkpoint terbaik dikunci paling lambat 12 Agustus** dan hasil dilaporkan jujur. **SELESAI**: lr 1e-4/3 epoch dikunci; menang tipis atas ma7 di WAPE micro (0,512 vs 0,517) & MAE, kalah di MASE — dilaporkan apa adanya
- [x] **BE8** — Modul inference: load checkpoint dari `model/checkpoints/` saat startup (mount/copy ke image), interface sama dengan baseline supaya swap = ganti config
- [x] **FE3** — Pilihan dataset demo di UI (fallback bila juri tidak punya file) + polish tampilan + disclaimer singkat limitasi model (mitigasi domain shift, PRD §13)
- [x] **PM1** (draft lengkap, bukan outline) — Mulai outline proposal (struktur PRD §15.3) — jangan tunggu model final; latar belakang + metodologi dataset sudah bisa ditulis. **Verifikasi angka statistik §2 (Kemenkop UKM, Bappenas) ke sumber primer**

**DoD M3 (5 Agustus):** FE terintegrasi penuh; keputusan model (lolos kriteria / jalur eskalasi) tercatat; outline proposal ada.
**Jika meleset:** ML boleh lanjut iterasi sampai 12 Agu, tapi BE8/FE3 tidak boleh menunggu — pakai checkpoint apa adanya.

---

## Fase 4 — Swap Model + Feature Freeze (6–12 Agustus) → M4

- [x] **ML11** — Checkpoint final dikunci & diunggah ke HF Hub (`kenrockender/StockCerdasModel`, public). Tabel lengkap + lantai derau ada di `model/training/README.md`
- [x] **BE9** — Swap baseline → checkpoint fine-tuned. Bobot dititipkan di HuggingFace Hub (`kenrockender/StockCerdasModel`) dan **diunduh saat `docker build`** lalu ditanam di image, sehingga `docker compose up` tidak butuh internet. Latensi CPU: 12 SKU **0,8s**, 184 SKU **7,9s** (NFR §11 aman). Dua bug kinerja ditemukan & diperbaiki: inference per-SKU (18,3s → 7,9s setelah batching) dan kerja CPU berat di dalam `async def` yang membekukan event loop
- [ ] **BE10** — Sapu bersih error handling §7.4 (uji tiap skenario file jelek satu per satu)
- [ ] **FE4** — Polish final UI; pastikan pesan error BE tampil manusiawi
- [ ] **T2** — **FEATURE FREEZE 12 Agustus.** Setelah ini hanya fix bug, docs, dan materi submission — tidak ada fitur baru

**DoD M4 (12 Agustus):** produk final secara fungsional; semua acceptance criteria PRD §7.5 terpenuhi.

---

## Fase 5 — Dokumentasi, Video, Proposal (13–19 Agustus) → M5

- [ ] **PM2** — README final: setup `docker compose up` langkah demi langkah, struktur repo, cara reproduce fine-tuning, sitasi FreshRetailNet-50K
- [x] **T3** (LULUS 17 Juli — clone bersih 1,3 MB → `docker compose build --no-cache` → aplikasi jalan penuh dgn model fine-tuned, demo 0,9 detik; diulang lagi menjelang submit) — **Reproducibility test oleh orang yang TIDAK menulis kodenya**: clone bersih di mesin lain → ikuti README kata per kata → aplikasi jalan. Ulangi sampai lulus tanpa bantuan lisan
- [~] **PM3** — draft lengkap ada di `PROPOSAL.md` (~8 hal, batas 20). Sisa: isi placeholder, verifikasi statistik §2, ekspor PDF — Draft lengkap proposal (≤ 20 halaman): gaya iteratif-reflektif (alternatif yang ditolak + alasan), bagian Business Value & Governance (bonus 3,5%), tabel evaluasi model, daftar pustaka
- [~] **PM4** — naskah + checklist lengkap di `VIDEO.md`; sisa: dry run 2× lalu rekam — **Video proof of work** (≤ 7 menit, unlisted): tulis checklist adegan (compose up → upload demo → hasil → demo kasus error) → **latihan dry-run sampai lancar** → rekam double screen (terminal + aplikasi + timestamp) sekali jalan, tanpa cut, fast-forward boleh. Judul: `COMPFEST 18 AIC: PROOF OF WORK - [Nama Tim] - [Nama Proyek]`
- [~] **PM5** — naskah lengkap di `VIDEO.md`; sisa: rekam — **Video promosi** (≤ 5 menit, public, 720p+, MP4): naskah masalah (angka §2) → proses perancangan → demo → dampak; boleh diedit bebas. Judul: `COMPFEST 18 AIC: [Nama Tim] - [Nama Proyek]`

**DoD M5 (19 Agustus):** reproducibility test lulus; draft proposal + kedua video versi 1 selesai.
**Catatan urutan:** PM4 wajib DIREKAM SETELAH feature freeze — video harus menggambarkan kondisi MVP terakhir (panitia cross-check dengan repo).

---

## Fase 6 — Finalisasi & Submit (20–24 Agustus) → M6

- [ ] **T4** — Buffer perbaikan bug dari temuan reproducibility test / dry-run video
- [ ] **PM6** — Finalisasi proposal → PDF; cek bebas plagiarisme; cek TIDAK ADA identitas institusi di proposal, video, repo, maupun UI (aturan keras rulebook)
- [ ] **PM7** — Upload kedua video ke YouTube (cek visibility: proof of work *unlisted*, promosi *public*; cek format judul)
- [ ] **PM8** — Commit + push terakhir; cek riwayat commit rapi (Conventional Commits)
- [ ] **PM9** — **Submit di situs COMPFEST ≤ 24 Agustus**: link repo + link 2 video + PDF proposal. Submisi boleh diulang — submit awal lalu perbaiki lebih aman daripada menunggu sempurna
- [ ] **T5** — Verifikasi silang ketentuan video proof of work: semua fitur di video promosi ada di video proof of work

**DoD M6:** submission tercatat di situs COMPFEST dengan 4 komponen lengkap.

---

## Pasca-Submit

- [ ] **T6** — **Standby Discord 9–10 September 20.00 WIB** (semua anggota): panitia bisa minta klarifikasi/live demo, balasan maks. 2 jam. Siapkan environment demo tetap hidup di laptop minimal satu anggota
- [ ] **T7** — Pengumuman finalis 11 September (Instagram @compfest). Jika lolos: konfirmasi kehadiran final luring segera (wajib, kalau tidak dianggap mundur)

---

## Jalur Kritis & Aturan Main

1. **Jalur kritis:** M0 → BE3 (kontrak beku) → BE7 (E2E baseline) → BE9 (swap model) → T3 (reproducibility) → PM4 (proof of work) → PM9 (submit). Task di jalur ini tidak boleh menunggu task lain.
2. **Model bagus itu bonus, produk jalan itu wajib.** Kalau harus memilih di minggu mana pun: E2E yang jalan + dokumentasi jujur mengalahkan model sempurna yang tidak terintegrasi. Rubrik memberi 25% untuk arsitektur/implementasi dan hanya menilai model dalam konteks itu.
3. **Commit kecil dan sering** — rulebook mewajibkan push setiap perubahan; ini juga bukti "proses pengembangan" (bagian rubrik proposal 15%).
4. **Setiap keputusan teknis dicatat saat terjadi** (cukup 2–3 kalimat di catatan tim) — jadi bahan mentah bagian metodologi proposal, tidak perlu mengingat-ingat di minggu 5.
