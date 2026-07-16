# PRD — StokCerdas (nama sementara)
### Sistem Rekomendasi Pengadaan Stok Berbasis Forecasting AI untuk UMKM Retail
**Kompetisi:** AIC COMPFEST 18 — Tema *AI for the Backbone of the Economy*
**Area:** Smart Commerce (Toko & Pasar), bersinggungan dengan Smart Logistics (level gudang toko)
**Status dokumen:** Draft v2 (16 Juli 2026) — untuk internal tim, jadi basis proposal PDF

---

## 1. Ringkasan Eksekutif

StokCerdas adalah sistem yang memprediksi permintaan (demand) tiap SKU untuk 7–14 hari ke depan menggunakan model forecasting yang di-fine-tune di atas data penjualan retail, lalu membandingkannya dengan stok saat ini dan sisa umur simpan produk melalui rule engine, untuk menghasilkan rekomendasi pengadaan stok dalam bahasa natural (mis. "Kurangi order Produk X sebanyak 12 unit minggu ini — stok saat ini masih 40% dari proyeksi permintaan, risiko lewat tanggal kadaluarsa").

Masalah yang diselesaikan: pelaku UMKM retail/pasar sering melakukan pengadaan stok berdasarkan intuisi, sehingga terjadi overstock (barang rusak/kadaluarsa, modal terkunci) atau understock (kehilangan penjualan). Ini relevan langsung dengan sub-tema **Smart Commerce**.

## 2. Latar Belakang & Masalah

- UMKM retail (toko kelontong, minimarket independen, pasar tradisional yang sudah semi-digital) umumnya tidak punya alat bantu forecasting — keputusan order stok dilakukan manual berdasarkan pengalaman pemilik.
- Dampak: (a) barang cepat rusak/kadaluarsa karena over-order, (b) kehabisan stok saat permintaan naik, (c) modal kerja tertahan di stok yang salah alokasi.
- Solusi existing (ERP retail besar) terlalu mahal/kompleks untuk skala UMKM, dan jarang punya lapisan rekomendasi yang actionable dalam bahasa awam.
- **Skala masalah (konteks urgensi — verifikasi angka terbaru saat menulis proposal):** UMKM menyumbang ±61% PDB Indonesia dan menyerap ±97% tenaga kerja (Kemenkop UKM). Studi Bappenas (2021) memperkirakan food loss & waste Indonesia mencapai 23–48 juta ton/tahun dengan kerugian ekonomi Rp213–551 triliun/tahun — sebagian di antaranya terjadi di tingkat ritel akibat salah kelola stok barang mudah rusak. Angka-angka ini menjadi dasar argumen "urgensi masalah" di rubrik Orisinalitas & Dampak Sosial (20%).

## 3. Relevansi dengan Tema & Kriteria Penilaian

| Aspek | Bagaimana produk ini menjawab |
|---|---|
| Smart Commerce | Membantu keputusan operasional di titik toko/pasar (pengadaan stok) — bukan produksi/distribusi skala besar |
| Orisinalitas (20%) | Fokus pada *actionable recommendation* (bukan cuma angka forecast), dikombinasikan dengan constraint umur simpan produk — jarang ada di tool forecasting generik |
| Implementasi Teknologi (25%) | Core inference bersih: satu model forecasting fine-tuned + rule engine deterministik, arsitektur AI/BE/FE terpisah |
| Relevansi Tema (10%) | Langsung menjawab "inefisiensi produksi/distribusi/dagang" di titik commerce |
| Kesiapan MVP (15%) | Non-Goals (§5) & Out of Scope (§16) dikunci persis pada batasan MVP rulebook — tidak overbuilt/underbuilt; arsitektur modular ([tech-stack.md](tech-stack.md)) siap dikembangkan di Babak Final tanpa perombakan total |
| Video Promosi (15%) | Direncanakan eksplisit sejak awal, bukan sisa waktu — lihat §15.2; storytelling masalah→solusi dengan angka dari §2, bahasa lugas untuk stakeholder non-teknis |
| Kualitas Proposal (15%) | Keputusan teknis di PRD ini (pemilihan dataset §8, pemisahan rule engine §10, kriteria sukses model §9) ditulis sebagai proses iteratif reflektif — lengkap dengan alternatif yang ditolak dan alasannya, bukan sekadar deskripsi fitur |
| Business Value & Governance (bonus 3,5%) | Proposal menyertakan bagian singkat model bisnis (mis. SaaS langganan terjangkau untuk UMKM) + catatan governance: transparansi alasan rekomendasi, data pseudonim (§8.1), limitasi model diakui eksplisit |
| AIC Talks (bonus 1,5%) | Seluruh tim hadir & mengisi presensi AIC Talks 25 Juli 2026 — sudah dijadwalkan di roadmap §14 |

