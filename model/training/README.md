# Model Training (offline)

Fine-tuning dijalankan **di luar** runtime Docker (PRD §9, tech-stack §4). Checkpoint hasilnya disimpan ke `../checkpoints/` dan di-mount ke container backend (aktifkan dengan env `MODEL_BACKEND=chronos`, lihat PLAN BE9).

## Isi folder

| File | Fungsi | Status |
|---|---|---|
| `metrics.py` | MASE / WAPE / MAE / RMSE (PRD §12) | siap dipakai |
| `baseline_eval.py` | Evaluasi baseline naive (ma7, snaive7) dengan time-based split — angka pembanding wajib untuk model fine-tuned | siap dipakai |
| `download_freshretailnet.py` | Download subset FreshRetailNet-50K (butuh `pip install datasets pyarrow`) | siap dipakai |
| `preprocessing.py` | Censored demand correction (ML5) + sintesis stok/shelf-life (ML6) + ekspor ke kontrak CSV backend | ✅ **sudah dijalankan di data asli** (16 Juli 2026) — dua bug ditemukan & diperbaiki, lihat di bawah |
| `tests/test_preprocessing.py` | 11 test (verifikasi encoding, koreksi censoring + regression test jendela jam, tiering shelf-life, penskalaan, integrasi `validation.py` backend) | lolos semua |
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
- **Encoding stockout dibuktikan, bukan ditebak** (`verify_stock_status_encoding`) — dicocokkan ke `stock_hour6_22_cnt` yang definisinya eksplisit di card. Pipeline raise bila tidak cocok.
- **Shelf-life disintesis dari skor perishability** (volatilitas penjualan + frekuensi stockout per kategori), bukan dari nama kategori (memang tidak tersedia).
- Semua asumsi/threshold numerik ada di kepala file `preprocessing.py` dengan komentar alasannya.

## 🔬 Temuan dari menjalankan data asli (16 Juli 2026)

Dijalankan di `train.parquet` (4,5 juta baris, 898 toko × 865 SKU × 90 hari). Empat temuan yang **tidak mungkin didapat dari data sintetik** — bahan kuat untuk bagian "proses iteratif reflektif" di proposal:

**1. Encoding stockout: terbukti `1 = STOCKOUT`, `0 = tersedia`**
Dicocokkan ke `stock_hour6_22_cnt` (card: "number of out-of-stock hours between 6:00 and 22:00"): bit 1 cocok **100,0%**, bit 0 hanya 2,84%. Cek silang: rata-rata `hours_sale` saat bit=1 adalah 0,005 vs 0,055 saat bit=0 (11× lebih rendah) ✓. Heuristik lama ("nilai mayoritas = tersedia") kebetulan benar di sini, tapi rapuh — sudah diganti verifikasi ketat.

**2. 🐛 BUG (fixed): jam stockout harus dihitung di jendela 06–22, bukan 24 jam**
Bit di luar jam buka mayoritas = 1 (toko tutup/belum restock; jam 00–05 & 22–23 punya rate stockout ~0,4). Menghitung 24 jam → rata-rata 5,88 jam stockout (vs 3,10 yang benar) → **9,7% baris** dapat `open_hours ≤ 0` lalu ter-clip ke 1 → **faktor koreksi 16×**. Setelah diperbaiki, faktor koreksi maks turun ke 3,2×. Dikunci oleh `test_jam_tutup_malam_tidak_memicu_koreksi`.

**3. 🐛 BUG (fixed): `sale_amount` ternormalisasi global, bukan hitungan unit**
Card: *"after global normalization (multiplied by a specific coefficient)"*. Median harian per SKU cuma **0,66**; nilainya bukan kelipatan 0,1 (0,07/0,14/0,17). `.round()` langsung → semua kolaps ke 0/1. Diperbaiki: `SALE_AMOUNT_SCALE = 20` (koefisien sumber global ⇒ skala ulang global tidak mengubah struktur relatif), dan pembulatan hanya sekali di ujung pipeline.

