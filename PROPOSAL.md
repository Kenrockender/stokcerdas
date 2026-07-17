# StokCerdas — Rekomendasi Pengadaan Stok Berbasis Forecasting AI untuk UMKM Retail

**Tim:** sunib
**Kompetisi:** AI Innovation Challenge — COMPFEST 18
**Tema:** AI for the Backbone of the Economy — area **Smart Commerce**
**Repositori:** [https://github.com/Kenrockender/stokcerdas](https://github.com/Kenrockender/stokcerdas) · **Bobot model:** [kenrockender/StockCerdasModel](https://huggingface.co/kenrockender/StockCerdasModel)

> **Catatan penyuntingan (hapus sebelum ekspor PDF):**
> 1. Isi link kedua video di Lampiran A setelah rekaman diunggah.
> 2. Statistik §2 **sudah diverifikasi** ke sumber primer (17 Juli 2026) — lihat Daftar Pustaka no. 6–7.
> 3. Pastikan tidak ada identitas institusi di mana pun (aturan keras rulebook) — **termasuk nama tim**.
> 4. Batas 20 halaman **di luar** cover, daftar pustaka, dan lampiran.

---

## 1. Ringkasan Eksekutif

StokCerdas menjawab satu pertanyaan yang dihadapi pemilik toko kelontong setiap minggu: **"barang apa yang harus saya kulak, berapa banyak?"** Sistem ini menerima riwayat penjualan dalam bentuk CSV, meramalkan permintaan tiap produk untuk 7 hari ke depan memakai model *time-series foundation* yang kami fine-tune sendiri, lalu membandingkan ramalan itu dengan stok dan sisa umur simpan melalui *rule engine* deterministik. Keluarannya bukan angka mentah, melainkan kalimat yang bisa langsung ditindaklanjuti:

> *"Kurangi order 52 unit — stok saat ini (90) melebihi proyeksi permintaan 4 hari (33 unit) plus stok pengaman (7 unit). Sisa umur simpan 4 hari — kelebihan stok berisiko kadaluarsa sebelum terjual."*

Tiga hal yang kami klaim, semuanya terukur dan bisa direproduksi:

1. **Model dilatih di atas data ritel perishable nyata**, bukan asumsi — 4,5 juta baris FreshRetailNet-50K, lengkap dengan anotasi stockout per jam yang kami pakai untuk mengoreksi *censored demand*.
2. **Produk berjalan penuh secara lokal**: `docker compose up` → unggah CSV → rekomendasi dalam **0,8 detik** (12 SKU) hingga **7,9 detik** (184 SKU) di CPU, **tanpa memerlukan internet**.
3. **Kami melaporkan keunggulan model apa adanya**: fine-tuned Chronos-T5-mini menang tipis atas baseline *moving average* (WAPE 0,512 vs 0,517), kalah pada MASE, dan sebagian besar kemampuannya berasal dari bobot pretrained. Nilai terbesarnya ada di SKU lambat — persis di titik intuisi pemilik toko paling sering meleset.

Bagian yang menurut kami paling layak dinilai bukan angka akhirnya, melainkan **§5: empat keputusan yang kami revisi setelah data membuktikan kami keliru** — termasuk dua bug yang hanya muncul saat pipeline dijalankan di data sungguhan, dan satu metrik buatan kami sendiri yang ternyata menyesatkan.

---

## 2. Latar Belakang

### 2.1 Masalah

Pengadaan stok di UMKM retail hampir seluruhnya berbasis intuisi. Pemilik toko memutuskan kulakan dari ingatan dan kebiasaan, tanpa alat bantu peramalan. Akibatnya dua kesalahan berulang:

- **Overstock** — modal terkunci di barang yang tidak laku; untuk produk dengan umur simpan pendek (sayur, roti, susu), ini langsung berubah menjadi kerugian total saat barang rusak.
- **Understock** — kehilangan penjualan yang sebenarnya ada permintaannya, dan lebih buruk lagi: kehilangan pelanggan yang pindah ke toko sebelah.

Keduanya tidak terlihat di pembukuan sebagai "kerugian". Barang busuk dicatat sebagai biaya wajar; penjualan yang hilang tidak tercatat sama sekali. Inilah yang membuat masalah ini bertahan — **ia tidak terukur oleh pelakunya**.

### 2.2 Skala

**Sisi pelaku.** Indonesia memiliki **65,5 juta UMKM** — 99% dari seluruh unit usaha. Sektor ini menyumbang **61,97% PDB** (≈ Rp9.580 triliun) dan menyerap **97% tenaga kerja** nasional (Kementerian Koperasi dan UKM). Setiap perbaikan kecil pada keputusan operasional di sini terkalikan puluhan juta kali.

**Sisi pemborosan.** Kajian *Food Loss and Waste* Bappenas (2021) menemukan Indonesia membuang **23–48 juta ton makanan per tahun** (115–184 kg per kapita), dengan kerugian ekonomi **Rp213–551 triliun per tahun** — setara **4–5% PDB**. Volume itu cukup untuk memberi makan **61–125 juta orang**, yakni 29–47% populasi Indonesia.

Kedua angka itu bertemu tepat di titik yang kami sasar. Sebagian *food waste* terjadi di tahap distribusi dan ritel — barang yang terlanjur dikulak lalu rusak sebelum terjual. Bagi pemilik warung, tiap kilogram sayur busuk adalah modal yang menguap; secara nasional, akumulasinya masuk hitungan triliunan. **Memperbaiki keputusan kulakan bukan optimasi marjinal — ia menyentuh tulang punggung ekonomi sekaligus salah satu sumber pemborosan terbesar negeri ini.**

> Catatan kejujuran: kami **tidak** mengklaim seluruh Rp213–551 triliun itu dapat diatasi produk ini. Porsi *food waste* di tingkat ritel hanya sebagian dari total (terbesar justru di tahap konsumsi rumah tangga), dan angka itu kami pakai untuk menunjukkan **skala masalah**, bukan ukuran pasar kami.

### 2.3 Mengapa solusi yang ada tidak menjawab

| Solusi | Kenapa tidak terpakai di warung |
|---|---|
| ERP retail (SAP, Oracle) | Harga dan kompleksitas di luar jangkauan; butuh tim IT |
| Modul forecasting di POS modern | Menampilkan grafik & angka, bukan **keputusan**; pemilik tetap harus menafsirkan sendiri |
| Spreadsheet manual | Tidak menangkap musiman, tidak menghitung risiko kadaluarsa |

Celah yang kami isi: **lapisan rekomendasi yang actionable dan beralasan**, dengan bahasa yang dimengerti orang yang tidak pernah kuliah statistik.

---

## 3. Tujuan dan Manfaat

### 3.1 Tujuan

1. Menghasilkan rekomendasi pengadaan **per SKU** yang menyatakan aksi (tambah/kurangi/tahan), jumlah unit, dan **alasannya** dalam bahasa natural.
2. Memasukkan **risiko kadaluarsa** sebagai bagian dari keputusan — bukan sekadar meramal permintaan.
3. Membuktikan model **benar-benar di-fine-tune** di atas data sendiri (Ketentuan Khusus #10), dengan bukti kuantitatif bahwa fine-tuning memberi nilai tambah.
4. Menjaga sistem **reproducible**: `docker compose up` dari clone bersih, tanpa langkah manual.

### 3.2 Manfaat

| Pihak | Manfaat |
|---|---|
| Pemilik UMKM | Modal tidak terkunci di barang salah; berkurangnya barang busuk; keputusan kulakan punya dasar |
| Konsumen | Barang yang dicari lebih sering tersedia dan lebih segar |
| Ekonomi & lingkungan | Berkurangnya *food waste* di titik ritel |

### 3.3 Batasan Ruang Lingkup (disengaja)

Sesuai batasan MVP rulebook, kami **sengaja tidak** membangun: dashboard analitik lanjutan, autentikasi multi-user, halaman riwayat, background job, auto-tuning, maupun deploy cloud. Ini keputusan sadar agar effort terpusat pada inti: **satu input → satu output yang bermutu**.

---

## 4. Metodologi

### 4.1 Alur Memperoleh Dataset

Kami butuh data yang memenuhi tiga syarat sekaligus: (a) ritel nyata, (b) produk perishable, (c) ada sinyal kehabisan stok. Syarat (c) krusial dan jarang ada — tanpanya, angka penjualan pada hari stok habis akan disangka "permintaan rendah", padahal permintaannya tidak pernah terlihat.

**Dataset utama — [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)** (Dingdong Inc., 2025; CC BY 4.0):

| Properti | Nilai |
|---|---|
| Volume | 4,5 juta baris (train) + 350 ribu (eval) |
| Cakupan | 898 toko, 18 kota, 863 SKU perishable, 90 hari |
| Granularitas | **harian** (satu baris = satu toko-produk-hari) |
| Sinyal kunci | `hours_stock_status` — status stockout **per jam** dalam tiap hari |
| Lisensi | CC BY 4.0 — komersial & derivative diizinkan, sudah dipseudonimkan (tanpa PII) |

**Dataset acuan kedua — [Retail Store Inventory Forecasting Dataset](https://www.kaggle.com/datasets/anirudhchauhan/retail-store-inventory-forecasting-dataset)** (Kaggle): dipakai **hanya** sebagai acuan angka stok yang wajar, karena dataset utama tidak punya kolom stok. Hasil pemakaiannya ternyata jauh lebih terbatas dari rencana — dibahas jujur di **§5.4**.

**Verifikasi skema, bukan asumsi.** Rencana awal kami menyebut data ini "hourly, perlu diagregasi ke harian". Setelah membaca *dataset card* dan paper ([arXiv:2505.16319](https://arxiv.org/abs/2505.16319)), ternyata **data sudah harian**; array 24 elemen adalah rincian *di dalam* satu baris harian. PRD kami koreksi sebelum satu baris kode preprocessing ditulis.

### 4.2 Preprocessing: Memulihkan Permintaan yang Tersensor

Inti ilmiah dataset ini adalah **censored demand**: penjualan saat stok habis **bukan** permintaan sebenarnya. Melatih model langsung di `sale_amount` mentah akan membuatnya sistematis meremehkan permintaan justru pada SKU yang paling sering kehabisan stok — SKU yang paling butuh dibantu.

Alur kami ([`model/training/preprocessing.py`](model/training/preprocessing.py)):

**Langkah 1 — Membuktikan arah encoding stockout.**
*Dataset card* menyebut `hours_stock_status` sebagai "hourly out-of-stock status" tanpa menjelaskan `1` berarti apa. Alih-alih menebak, kami memakai kolom lain sebagai kunci jawaban: `stock_hour6_22_cnt` yang didefinisikan eksplisit sebagai *jumlah jam out-of-stock antara 06:00–22:00*. Dengan mencocokkan hitungan bit di jendela itu:

| Hipotesis | Kecocokan |
|---|---|
| bit 1 = stockout | **100,0%** |
| bit 0 = stockout | 2,84% |

Dikonfirmasi silang: rata-rata penjualan saat bit=1 adalah 0,005 vs 0,055 saat bit=0 — **11× lebih rendah**, konsisten dengan kondisi kehabisan stok. Pipeline kami **menolak berjalan** (raise) bila kecocokan ini turun di bawah 99%, agar perubahan diam-diam di sumber tidak lolos menjadi data rusak.

**Langkah 2 — Koreksi proporsional.**
- Stockout ≥ 12 dari 16 jam buka → baris **dibuang** (censoring terlalu berat untuk dikoreksi andal).
- Stockout 1–11 jam → permintaan dikoreksi naik proporsional terhadap jam yang tersedia.
- Tanpa stockout → tidak diubah.

*Keterbatasan yang kami akui:* koreksi ini mengasumsikan laju permintaan konstan sepanjang jam buka. Asumsi itu naif — data menunjukkan penjualan tidak rata sepanjang hari. Kami memilihnya karena transparan dan bisa diaudit; metode yang lebih benar (mis. Expectation-Maximization atau *survival analysis*) kami catat sebagai pekerjaan lanjutan.

**Langkah 3 — Sintesis atribut yang tidak ada di sumber.**
Dataset tidak punya `stok_saat_ini` maupun `sisa_umur_simpan_hari`, dan **tidak punya nama produk maupun nama kategori** (hanya ID numerik). Ketiganya kami turunkan dari sinyal yang ada, bukan diarang acak:

| Atribut | Cara diturunkan |
|---|---|
| `sisa_umur_simpan_hari` | Skor perishability per kategori = volatilitas penjualan + frekuensi stockout, di-rank jadi persentil → tier 1–3 / 4–7 / 8–21 hari / non-perishable |
| `stok_saat_ini` | rata-rata permintaan 7 hari terakhir × *days-of-cover*, dengan days-of-cover bergantung pada frekuensi stockout historis SKU (§5.4) |
| `nama_produk` | Label dari ID kategori (`Produk 4-28-142`) — **sengaja tidak dikarang** menjadi nama Indonesia agar tidak terkesan data asli |

### 4.3 Alur Pengembangan Model

Kami menempuh tiga tahap berurutan, masing-masing harus mengalahkan tahap sebelumnya untuk dilanjutkan:

**Tahap 1 — Baseline.** Sebelum menyentuh AI, kami mengukur dua metode naif: *moving average 7 hari* (ma7) dan *same-day-last-week* (snaive7). Ini bukan formalitas — tanpa baseline, angka model apa pun tidak bermakna.

**Tahap 2 — Zero-shot.** Chronos-T5-mini (Amazon, 20M parameter) tanpa pelatihan apa pun, untuk memisahkan "kemampuan bawaan model pretrained" dari "kontribusi fine-tuning kami". Banyak proposal melewatkan pembanding ini; tanpanya, seluruh keunggulan model bisa diklaim sebagai hasil kerja tim padahal bukan.

**Tahap 3 — Fine-tuning** ([`model/training/finetune_chronos.py`](model/training/finetune_chronos.py)):

| Parameter | Nilai | Alasan |
|---|---|---|
| Data | 100 toko → 3.093 deret → ~30k jendela geser | Jendela geser (64 hari → 7 hari) sebagai augmentasi |
| Horizon | **7** (bukan 64 bawaan Chronos) | Fine-tune diarahkan ke horizon yang benar-benar dipakai produk |
| Konfigurasi | lr 1e-4, 3 epoch, ~3.600 step, batch 32 | Hasil sapuan (§5.3) |
| Waktu latih | ~4 menit, GPU laptop tunggal (RTX 4050) | Tidak butuh GPU credit panitia maupun cloud |
| Anti-kebocoran | 7 hari terakhir tiap deret **dipotong** dari data latih | Jendela itu persis yang dipakai evaluasi |

**Mengapa loop training sendiri, bukan skrip resmi Chronos?** Skrip resmi mewajibkan konversi ke format Arrow GluonTS, file config YAML, dependensi tambahan, dan berada di luar paket pip (repo harus di-clone). Loop kami memakai API tokenizer publik yang sama persis, tapi cukup satu file, tanpa dependensi ekstra, dan **bisa dibaca juri langsung di repo ini**.

### 4.4 Rule Engine: Tempat Ramalan Menjadi Keputusan

Model hanya menghasilkan angka. Yang mengubahnya menjadi saran adalah *rule engine* deterministik ([`backend/app/rule_engine.py`](backend/app/rule_engine.py)) — **terpisah tegas dari model**, murni Python, tanpa jaringan saraf, sehingga bisa diaudit baris demi baris.

Notasi: `F` = ramalan permintaan harian, `S` = stok saat ini, `L` = sisa umur simpan, `H` = horizon (7 hari).

```
Horizon efektif : L' = min(H, L)          ← inti pembeda produk ini
Permintaan efektif: F_eff = F × L'
Stok pengaman   : B = z × σ_e             (z = 1,28 ≈ service level 90%)

S < F_eff − B  → Tambah order  X = ⌈F_eff − S + B⌉
S > F_eff + B  → Kurangi order X = ⌈S − F_eff − B⌉
|S − F_eff| ≤ B → Stok aman
```

Baris `L' = min(H, L)` adalah gagasan inti produk: untuk roti bersisa umur 4 hari, yang relevan bukan permintaan 7 hari, melainkan **berapa yang realistis terjual sebelum barangnya rusak**. Di situlah lahir rekomendasi "kurangi order — risiko kadaluarsa" yang tidak dihasilkan tool forecasting generik.

`σ_e` (deviasi error ramalan) diambil dari lebar interval prediksi model — jadi **model tidak hanya memberi titik ramalan, tapi juga ketidakpastiannya**, dan ketidakpastian itu langsung menentukan besar stok pengaman. SKU yang sulit diramal otomatis mendapat buffer lebih tebal.

Keluaran diterjemahkan ke kalimat lewat **template**, bukan LLM generatif — agar setiap kalimat bisa ditelusuri ke angka pembentuknya, dan tidak ada risiko halusinasi pada saran yang menyangkut uang orang.

### 4.5 Alur Integrasi Model ke Environment Kode

```
┌──────────────┐  HTTP multipart   ┌────────────────────────────────┐
│  Frontend    │ ────────────────► │  Backend (FastAPI)             │
│  (Next.js)   │ ◄──────────────── │                                │
│  1 halaman   │    JSON           │  validation.py  (kontrak CSV)  │
└──────────────┘                   │        ↓                       │
                                   │  forecasting.py (interface)    │
                                   │    ├── NaiveForecaster         │
                                   │    └── ChronosForecaster ◄── bobot
                                   │        ↓                       │
                                   │  rule_engine.py (deterministik)│
                                   └────────────────────────────────┘
Offline (di luar runtime):
  finetune_chronos.py → checkpoint → HuggingFace Hub → ditanam saat docker build
```

**Keputusan integrasi yang menentukan:**

1. **Satu interface, dua implementasi.** `forecasting.py` mendefinisikan kontrak `Forecaster`; baseline dan Chronos mengimplementasikannya. Menukar model = mengganti satu env var, **nol perubahan** di rule engine maupun frontend. Ini yang membuat frontend dan backend bisa dibangun paralel dengan baseline sementara model masih dilatih.

2. **Bobot ditanam saat `docker build`, bukan diunduh saat start.** Checkpoint (79 MB) terlalu besar untuk git, jadi dititipkan di HuggingFace Hub. Namun mengunduhnya saat container start berarti **reproducibility bergantung pada jaringan penguji**. Karena itu `Dockerfile` mengunduhnya saat build dan memanggangnya ke image. Terbukti: container berjalan dengan `--network none`.

3. **Tidak ada fallback diam-diam.** Bila bobot gagal dimuat, backend **gagal keras saat startup**. Fallback otomatis ke baseline akan membuat penguji mengira sedang melihat hasil AI padahal moving average — itu menyesatkan, bukan ketahanan.

4. **UI selalu menyebut forecaster yang dipakai.** Ringkasan hasil memuat *"Forecast memakai Chronos-T5-mini yang di-fine-tune…"* atau peringatan bila baseline yang aktif.

5. **torch CPU-only di image** (~250 MB vs ~2,5 GB wheel CUDA) — penguji tidak punya GPU.

### 4.6 Kontrak Input & Penanganan Error

Karena alurnya satu input → satu output, **menangani file yang tidak sempurna adalah bagian inti produk**, bukan kasus pinggiran:

| Kondisi | Perilaku |
|---|---|
| Kolom wajib hilang | File ditolak, pesan menyebut **kolom mana** |
| Format tanggal salah | File ditolak, pesan menyebut **baris ke berapa** |
| Nilai negatif / duplikat | Baris di-skip, jumlahnya dilaporkan di ringkasan |
| Riwayat < 14 hari | SKU tetap muncul dengan status *"data belum cukup"* — **tidak dihilangkan diam-diam** |
| Melebihi 200 SKU / 5 MB | Ditolak dengan pesan yang menyebut batasnya |

Semua pesan berbahasa Indonesia dan langsung ditampilkan apa adanya ke pengguna — tidak ada *stack trace* yang bocor ke layar.

---

## 5. Proses Iteratif: Empat Keputusan yang Kami Revisi

Bagian ini memuat kesalahan kami sendiri. Kami menaruhnya di badan proposal, bukan lampiran, karena inilah bagian paling jujur dari proses pengembangan — dan tiap kesalahan hanya terbongkar karena kami **mengukur**, bukan mengasumsikan.

### 5.1 Bug jam tutup: koreksi permintaan menggelembung hingga 16×

**Yang kami tulis semula:** hitung jam stockout dari seluruh 24 jam.

**Yang data tunjukkan:** bit di luar jam buka (00–05, 22–23) mayoritas bernilai *stockout* — wajar, toko tutup dan belum restock. Menghitung 24 jam membuat rata-rata jam stockout menjadi **5,88** (seharusnya **3,10**), dan **9,7% baris** mendapat "jam buka ≤ 0" lalu ter-*clip* menjadi 1 → **faktor koreksi 16×**. Permintaan digelembungkan besar-besaran, diam-diam.

**Revisi:** hitungan dibatasi ke jendela jam buka 06–22. Faktor koreksi maksimum turun dari 16× menjadi **3,2×**. Dikunci oleh regression test `test_jam_tutup_malam_tidak_memicu_koreksi`.

**Pelajaran:** bug ini **tidak mungkin** ketahuan dari data sintetik buatan sendiri — data sintetik kami menganggap toko buka 24 jam. Hanya data nyata yang punya "jam tutup".

### 5.2 Skala penjualan: `.round()` yang hampir menghapus seluruh data

**Yang kami asumsikan:** `sale_amount` adalah hitungan unit.

**Yang data tunjukkan:** median penjualan harian per SKU hanya **0,66**, dan nilainya bukan kelipatan 0,1 (0,07 / 0,14 / 0,17). *Dataset card* mengonfirmasi: *"daily sales amount after **global normalization** (multiplied by a specific coefficient)"*. Membulatkan langsung ke integer sesuai kontrak kami akan mengolapskan hampir seluruh hari menjadi 0 atau 1 — datanya musnah.

**Revisi:** karena koefisien sumber bersifat **global** (satu konstanta), mengalikan ulang dengan konstanta global kami sendiri tidak mengubah struktur relatif apa pun. Dipakai skala ×20 (median menjadi ~13–18 unit/hari, wajar untuk warung), dan pembulatan dilakukan **sekali saja** di ujung pipeline.

**Yang kami akui:** skala absolutnya adalah keputusan presentasi, bukan klaim tentang satuan asli.

### 5.3 Dua kali tertipu derau saat menyetel learning rate

**Percobaan pertama:** lr 1e-4 → WAPE 0,573; lr 3e-5 → 0,574; lr 1e-5 → 0,565. Kesimpulan: **lr 1e-5 terbaik**, dan hipotesis "lr tinggi merusak pengetahuan pretrained" terbukti.

**Kesimpulan itu salah.** Chronos-T5 meramal dengan **menyampel** banyak jalur acak lalu mengambil kuantil — hasilnya stokastik. Checkpoint **yang sama** memberi WAPE 0,565 dan 0,577 pada dua run berbeda. Seluruh perbedaan antar-learning-rate berada **di dalam derau itu**.

**Revisi:** seed ditetapkan, `num_samples` dinaikkan ke 100, lalu **lantai derau diukur** — checkpoint sama, 4 seed berbeda:

| seed | 1 | 42 | 123 | 777 |
|---|---|---|---|---|
| WAPE micro | 0,512 | 0,512 | 0,513 | 0,514 |

Derau **±0,002 (±0,2%)**. Dengan angka itu, klaim yang boleh dibuat menjadi tegas:

| Perbandingan | Selisih | Vonis |
|---|---|---|
| Fine-tuned vs ma7 | 0,005 (~2,5× derau) | **Nyata**, walau kecil |
| lr 3e-5 vs lr 1e-4 | 0,000 | **Tidak diklaim** — di dalam derau |
| lr 5e-6 vs terbaik | 0,023 | Nyata lebih buruk |
| 3 epoch vs 8 epoch | 0,003 | +0,6% dengan 2,7× waktu latih → tidak sepadan |

**Pelajaran:** sapuan hyperparameter tanpa mengukur lantai derau tidak bisa dibedakan dari kebetulan. Urutan "pemenang" kami berubah setelah derau dikendalikan.

### 5.4 Dataset acuan yang ternyata tidak layak dipakai

**Rencana semula (tertulis di PRD):** pakai Kaggle *Retail Store Inventory Forecasting Dataset* untuk meng-anchor angka `stok_saat_ini`.

**Yang pengukuran tunjukkan** ([`calibrate_days_of_cover.py`](model/training/calibrate_days_of_cover.py)):

| Ukuran | Nilai |
|---|---|
| Days-of-cover per SKU | median 2,02, **std hanya 0,051** |
| Per kategori | Groceries 2,02 · Toys 2,00 · Electronics 2,01 · Furniture 2,00 · Clothing 2,00 |

Keseragaman sesempurna itu mustahil di ritel nyata — `Inventory Level` di sana jelas **digenerate dengan aturan tetap** (~2× penjualan harian). Sebaran datarnya adalah artefak generator, bukan perilaku ritel.

**Dan memaksakannya merusak produk.** Saat konstanta di-anchor absolut ke rentang acuan (0,5–3,5 hari), cover selalu di bawah horizon 7 hari → **100% rekomendasi menjadi "tambah order", 0 "kurangi order"** — cabang *risiko kadaluarsa*, yang merupakan pembeda utama produk ini, tidak pernah tereksekusi sama sekali.

**Revisi:** acuan dipakai **hanya untuk rasio sebaran relatifnya** (p5/median = 0,27; p95/median = 1,75 — bagian ini masih informatif), sedangkan titik tengahnya di-anchor ke **siklus order persona** (toko kelontong order mingguan → 7 hari). Variasi antar-SKU tetap diturunkan dari sinyal stockout **nyata** FreshRetailNet.

Hasilnya sehat: days-of-cover median 7,8 (rentang 0,7–20,9); campuran rekomendasi 43% aman / 38% kurangi / 19% tambah.

**Yang kami akui terus terang:** meng-anchor ke siklus order adalah **pilihan desain, bukan temuan empiris**. Tidak ada dataset yang membuktikan warung Indonesia memegang tepat seminggu stok. Yang bisa kami pertanggungjawabkan adalah alasannya dan transparansinya — konstanta itu ada di satu tempat dan mudah diganti bila tim menemukan sumber yang lebih baik.

### 5.5 Bonus: metrik kami sendiri hampir menipu kami

Kami sempat menyimpulkan model **"10% lebih baik dari baseline"**. Angka itu berasal dari rata-rata WAPE per SKU (**macro**). Dengan WAPE **definisi baku** (micro: `Σ|e| / Σ|y|`, terbobot volume), baseline justru sempat menang.

Penyebabnya terukur: seluruh keunggulan macro datang dari **10% SKU bervolume terkecil** — di situ WAPE ma7 meledak ke 1,321 sementara Chronos 0,765. Padahal SKU-SKU itu hanya **2,5% dari volume total**, tapi macro-average memberinya bobot 10%, setara SKU besar.

Seandainya klaim itu lolos ke proposal dan juri menghitung ulang dengan WAPE standar, kredibilitas seluruh dokumen ini runtuh. Sekarang `metrics.agregat_lintas_sku()` **selalu** melaporkan kedua agregasi berdampingan, dan setiap klaim wajib menyebut agregasi yang dipakai.

Sisi baiknya, temuan ini justru melahirkan argumen produk yang lebih kuat — lihat §6.2.

---

## 6. Hasil dan Keterbatasan

### 6.1 Angka

Evaluasi: 184 store-SKU, horizon 7 hari, *time-based split* (7 hari terakhir sebagai test), seed 42, num_samples 100. Split identik untuk semua model.

| Model | MASE | WAPE macro | **WAPE micro** | **MAE** |
|---|---|---|---|---|
| snaive7 | 1,196 | 0,782 | 0,608 | 18,31 |
| **ma7 (baseline)** | **0,949** | 0,632 | 0,517 | 15,59 |
| Chronos zero-shot | 0,973 | 0,569 | 0,520 | 15,66 |
| **Chronos fine-tuned** | 0,964 | **0,556** | **0,512** | **15,44** |

**Pembacaan jujur:**

- Model fine-tuned **menang atas baseline** pada WAPE (kedua agregasi) dan MAE — selisih ~1%, sekitar 2,5× lantai derau, jadi **nyata tapi kecil**.
- Model **kalah pada MASE** (0,964 vs 0,949).
- Fine-tuning memberi perbaikan **konsisten** atas zero-shot (0,520 → 0,512). Ini bukti bahwa fine-tuning kami memberi nilai tambah — tapi **sebagian besar kemampuan berasal dari bobot pretrained Amazon, bukan dari kerja kami**.

Kami **tidak** menyebut ini terobosan. Permintaan fresh grocery per store-SKU memang sangat bising: median hanya ~18 unit/hari dengan simpangan baku 41,8. WAPE baseline 0,517 berarti tebakan naif meleset ~52% dari total unit — problemnya memang sesulit itu.

### 6.2 Di mana nilai model sebenarnya

Temuan macro-vs-micro (§5.5) mengungkap hal yang lebih berguna daripada angka agregat:

| Segmen | WAPE Chronos | WAPE ma7 |
|---|---|---|
| 10% SKU bervolume terkecil | **0,765** | 1,321 |

Pada SKU lambat, moving average menjadi tidak stabil — beberapa hari nol lalu satu lonjakan membuat rata-ratanya melompat. Chronos jauh lebih tenang di sana. Dan **justru di SKU lambat itulah intuisi pemilik warung paling sering meleset**: barang yang laku tiap hari sudah hafal di luar kepala; barang yang laku dua-tiga hari sekali itulah yang salah kulak.

Ini argumen produk yang lebih jujur dan lebih tahan diperiksa daripada klaim akurasi agregat.

### 6.3 Kinerja (diukur di CPU, lingkungan penguji)

| Beban | CPU | GPU |
|---|---|---|
| 12 SKU (dataset demo) | **0,8 detik** | 0,1 detik |
| 184 SKU | **7,9 detik** | 2,0 detik |
| 200 SKU (batas atas) | ~8,5 detik | ~2,2 detik |

Kami mengukurnya di CPU karena **itulah yang dijalankan penguji** — mengutip kecepatan GPU akan menyesatkan. Dua bug kinerja ditemukan di proses ini: inference dipanggil per-SKU (18,3 detik → 7,9 detik setelah *batching*), dan kerja CPU berat dijalankan di dalam `async def` sehingga membekukan *event loop* (dipindahkan ke threadpool).

### 6.4 Keterbatasan yang kami akui

1. **Domain shift belum diuji.** Model dilatih di data *fresh grocery* Tiongkok. Generalisasi ke toko kelontong Indonesia **belum terbukti** — kami tidak punya datanya. Ini keterbatasan terbesar produk ini.
2. **Stok & umur simpan adalah sintesis**, bukan pengukuran. Diturunkan dari sinyal nyata, tapi tetap sintesis.
3. **Koreksi censoring naif** (laju permintaan konstan per jam).
4. **Keunggulan atas baseline tipis** (~1%).
5. **Skala penjualan arbitrer** — sumbernya sudah dinormalisasi global oleh penerbitnya.
6. **Belum ada uji dengan pengguna sungguhan.** Kami belum pernah menyodorkan produk ini ke pemilik warung.

### 6.5 Rencana pengembangan (Babak Final)

| Prioritas | Rencana |
|---|---|
| Tinggi | Uji ke data & pengguna UMKM Indonesia sungguhan — menutup keterbatasan #1 dan #6 |
| Tinggi | Koreksi censoring berbasis EM/survival, menggantikan asumsi laju konstan |
| Sedang | Lapisan LLM untuk narasi rekomendasi yang lebih luwes (arsitektur sudah disiapkan untuk ini) |
| Sedang | Chronos-Bolt (250× lebih cepat) bila batas SKU dinaikkan |

---

## 7. Business Value dan Governance

### 7.1 Kelayakan Adopsi

**Model bisnis** — SaaS langganan dengan harga yang masuk akal untuk warung (kisaran puluhan ribu rupiah/bulan), bukan lisensi ERP. Jalur distribusi paling realistis adalah **kemitraan dengan penyedia POS/kasir digital** (Moka, Pawoon, dan sejenisnya) — mereka sudah memegang data penjualan dan kepercayaan pemilik toko; StokCerdas menjadi fitur bernilai tambah, bukan aplikasi lain yang harus dipasang.

**Hambatan adopsi yang jujur:** UMKM yang benar-benar belum punya catatan digital **tidak bisa memakai produk ini** — dan itu porsi terbesar pasar. Kami tidak berpura-pura menjawab seluruh pasar UMKM; target kami spesifik: yang sudah semi-digital.

**Biaya operasional** rendah: model 20M parameter berjalan di CPU, tanpa GPU inference.

### 7.2 Governance dan AI yang Bertanggung Jawab

| Prinsip | Wujud konkret di produk |
|---|---|
| **Transparansi** | Setiap rekomendasi menyertakan alasan berisi angka pembentuknya. Tidak ada kotak hitam yang menyuruh "order 84 unit" tanpa penjelasan |
| **Kejujuran sumber** | UI selalu menyebut forecaster mana yang dipakai; tiap dataset demo membawa keterangan apakah ia **data nyata atau ilustrasi**, agar angka buatan tidak disangka hasil pengukuran |
| **Manusia yang memutuskan** | Footer menyatakan tegas: *"Rekomendasi bersifat estimasi — keputusan akhir tetap di tangan Anda."* Sistem menyarankan, tidak memesan otomatis |
| **Kerendahan hati** | *Model card* publik memuat keterbatasan model apa adanya, termasuk bahwa keunggulannya kecil |
| **Privasi** | Dataset sumber sudah dipseudonimkan (tanpa PII). Produk tidak menyimpan data pengguna — tidak ada database, file diproses lalu dilupakan |
| **Lisensi** | FreshRetailNet-50K CC BY 4.0 — atribusi dicantumkan di README, model card, dan proposal ini |

**Risiko yang kami sadari:** rekomendasi yang salah bisa merugikan pemilik toko secara finansial. Mitigasi kami berlapis: stok pengaman yang melebar otomatis pada SKU yang sulit diramal, status *"data belum cukup"* alih-alih menebak, alasan yang selalu ditampilkan agar pengguna bisa menilai sendiri masuk akal atau tidak, dan disclaimer yang tidak disembunyikan.

---

## 8. Kesimpulan

StokCerdas mengubah pertanyaan mingguan pemilik warung — *"kulak apa, berapa?"* — menjadi rekomendasi per produk yang beralasan, dengan risiko kadaluarsa ikut diperhitungkan. Sistemnya berjalan penuh secara lokal lewat `docker compose up` dalam hitungan detik, tanpa internet.

Yang membedakan pendekatan kami bukan angka akurasinya — **keunggulan model atas moving average sederhana hanya ~1%, dan kami mengatakannya terus terang**. Yang kami tawarkan adalah:

1. **Lapisan keputusan, bukan lapisan grafik.** Horizon efektif `min(7 hari, sisa umur simpan)` melahirkan rekomendasi "kurangi order — risiko kadaluarsa" yang tidak dihasilkan tool forecasting generik.
2. **Nilai di ekor panjang.** Model unggul jauh pada SKU lambat (WAPE 0,77 vs 1,32) — persis segmen tempat intuisi pemilik toko paling sering meleset.
3. **Proses yang bisa diperiksa.** Empat keputusan kami revisi karena data membuktikan kami keliru — dua bug yang hanya muncul di data nyata, satu sapuan hyperparameter yang ternyata mengejar derau, dan satu dataset acuan yang ternyata terlalu sintetik untuk dipakai. Semuanya terdokumentasi lengkap dengan angkanya.

Kami memilih melaporkan keterbatasan dengan jelas ketimbang membesar-besarkan hasil. Sistem rekomendasi yang menyangkut modal orang lain hanya layak dipercaya kalau pembuatnya jujur tentang apa yang belum diketahuinya — dan yang paling belum kami ketahui adalah bagaimana model ini bekerja di warung Indonesia sungguhan. Itulah pekerjaan pertama kami di Babak Final.

---

## Daftar Pustaka

1. Wang, Y., Gu, J., Long, L., Li, X., Shen, L., Fu, Z., Zhou, X., & Jiang, X. (2025). *FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail*. arXiv:2505.16319. https://arxiv.org/abs/2505.16319
2. Dingdong Inc. (2025). *FreshRetailNet-50K Dataset*. HuggingFace. Lisensi CC BY 4.0. https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K
3. Ansari, A. F., et al. (2024). *Chronos: Learning the Language of Time Series*. arXiv:2403.07815. https://arxiv.org/abs/2403.07815
4. Chauhan, A. *Retail Store Inventory Forecasting Dataset*. Kaggle. https://www.kaggle.com/datasets/anirudhchauhan/retail-store-inventory-forecasting-dataset
5. Hyndman, R. J., & Koehler, A. B. (2006). *Another look at measures of forecast accuracy*. International Journal of Forecasting, 22(4), 679–688.
6. Kementerian Koperasi dan UKM RI. *Kontribusi UMKM terhadap PDB (61,97%) dan penyerapan tenaga kerja (97%)*. Diakses 17 Juli 2026. https://linkumkm.id/news/detail/12404/sumbang-61-97-ke-pdb-umkm-serap-97-tenaga-kerja.html
7. Kementerian PPN/Bappenas (2021). *Laporan Kajian Food Loss and Waste di Indonesia — Pembangunan Rendah Karbon*. https://lcdi-indonesia.id/wp-content/uploads/2021/06/Report-Kajian-FLW-FINAL-4.pdf
8. Kementerian Koordinator Bidang Perekonomian RI. *Publikasi UMKM naik kelas dan kontribusi ekspor*. https://www.ekon.go.id/publikasi/detail/6152/pemerintah-dorong-umkm-naik-kelas-tingkatkan-kontribusi-terhadap-ekspor-indonesia

### Sitasi dataset (wajib per lisensi CC BY 4.0)

```bibtex
@article{2025freshretailnet-50k,
  title={FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for
         Latent Demand Recovery and Forecasting in Fresh Retail},
  author={Yangyang Wang, Jiawei Gu, Li Long, Xin Li, Li Shen, Zhouyu Fu,
          Xiangjun Zhou, Xu Jiang},
  year={2025}
}
```

---

## Lampiran A — Reproduksi Hasil

Seluruh angka di proposal ini dapat direproduksi dari repositori:

```bash
# 1. Menjalankan produk (yang dilakukan penguji)
docker compose up --build          # → http://localhost:3000

# 2. Preprocessing data nyata
cd model/training
python preprocessing.py ../data_work/train.parquet --max-stores 20 --max-sku 40 \
       --out ../../data/preprocessed_real.csv

# 3. Angka baseline (§6.1)
python baseline_eval.py ../../data/preprocessed_real.csv

# 4. Kalibrasi dataset acuan (§5.4)
python calibrate_days_of_cover.py ../data_work/retail_store_inventory.csv

# 5. Fine-tuning (§4.3) — butuh GPU, ~4 menit
python finetune_chronos.py ../data_work/train.parquet --max-stores 100 \
       --epochs 3 --lr 1e-4

# 6. Evaluasi + lantai derau (§5.3, §6.1)
python eval_chronos.py ../../data/preprocessed_real.csv \
       --checkpoint ../checkpoints/chronos-finetuned --seed 42 --num-samples 100
```

## Lampiran B — Struktur Repositori

```
frontend/            Next.js — satu halaman: unggah → hasil
backend/
  app/
    validation.py    kontrak & pembersihan CSV
    forecasting.py   interface Forecaster + baseline naive
    chronos_forecaster.py  model fine-tuned
    rule_engine.py   business logic deterministik
    config.py        seluruh parameter statis di satu tempat
  tests/             26 test
model/training/      preprocessing, fine-tuning, evaluasi, kalibrasi
data/demo/           2 dataset demo (data nyata + ilustrasi)
docker-compose.yml   dua service; bobot ditanam saat build
```