## 4. Target Pengguna

**Primary persona:** Pemilik/pengelola toko retail kecil-menengah atau pasar semi-digital yang sudah punya catatan penjualan digital sederhana (kasir POS, spreadsheet, atau aplikasi kasir seperti Moka/Pawoon), dengan 20–200 SKU aktif, termasuk produk dengan umur simpan terbatas (makanan, minuman, FMCG).

**Bukan target (untuk MVP ini):** enterprise retail dengan ribuan SKU multi-gudang, atau bisnis tanpa data historis penjualan sama sekali.

## 5. Tujuan Produk (Goals)

1. Memberikan rekomendasi pengadaan stok per SKU yang actionable dan dalam bahasa natural, bukan sekadar angka.
2. Menunjukkan model forecasting yang benar-benar di-fine-tune di atas data sendiri (memenuhi Ketentuan Khusus #10 rulebook).
3. Arsitektur bersih dan reproducible: `docker compose up` → aplikasi jalan lokal sesuai README.

### Non-Goals (untuk tahap Penyisihan — deliberate, bukan kelalaian)

Berikut **sengaja tidak dikerjakan** di tahap ini, sesuai batasan ruang lingkup MVP di rulebook (bagian "Ketentuan Batasan Ruang Lingkup MVP"):

- Dashboard analitik lanjutan, autentikasi multi-user, atau halaman riwayat penggunaan.
- Background job / pipeline pencatatan data otomatis / database terdistribusi.
- Auto-tuning model saat runtime, skrip bulk-testing, atau feedback loop otomatis.
- Lapisan LLM tambahan untuk narasi "flashy" (Pendekatan 2 dari diskusi awal) — didokumentasikan sebagai *future work* untuk Babak Final, bukan bagian MVP Penyisihan.

## 6. Alur Pengguna Utama (Single Input → Single Output)

Sesuai batasan FE wajib: satu input dari user, satu output dari AI.

```
1. User membuka halaman utama.
2. User upload 1 file CSV (riwayat penjualan per SKU + stok saat ini + tanggal kadaluarsa/shelf life)
   ATAU memilih salah satu dataset demo yang sudah disediakan (fallback jika user tidak punya file).
3. User klik "Buat Rekomendasi".
4. Sistem menampilkan output: daftar rekomendasi per SKU
   (nama produk, forecast permintaan 7–14 hari, stok saat ini, rekomendasi aksi + alasan singkat).
```

Tidak ada state lanjutan (tidak ada halaman riwayat, tidak ada login). Satu request sinkron: upload → proses → tampilkan hasil.

## 7. Functional Requirements

### 7.1 Frontend
- Single page: form upload CSV (atau pilih dataset demo) + tombol submit.
- Area hasil: list/table card berisi rekomendasi per SKU, dengan indikator visual sederhana (misal warna: kurangi order / tambah order / stok aman).
- Loading state saat backend memproses (durasi harus singkat karena inference sinkron).
- Tidak perlu: routing multi-halaman kompleks, auth, riwayat submission.

### 7.2 Backend
- Satu endpoint sinkron utama, misal `POST /api/recommendations`:
  - Terima file CSV.
  - Validasi skema minimal (kolom wajib: `sku_id`, tanggal, `qty_terjual`, `stok_saat_ini`, `sisa_umur_simpan_hari` — opsional untuk produk non-perishable).
  - Panggil modul inference forecasting (model sudah di-load, parameter statis).
  - Jalankan rule engine di atas hasil forecast + stok + shelf life.
  - Kembalikan JSON: list rekomendasi per SKU.
- Tidak ada job queue/worker asinkron — semua diproses dalam satu request-response cycle.

### 7.3 Model AI
- Model forecasting time-series yang di-fine-tune di atas dataset penjualan (publik atau sintetik + preprocessing dijelaskan di proposal).
- Saat demo: model dimuat dengan bobot hasil fine-tuning (statis), tidak retrain langsung di depan juri.
- Rule engine terpisah dari model (bukan bagian dari neural network) — supaya "core inference" tetap bersih dan mudah diaudit juri.

### 7.4 Kontrak Input CSV & Penanganan Error

Karena alur produk hanya satu input → satu output, penanganan file yang tidak sempurna adalah **bagian inti UX**, bukan edge case — juri kemungkinan besar akan menguji dengan file "jelek".

**Spesifikasi format file:**

| Aspek | Ketentuan |
|---|---|
| Format | CSV, encoding UTF-8, delimiter koma, baris pertama header |
| Kolom wajib | `sku_id`, `nama_produk`, `tanggal` (format `YYYY-MM-DD`), `qty_terjual` (integer ≥ 0), `stok_saat_ini` (integer ≥ 0, dibaca dari baris terakhir per SKU) |
| Kolom opsional | `sisa_umur_simpan_hari` (integer; kosong = dianggap non-perishable) |
| Batas ukuran | Maks. 200 SKU aktif dan 5 MB per file (selaras NFR latensi §11) |
| Riwayat minimum | ≥ 14 hari data penjualan per SKU agar forecast 7–14 hari layak |

**Perilaku saat data bermasalah (semua wajib menghasilkan pesan yang jelas bagi user awam, bukan error 500):**

- Kolom wajib hilang / format tanggal salah → file ditolak dengan pesan yang menyebut kolom/baris bermasalah.
- Baris duplikat atau nilai negatif → baris di-skip dan dilaporkan di ringkasan hasil.
- SKU dengan riwayat < 14 hari (cold start / produk baru) → tidak diberi forecast; tetap muncul di hasil dengan status "data belum cukup, gunakan estimasi manual" — jujur, bukan diam-diam dihilangkan.
- File melebihi batas ukuran/SKU → ditolak dengan pesan yang menyebut batasnya.

Contoh file valid disediakan sebagai dataset demo bawaan (§8.3 poin 5) sekaligus berfungsi sebagai dokumentasi format untuk juri/user.

### 7.5 Acceptance Criteria (definisi "selesai" per komponen)

- **Frontend**: upload CSV valid → hasil tampil dalam hitungan detik; file invalid → pesan error terbaca manusia (bukan stack trace); loading state terlihat selama proses.
- **Backend**: `POST /api/recommendations` lolos semua skenario §7.4; skema response terdokumentasi otomatis di `/docs` (FastAPI).
- **Model**: checkpoint fine-tuned ter-load otomatis saat `docker compose up` tanpa langkah manual; memenuhi kriteria sukses §9.
- **Rule engine**: unit test mencakup ketiga cabang aturan §10 + kasus batas (stok 0, shelf life 0, shelf life kosong/non-perishable).

## 8. Data & Dataset

### 8.1 Dataset utama: FreshRetailNet-50K

- **Sumber**: [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K) (Dingdong-Inc, 2025) — dataset real dari retailer fresh-grocery, ~4,85 juta baris (train + eval), 898 toko di 18 kota, mencakup **863 SKU perishable** dengan anotasi stockout per jam. Paper pendukung: [arXiv:2505.16319](https://arxiv.org/abs/2505.16319).
- **Koreksi skema (diverifikasi langsung dari dataset card + paper, 16 Juli 2026):** dataset **sudah berlevel harian** (satu baris = satu store-produk-hari), BUKAN hourly mentah yang perlu diagregasi. Kolom `hours_sale` dan `hours_stock_status` adalah array 24-elemen yang tertanam *di dalam* tiap baris harian — dipakai untuk mendeteksi & mengoreksi jam-jam stockout, bukan untuk agregasi hourly→harian. Skema kolom: `city_id`, `store_id`, `management_group_id`, `first/second/third_category_id`, `product_id`, `dt`, `sale_amount`, `hours_sale`, `stock_hour6_22_cnt`, `hours_stock_status`, `discount`, `holiday_flag`, `activity_flag`, `precpt`, `avg_temperature`, `avg_humidity`, `avg_wind_level`. **Tidak ada kolom nama produk atau nama kategori tekstual** — hanya ID numerik, sehingga nama_produk pada CSV demo disintesis dari ID (lihat `model/training/preprocessing.py`).
- **Alasan pemilihan**: satu-satunya kandidat yang datanya benar-benar dari konteks retail perishable (bukan diasumsikan), dan sudah punya sinyal stockout asli — jadi klaim "model belajar pola permintaan barang dengan umur simpan pendek" di proposal punya dasar data nyata, bukan sintetik penuh. Hosting di HuggingFace juga selaras dengan pipeline fine-tuning berbasis `transformers`/Chronos di [tech-stack.md](tech-stack.md).
- **Keterbatasan yang perlu ditangani**: dataset ini tidak punya kolom literal `stok_saat_ini` (yang ada: status stockout per jam) maupun `sisa_umur_simpan_hari`. Kedua atribut ini **disintesis** di atas data real tsb — bukan direka acak, tapi diturunkan dari sinyal yang sudah ada (mis. frekuensi/durasi stockout historis → estimasi kondisi stok; kategori SKU perishable → range shelf-life yang wajar per kategori).
- **Dataset acuan kedua**: **[Retail Store Inventory Forecasting Dataset](https://www.kaggle.com/datasets/anirudhchauhan/retail-store-inventory-forecasting-dataset)** (Kaggle, sintetik, kolom `Inventory Level` eksplisit) — dipakai sebagai acuan range/pola saat sintesis `stok_saat_ini`, **bukan** digabung mentah ke dataset utama. **Hasil pengukuran (17 Juli 2026, reproducible via `model/training/calibrate_days_of_cover.py`):** days-of-cover per observasi harian = p5 0,53 / median 2,00 / p95 3,50; per SKU median 2,02 dengan **std hanya 0,051** dan setiap kategori mendarat di ~2,00 persis. **Kesimpulan: acuan ini tidak layak jadi anchor absolut** — (a) keseragaman sesempurna itu membuktikan `Inventory Level`-nya digenerate dengan aturan tetap (~2× penjualan harian), jadi bentuk sebarannya artefak generator; (b) cover ~2 hari adalah pola peritel yang restock harian, sedangkan persona kita order mingguan; (c) kategorinya Electronics/Furniture/Toys — siklus pengadaan tak sebanding dengan warung. Memaksakannya terbukti merusak: cover ≤3,5 hari selalu di bawah horizon 7 hari sehingga 100% rekomendasi menjadi "tambah order" dan cabang risiko kadaluarsa tidak pernah aktif. **Keputusan final**: acuan dipakai untuk **rasio sebaran relatifnya** (p5/median = 0,27; p95/median = 1,75), sedangkan titik tengah di-anchor ke **siklus order persona** (7 hari) dan variasi antar-SKU tetap diturunkan dari sinyal stockout **nyata** FreshRetailNet. Detail: [`model/training/README.md`](model/training/README.md).
- **Lisensi**: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) — mengizinkan penggunaan komersial, redistribusi, dan derivative work, dengan syarat atribusi ke pembuat asli (Dingdong Limited). Sudah dipseudonimkan (identifier toko dienkripsi), jadi tidak ada isu PII. Aman digunakan untuk submission kompetisi, termasuk menyertakan subset dataset demo di repo publik GitHub tim.
- **Kutipan wajib** (dicantumkan di README.md dan proposal PDF):
  ```
  @article{2025freshretailnet-50k,
    title={FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail},
    author={Yangyang Wang, Jiawei Gu, Li Long, Xin Li, Li Shen, Zhouyu Fu, Xiangjun Zhou, Xu Jiang},
    year={2025}
  }
  ```

### 8.2 Fallback (jika integrasi HuggingFace + sintesis stok terlalu memakan waktu)

- **[Store Item Demand Forecasting Challenge](https://www.kaggle.com/competitions/demand-forecasting-kernels-only)** (Kaggle) — 913.000 baris, 10 toko × 50 item × 5 tahun, kolom bersih (`date`, `store`, `item`, `sales`). Lebih cepat diintegrasikan (banyak contoh fine-tuning publik), tapi seluruh atribut perishable & stok jadi 100% sintetik sehingga realismenya lebih rendah dibanding opsi utama.

### 8.3 Alur Preprocessing (wajib dijelaskan di proposal per Ketentuan Deliverables)

1. Ambil data harian per store-produk dari FreshRetailNet-50K (data **sudah** berlevel harian — lihat koreksi skema §8.1). Encoding `hours_stock_status` **dibuktikan, bukan ditebak**: dicocokkan terhadap kolom `stock_hour6_22_cnt` (yang dataset card definisikan eksplisit sebagai jumlah jam out-of-stock 06:00–22:00). Hasil verifikasi di data asli (16 Juli 2026): **bit 1 = stockout, cocok 100,0%** (bit 0 hanya 2,84%); dikonfirmasi silang oleh rata-rata `hours_sale` saat bit=1 yang 11× lebih rendah. Pipeline menolak jalan (raise) bila encoding ini tidak lagi cocok, agar perubahan sumber tidak diam-diam merusak data.
2. **Skalakan penjualan**: `sale_amount` bukan hitungan unit — dataset card menyebut *"daily sales amount after global normalization (multiplied by a specific coefficient)"*, dan di data asli median penjualan harian per SKU hanya **0,66** dengan nilai bukan kelipatan 0,1 (mis. 0,07/0,14/0,17). Membulatkannya langsung ke integer sesuai kontrak §7.4 akan mengolapskan hampir semua hari jadi 0/1. Karena koefisien sumber bersifat **global** (satu konstanta), mengalikan ulang dengan konstanta global sendiri tidak mengubah struktur relatif apa pun — dipakai `SALE_AMOUNT_SCALE = 20` sehingga median jadi ~13–18 unit/hari (skala warung wajar). Ini keputusan presentasi yang didokumentasikan transparan, bukan klaim tentang satuan asli.
3. Tangani **censored demand**: penjualan pada jam stockout *bukan* permintaan sebenarnya — justru ini inti paper FreshRetailNet-50K. Jika model dilatih langsung di `sale_amount` mentah, forecast akan underestimate demand untuk SKU yang sering kehabisan stok. Implementasi: hari dengan stockout parah (≥12 dari 16 jam buka) dikeluarkan; stockout ringan dikoreksi proporsional terhadap jam tersedia. **Jam stockout wajib dihitung hanya di jendela jam buka 06:00–22:00** — menghitung 24 jam ikut menghitung jam tutup malam (mayoritas ber-bit stockout), yang membuat 9,7% baris ter-clip ke faktor koreksi 16× dan menggelembungkan permintaan secara ekstrem. Limitasi yang tersisa (asumsi laju permintaan konstan per jam) didokumentasikan eksplisit di proposal. Implementasi: [`model/training/preprocessing.py`](model/training/preprocessing.py).
4. Turunkan `sisa_umur_simpan_hari` dan `stok_saat_ini` per SKU. Karena dataset sumber tidak punya nama/semantik kategori (hanya ID numerik — lihat §8.1), shelf-life disintesis dari **skor perishability berbasis perilaku data** (volatilitas penjualan + frekuensi stockout per kategori, bukan nama kategori) dan stok awal disintesis dari **days-of-cover** yang bergantung pada frekuensi stockout SKU **relatif terhadap SKU lain di data yang sama** (median split, self-calibrating). Catatan kalibrasi: threshold absolut awal (0,15) ternyata menggolongkan **99% SKU** sebagai "sering stockout" — distribusi asli `freq_stockout` adalah 0,13–0,71 (median 0,38), karena fresh grocery memang rutin sold-out menjelang tutup. Setelah diganti median split, days-of-cover tersebar sehat (median 3,7 hari, rentang 0,2–15,9). Semua konstanta/threshold didokumentasikan di kepala file `preprocessing.py`, bukan angka acak tanpa alasan.
5. Split train/validation **berbasis waktu** (bukan random split, karena time-series) — mis. 90 hari terakhir dipecah dengan window forecast di ujung.
6. Simpan subset kecil hasil preprocessing sebagai dataset demo bawaan di repo (format mengikuti kontrak §7.4), supaya juri bisa mencoba tanpa harus mengunduh dataset penuh atau menyiapkan file sendiri (mengurangi friksi saat penjurian/live demo).

## 9. Model AI & Rencana Fine-Tuning

- Model dasar: model forecasting time-series pretrained (kandidat: Chronos-T5-mini dari Amazon, atau alternatif ringan lain yang mendukung fine-tuning lokal/GPU credit terbatas).
- Fine-tuning dilakukan **offline sebelum demo**, hasil checkpoint disimpan dan di-load statis oleh backend saat runtime — ini yang membuat produk memenuhi syarat "parameter statis saat demonstrasi" sekaligus syarat "wajib di-fine-tune".
- Baseline pembanding: model naive (moving average / last-week-same-day) untuk menunjukkan improvement fine-tuning secara terukur — memperkuat argumen di proposal bagian metodologi.
- **Angka baseline nyata (diukur 16 Juli 2026** di subset 184 SKU hasil preprocessing data asli, time-based split, horizon 7 hari — reproducible via `python baseline_eval.py data/preprocessed_real.csv`):

  | Baseline | MASE | WAPE macro | WAPE micro | MAE | RMSE |
  |---|---|---|---|---|---|
  | **ma7** (moving average 7 hari) | **0,949** | **0,632** | **0,517** | 15,59 | 19,21 |
  | snaive7 (same-day-last-week) | 1,196 | 0,782 | 0,608 | 18,31 | 23,60 |

- **⚠️ Koreksi metrik (penting — sempat menyesatkan kami):** WAPE wajib dilaporkan dalam **dua agregasi**, karena keduanya bisa memberi kesimpulan berlawanan. **macro** = rata-rata WAPE per SKU (tiap SKU berbobot sama); **micro** = `sum|e| / sum|y|` global (definisi baku WAPE, terbobot volume, paling dekat dengan dampak rupiah). Di data kami, seluruh keunggulan macro model datang dari 10% SKU bervolume terkecil yang hanya menyumbang **2,5% volume total** — di macro mereka berbobot 10%, setara SKU besar. Klaim keunggulan **wajib menyebut agregasi yang dipakai**. Implementasi: `metrics.agregat_lintas_sku()` selalu mencetak keduanya.
- **Hasil fine-tuning nyata (§9 ML7, seed 42, num_samples 100):** Chronos-T5-mini fine-tuned mencapai **WAPE micro 0,512 / macro 0,556 / MAE 15,44 / MASE 0,964** — mengalahkan ma7 di WAPE (kedua agregasi) dan MAE, **tetapi kalah di MASE** (0,964 vs 0,949). Fine-tuning memberi perbaikan konsisten tapi sederhana atas zero-shot (WAPE micro 0,520 → 0,512). **Sebagian besar kemampuan berasal dari bobot pretrained, bukan dari fine-tuning kami** — dilaporkan apa adanya. Detail + dua jebakan metodologi: [`model/training/README.md`](model/training/README.md).
- **Lantai derau diukur, bukan diabaikan:** checkpoint yang sama dievaluasi dengan 4 seed berbeda memberi WAPE micro 0,512–0,514 → **derau ±0,2%**. Karena itu keunggulan atas ma7 (selisih 0,005 = ~2,5× derau) kami nyatakan **nyata tapi kecil**, sedangkan selisih antar-learning-rate terbaik (3e-5 vs 1e-4, keduanya 0,512) **tidak kami klaim** karena berada di dalam derau. Sapuan hyperparameter di skala ini tanpa mengukur derau tidak bisa dibedakan dari kebetulan.
- **Kriteria sukses (revisi ke-2, setelah metrik dikoreksi):** model fine-tuned harus (a) **mengalahkan ma7 pada micro-WAPE dan MAE** — *tercapai*: 0,512 vs 0,517 dan 15,44 vs 15,59; dan (b) **lebih baik dari zero-shot pretrained**, sebagai bukti fine-tuning memberi nilai tambah nyata sesuai Ketentuan Khusus #10 — *tercapai*. Target lama "WAPE ≤ 0,569 dan MASE ≤ 0,854" **dibatalkan**: keduanya diturunkan dari angka macro sebelum kami sadar macro menyesatkan, dan ambang MASE 0,854 tidak realistis karena ma7 sendiri hanya 0,949 (yakni cuma ~5% lebih baik dari seasonal naive in-sample) — problemnya memang sesulit itu.
- **Konteks kesulitan masalah:** WAPE micro baseline 0,517 berarti tebakan naif meleset ~52% dari total unit — permintaan fresh grocery per store-SKU sangat volatil (median ~18 unit/hari, std 41,8). Perbaikan 1% pada volume-weighted di problem sebising ini bukan kegagalan; tapi kami **tidak** mengklaimnya sebagai terobosan.
- **Nilai nyata model ada di ekor panjang:** Chronos unggul jauh pada SKU lambat/bervolume kecil (WAPE 0,77 vs 1,32 milik ma7) — justru segmen yang paling sulit ditebak intuisi pemilik warung dan paling tidak stabil bagi moving average. Ini argumen produk yang lebih jujur daripada klaim akurasi agregat.
- Jalur eskalasi bila kriteria tidak tercapai: (1) iterasi hyperparameter/horizon/agregasi, (2) tinjau ulang parameter koreksi censored demand (§8.3 poin 3), (3) ganti varian model. Worst case: hasil dilaporkan apa adanya — rubrik justru menilai "kejujuran tim mengenai area yang masih dapat ditingkatkan".
- Detail lengkap arsitektur & justifikasi ada di [tech-stack.md](tech-stack.md).

## 10. Rule Engine & Logika Rekomendasi

Rule engine deterministik (bukan model AI), menerima 3 input per SKU: forecast permintaan, stok saat ini, sisa umur simpan. Contoh logika (disederhanakan, akan difinalisasi tim):

| Kondisi | Rekomendasi |
|---|---|
| Stok saat ini > forecast + buffer, DAN shelf life pendek | "Kurangi order — risiko kadaluarsa sebelum terjual" |
| Stok saat ini < forecast − buffer | "Tambah order sebanyak X unit — proyeksi permintaan naik" |
| Stok saat ini ≈ forecast (dalam toleransi) | "Stok saat ini sudah sesuai proyeksi, tidak perlu perubahan" |

**Formula kuantitas (draft — nilai parameter dikalibrasi saat evaluasi model):**

- Notasi: `F` = forecast total permintaan pada horizon `H` hari (default `H = 7`); `S` = stok saat ini; `L` = sisa umur simpan (hari).
- Buffer / safety stock: `B = z × σ_e`, dengan `σ_e` = deviasi standar error forecast per SKU di data validasi (atau lebar interval prediksi model, jika tersedia) dan `z` = faktor service level (default `z = 1,28` ≈ service level 90%).
- **Tambah order**: dipicu jika `S < F − B`; kuantitas `X = max(0, F − S + B)`, dibulatkan ke atas.
- **Kurangi order**: dipicu jika `S > F(L') + B`, dengan `F(L')` = forecast permintaan selama `L' = min(H, L)` hari — artinya stok melebihi yang realistis terjual sebelum kadaluarsa.
- **Stok aman**: `|S − F| ≤ B`.

Parameter (`H`, `z`) bersifat statis saat demo (sesuai batasan MVP "parameter statis") dan didefinisikan di satu file konfigurasi supaya mudah diaudit juri.

Output rule engine diterjemahkan ke teks lewat template (bukan LLM generatif) untuk tahap Penyisihan — menjaga scope tetap ramping sesuai batasan MVP.

## 11. Non-Functional Requirements

- **Reproducibility**: `docker compose up` harus menjalankan seluruh sistem (FE + BE + model ter-load) tanpa setup manual tambahan, sesuai README.
- **Latency**: satu request rekomendasi (untuk dataset demo ukuran wajar, misal <200 SKU) harus selesai dalam hitungan detik, bukan menit — karena ini interaksi sinkron.
- **Explainability**: setiap rekomendasi wajib menyertakan alasan singkat (bukan angka mentah saja), karena target user adalah pemilik UMKM, bukan data analyst.

## 12. Metrik Keberhasilan

- **Metrik model**: **MASE dan WAPE** sebagai metrik utama (lebih robust untuk demand retail yang banyak nol/intermittent — MAE/RMSE murni bisa menyesatkan; MASE juga secara inheren membandingkan ke baseline naive), MAE/RMSE tetap dilaporkan sebagai pelengkap. Dievaluasi di data validasi time-based split vs baseline naive, dengan kriteria sukses eksplisit di §9 — didokumentasikan di proposal sebagai bukti fine-tuning memberi improvement nyata.
- **Metrik produk**: satu request rekomendasi dataset demo selesai dalam hitungan detik (konsisten NFR §11); keseluruhan alur juri (clone repo → `docker compose up` → upload dataset demo → hasil masuk akal) selesai < 5 menit tanpa langkah manual di luar README.
- **Metrik kompetisi**: keselarasan dengan rubrik penilaian — terutama modularitas arsitektur dan kejelasan dokumentasi teknis (bagian dari 25% bobot Implementasi Teknologi).

## 13. Risiko & Mitigasi

| Risiko | Mitigasi |
|---|---|
| Dataset publik tidak punya atribut shelf-life | Sudah diantisipasi — kombinasi data publik + sintetik terkontrol, dijelaskan transparan di proposal |
| Fine-tuning time-series foundation model butuh resource besar | Pakai varian model kecil (mini/small), fine-tune parsial (LoRA jika didukung). **Catatan: GPU credit panitia hanya untuk 30 tim pertama dan Batch 1 sudah tutup 9 Juli — kemungkinan besar kuota habis.** Plan B: Google Colab / Kaggle Notebook GPU gratis (cukup untuk Chronos-mini + LoRA) |
| Model fine-tuned tidak mengalahkan seasonal naive (risiko nyata di data retail) | Kriteria sukses + jalur eskalasi eksplisit di §9; pelaporan MASE membuat perbandingan ke baseline transparan; worst case didokumentasikan jujur (dinilai positif di rubrik Kesiapan MVP) |
| Domain shift: model dilatih di data fresh-grocery China, juri bisa upload CSV toko kelontong Indonesia | Dataset demo bawaan (§8.3 poin 5) jadi jalur demo utama yang terkontrol; limitasi generalisasi diakui eksplisit di proposal + di UI (disclaimer singkat) |
| Juri anggap rule engine "bukan AI" dan menurunkan skor | Proposal harus eksplisit memisahkan & menjustifikasi: forecasting = AI ter-fine-tune, rule engine = business logic layer di atasnya — pola umum di sistem rekomendasi industri |
| Scope creep ke Pendekatan 2 (lapisan LLM) memakan waktu | Dikunci sebagai non-goal Penyisihan di dokumen ini, dicatat sebagai roadmap Babak Final saja |

## 14. Roadmap Menuju Deadline Penyisihan (25 Agustus 2026, 23.55 WIB)

> **⚠️ URGENT (per 16 Juli 2026):** Registrasi **Batch 2 ditutup 18 Juli** (Rp200.000/tim) dan Technical Meeting juga 18 Juli via Zoom. Pastikan tim terdaftar + berkas lengkap (KTP, pas foto, bukti pelajar, twibbon feed + poster story Instagram sesuai ketentuan) **sebelum** mengerjakan apapun di dokumen ini. Tanpa status "TIM TERVERIFIKASI", semua rencana di bawah tidak relevan.

Sisa waktu efektif **±5,5 minggu** — lebih pendek dari roadmap v1 (7 minggu + buffer). Konsekuensinya: track model dan track aplikasi dikerjakan **paralel**, bukan berurutan. Backend/frontend dibangun lebih awal memakai baseline naive sebagai model sementara (kontrak API §7.2 dan skema CSV §7.4 sudah final), lalu checkpoint fine-tuned tinggal di-swap tanpa mengubah kode lain.

| Periode (2026) | Track Model (AI) | Track Aplikasi (BE/FE) |
|---|---|---|
| 16–22 Jul | Registrasi & TM (18 Jul); finalisasi dataset, EDA, baseline naive + harness metrik (MASE/WAPE) | Skeleton repo + docker compose, kontrak API & validasi skema CSV (§7.4) |
| 23–29 Jul | Preprocessing + penanganan censored demand + sintesis stok/shelf-life (§8.3); mulai fine-tuning. **AIC Talks 25 Jul — wajib hadir + presensi (bonus 1,5%)** | Endpoint `POST /api/recommendations` + rule engine (§10), pakai baseline sebagai model sementara |
| 30 Jul–5 Agu | Iterasi fine-tuning, evaluasi vs baseline, uji kriteria sukses §9 | Frontend single-page + integrasi end-to-end (masih dengan baseline) |
| 6–12 Agu | Kunci checkpoint final → swap ke backend | Dockerize final, error handling §7.4 lengkap, polish UI |
| 13–19 Agu | Reproducibility test dari environment bersih (clone baru → `docker compose up`) | README final; **draft proposal + rekam kedua video (§15)** |
| 20–24 Agu | Buffer perbaikan; finalisasi proposal & video; **target submit ≤ 24 Agu** (sehari sebelum deadline; submisi boleh diulang, dinilai yang terakhir) | (sama — seluruh tim) |
| 25 Agu 23.55 | Deadline resmi — cadangan darurat saja, bukan target submit | |

Pasca-submit: **standby Discord 9–10 September pukul 20.00 WIB** — panitia dapat meminta klarifikasi/live demo, balasan maksimal 2 jam setelah pesan dikirim.

## 15. Rencana Deliverables Non-Kode (Video & Proposal)

Total bobot langsung 30% (video 15% + proposal 15%) plus bonus 3,5% — dan video proof of work adalah **syarat kelengkapan (risiko diskualifikasi jika absen)**, jadi bagian ini direncanakan setara dengan pengembangan produk, bukan dikerjakan sisa waktu.

### 15.1 Video Proof of Work (maks. 7 menit, YouTube *unlisted*)
- Wajib double screen (terminal + aplikasi) dengan timestamp terlihat.
- **DILARANG KERAS cut/editing** selain fast-forward — konsekuensinya: alur demo harus dilatih sampai lancar *sebelum* rekam; siapkan checklist adegan (compose up → upload demo CSV → hasil → tunjukkan kasus error §7.4).
- Semua fitur yang muncul di video promosi wajib ada di sini; fitur yang belum sempurna dijelaskan jujur (diperbolehkan rulebook).
- Format judul: `COMPFEST 18 AIC: PROOF OF WORK - [Nama Tim] - [Nama Proyek]`.

### 15.2 Video Promosi (maks. 5 menit, YouTube *public*, bobot 15%)
- Struktur cerita: masalah UMKM (pakai angka §2) → proses perancangan karya → demo solusi → dampak & ajakan.
- Bahasa lugas non-teknis; target menggugah antusiasme pengguna baru dan minat investor/stakeholder (sesuai rubrik).
- MP4, resolusi minimal 720p. Format judul: `COMPFEST 18 AIC: [Nama Tim] - [Nama Proyek]`.

### 15.3 Proposal PDF (maks. 20 halaman, bobot 15% + bonus 3,5%)
- Struktur wajib rulebook: nama tim & judul inovasi, latar belakang, tujuan & manfaat, metodologi (alur perolehan dataset + preprocessing, alur pengembangan model per fitur, alur integrasi model ke environment kode), kesimpulan.
- Gaya penulisan: **proses iteratif reflektif** — cantumkan alternatif yang dipertimbangkan lalu ditolak beserta alasannya (dataset fallback §8.2, Pendekatan 2 LLM, pilihan metrik §12), bukan sekadar deskripsi fitur.
- Sisipkan bagian singkat **Business Value & Governance** untuk bonus 3,5% (lihat §3).
- Sertakan sitasi wajib FreshRetailNet-50K (§8.1) di daftar pustaka.

### 15.4 Higiene Repo
- Conventional Commits (`feat:` / `fix:` / `refactor:`) sejak commit pertama — commit non-deskriptif dianggap tidak memenuhi standar.
- Repo public, commit terakhir sebelum 25 Agustus 23.55 WIB.

## 16. Out of Scope (Eksplisit, untuk Penyisihan)

- Autentikasi/multi-user, riwayat submission, dashboard analitik lanjutan.
- Background job, auto-tuning, bulk-testing script, feedback loop otomatis.
- Deploy ke cloud (tidak wajib — cukup jalan di localhost via docker compose).
- Lapisan LLM narasi tambahan (dicatat sebagai future work, bukan dikerjakan sekarang).