**4. ⚙️ Kalibrasi: threshold "sering stockout" 0,15 → median split**
Threshold absolut tebakan menggolongkan **99% SKU** sebagai "sering stockout" (distribusi asli 0,13–0,71, median 0,38 — fresh grocery memang rutin sold-out sore hari). Diganti percentile-based (`STOCKOUT_FREQ_PERCENTILE_SERING = 0.5`) → days-of-cover jadi sehat: median 3,7 hari, rentang 0,2–15,9.

**Hasil akhir di 184 SKU nyata:** 14.846 baris lolos, 0 di-skip validasi backend, respons API 0,47 detik, campuran rekomendasi 82 tambah / 82 aman / 20 kurangi.

### Angka baseline nyata (masuk proposal)

| Baseline | MASE | WAPE macro | WAPE micro | MAE | RMSE |
|---|---|---|---|---|---|
| **ma7** | **0,949** | **0,632** | **0,517** | 15,59 | 19,21 |
| snaive7 | 1,196 | 0,782 | 0,608 | 18,31 | 23,60 |

⚠️ **Implikasi penting:** kriteria awal PRD "MASE < 1" **sudah dicapai baseline ma7 (0,949) tanpa AI**.

## 🔬 Fine-tuning Chronos (ML7) — hasil & dua jebakan metodologi

Setup: `finetune_chronos.py`, Chronos-T5-mini (20M), 100 toko → 3.093 deret → 30k jendela geser (64→7), GPU RTX 4050, ~4 menit/3 epoch. Holdout 7 hari dipotong dari training sehingga split identik dengan `baseline_eval.py` (tanpa kebocoran).

### Hasil final (seed 42, num_samples 100)

| Model | MASE | WAPE macro | **WAPE micro** | **MAE** |
|---|---|---|---|---|
| ma7 (baseline) | **0,949** | 0,632 | 0,517 | 15,59 |
| Chronos zero-shot | 0,973 | 0,569 | 0,520 | 15,66 |
| **Chronos fine-tuned** | 0,964 | **0,556** | **0,512** | **15,44** |

**Fine-tuning memberi perbaikan nyata tapi sederhana** atas zero-shot (WAPE micro 0,520 → 0,512; MAE 15,66 → 15,44), dan model akhir mengalahkan ma7 di WAPE (kedua agregasi) serta MAE — **tapi kalah di MASE** (0,964 vs 0,949). Sebagian besar kemampuan datang dari bobot pretrained, bukan dari fine-tuning kami; itu dilaporkan apa adanya.

### Sapuan hyperparameter (semua: seed 42, num_samples 100, split identik)

| lr | epoch | MASE | WAPE macro | **WAPE micro** | MAE | catatan |
|---|---|---|---|---|---|---|
| 5e-6 | 3 | 0,995 | 0,574 | 0,535 | 16,12 | jelas terburuk — undertrained |
| 1e-5 | 3 | 0,972 | 0,561 | 0,519 | 15,64 | setara zero-shot |
| 1e-5 | 8 | 0,973 | 0,553 | 0,516 | 15,55 | 2,7× waktu, hanya +0,6% |
| **3e-5** | 3 | **0,964** | **0,552** | **0,512** | **15,43** | terbaik (seri) |
| **1e-4** | 3 | **0,964** | 0,556 | **0,512** | 15,44 | terbaik (seri) — dipakai |
| *zero-shot* | — | *0,973* | *0,569* | *0,520* | *15,66* | pembanding |
| *ma7* | — | *0,949* | *0,632* | *0,517* | *15,59* | baseline |

### Lantai derau — diukur, supaya klaim tidak melebihi bukti

Checkpoint **yang sama** (lr 1e-4) dievaluasi dengan 4 seed berbeda pada `num_samples=100`:

| seed | MASE | WAPE macro | WAPE micro | MAE |
|---|---|---|---|---|
| 1 | 0,963 | 0,557 | 0,512 | 15,44 |
| 42 | 0,964 | 0,556 | 0,512 | 15,44 |
| 123 | 0,965 | 0,555 | 0,513 | 15,46 |
| 777 | 0,968 | 0,558 | 0,514 | 15,49 |

→ **derau ±0,002 WAPE micro (±0,2%)**. Konsekuensi untuk klaim kami:

- Keunggulan atas ma7 (0,512 vs 0,517 = **0,005**) adalah **~2,5× lantai derau** → **nyata, walau kecil**.
- Selisih lr 3e-5 vs 1e-4 (keduanya 0,512) **di dalam derau** → keduanya seri; memilih salah satunya sebagai "pemenang" tidak berdasar. Kami memakai lr 1e-4.
- lr 5e-6 (0,535) jelas di luar derau → benar-benar lebih buruk.
- Epoch 3 → 8 hanya +0,6% (0,519 → 0,516) dengan 2,7× waktu latih → **tidak sepadan**; kami berhenti di 3 epoch.

Tanpa mengukur lantai derau, sapuan hyperparameter apa pun di skala ini tidak bisa dibedakan dari kebetulan — inilah yang membuat kesimpulan awal kami salah dua kali.

### ⚠️ Jebakan 1: macro vs micro WAPE membalik kesimpulan

Awalnya kami hanya merata-ratakan WAPE per SKU (**macro**) dan menyimpulkan model "10% lebih baik dari baseline". Itu **menyesatkan**: dengan **micro**-WAPE (definisi baku: `sum|e| / sum|y|` global, terbobot volume), baseline ma7 justru sempat menang.

Sebabnya terukur: seluruh keunggulan macro datang dari **10% SKU bervolume terkecil** — di situ WAPE ma7 meledak ke 1,321 sementara Chronos 0,765. Padahal SKU-SKU itu **cuma 2,5% dari volume total**, tapi macro-average memberinya bobot 10%, setara SKU besar.

→ `metrics.agregat_lintas_sku()` kini **selalu** melaporkan keduanya, dan `eval_chronos.py` mencetak keduanya berdampingan. Klaim keunggulan wajib menyebut agregasinya.

Sisi positifnya, ini juga temuan produk yang sah: **Chronos jauh unggul di SKU lambat/bervolume kecil** (WAPE 0,77 vs 1,32) — justru bagian yang paling sulit ditebak intuisi pemilik warung dan paling tidak stabil untuk moving average.

### ⚠️ Jebakan 2: prediksi Chronos stokastik → "optimasi" LR sempat mengejar derau

Chronos-T5 meramal dengan menyampel banyak jalur lalu mengambil kuantil. Checkpoint **yang sama** menghasilkan WAPE 0,565 dan 0,577 di dua run berbeda (~2% swing). Perbandingan LR awal kami (0,565 vs 0,573 vs 0,574) seluruhnya berada **di dalam derau itu** — kesimpulan "lr 1e-5 paling baik" ternyata salah.

Setelah `torch.manual_seed()` ditetapkan dan `num_samples` dinaikkan ke 100, urutan sebenarnya terbalik: **lr 1e-4 justru yang terbaik**. → `eval_chronos.py` kini memakai `--seed` (default 42) dan meneruskan `--num-samples`.

### Latensi (NFR §11) — diukur, bukan diasumsikan

Juri menjalankan via `docker compose` di **CPU**, sedangkan Chronos-T5 autoregresif:

| Device | 184 SKU | 12 SKU (dataset demo) | 200 SKU (batas atas) |
|---|---|---|---|
| CPU | 8,9 s | 0,6 s | ~9,7 s |
| GPU | 2,0 s | 0,1 s | ~2,2 s |

Aman: alur demo juri (12 SKU) selesai < 1 detik di CPU. Batas atas 200 SKU ~10 detik — masih "hitungan detik" sesuai NFR, tapi jadi alasan kuat untuk menahan batas SKU di 200.

## 📊 Dataset acuan kedua (PRD §8.1) — hasil & keputusannya

Dataset: [Retail Store Inventory Forecasting Dataset](https://www.kaggle.com/datasets/anirudhchauhan/retail-store-inventory-forecasting-dataset) (Kaggle), dipakai PRD §8.1 sebagai acuan range stok realistis untuk sintesis `stok_saat_ini`. Diukur ulang lewat `calibrate_days_of_cover.py` (reproducible):

```
per observasi harian : min 0.34 | p5 0.53 | median 2.00 | p95 3.50 | max 3.95
per SKU (rata-rata)  : median 2.02 | std 0.051
```

**Temuan: dataset acuan ini tidak layak jadi anchor absolut.** Tiga alasan, semuanya terukur:

1. **Sintetik dengan aturan tetap** — std antar-SKU cuma **0,051**, dan *setiap* kategori mendarat di ~2,00 persis. Keseragaman itu mustahil di ritel nyata; `Inventory Level` jelas digenerate ~2× penjualan harian. Sebaran flat-nya artefak generator, bukan perilaku ritel. (`calibrate_days_of_cover.py` mendeteksi ini otomatis dan memperingatkan.)
2. **Mode ritel berbeda** — cover ~2 hari = peritel yang restock **harian**; persona produk ini toko kelontong yang order **mingguan** (karena itu horizon forecast 7 hari).
3. **Kategori tak sebanding** — Electronics/Furniture/Toys/Clothing, siklus pengadaannya jauh dari warung.

**Bukti bahwa memaksakannya merusak produk:** saat konstanta di-anchor absolut ke 0,5–3,5 hari, cover selalu < horizon 7 hari → **100% rekomendasi jadi "tambah order", 0 "kurangi order"**, dan cabang *risiko kadaluarsa* (nilai jual utama produk) tidak pernah tereksekusi.

**Keputusan:** acuan dipakai untuk **rasio sebaran relatif** saja (p5/median = 0,27; p95/median = 1,75 — ini masih informatif soal seberapa lebar cover antar-observasi), sedangkan **titik tengah di-anchor ke siklus order persona** (`DOC_CENTER_DAYS = 7`). Variasi antar-SKU tetap dari sinyal **nyata** FreshRetailNet (frekuensi stockout historis) — bagian ini justru lebih berdasar daripada acuan sintetiknya.

Hasil setelah keputusan itu (184 SKU data nyata): days-of-cover median 7,8 (rentang 0,7–20,9); campuran rekomendasi **43% aman / 38% kurangi / 19% tambah**, cabang risiko kadaluarsa aktif kembali.

## Alur kerja

```bash
pip install -r ../../backend/requirements-dev.txt datasets pyarrow

# 0. Verifikasi logika preprocessing tanpa dataset asli (data sintetik berskema sama)
python preprocessing.py --self-test
python -m pytest tests -q

# 1. Ambil dataset asli (train.parquet + eval.parquet -> ../data_work/)
#    Tidak perlu login HF. Via CLI:
#    huggingface-cli download Dingdong-Inc/FreshRetailNet-50K --repo-type dataset --local-dir ../data_work
#    (atau download_freshretailnet.py untuk subset via streaming)

# 2. (ML5-ML6) jalankan preprocessing sungguhan — subset per PLAN ML2
python preprocessing.py ../data_work/train.parquet --max-stores 20 --max-sku 40 --out ../../data/preprocessed_real.csv

# 3. Ukur baseline (angka ini masuk proposal)
python baseline_eval.py ../../data/preprocessed_real.csv

# 4. (ML7) fine-tune Chronos, evaluasi dengan metrik yang sama,
#    simpan checkpoint ke ../checkpoints/
```

Kriteria sukses fine-tuning (PRD §9): **MASE < 1** dan **WAPE ≥ 10% lebih baik** dari baseline terbaik, pada validasi time-based split yang sama.
