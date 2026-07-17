# Naskah & Checklist Video — Tim sunib

Dua video wajib, ketentuannya berbeda tajam. **Baca §0 sebelum merekam apa pun.**

---

## 0. Aturan yang bisa membuat kita gugur

| | Proof of Work | Promosi |
|---|---|---|
| Durasi | **maks 7 menit** | **maks 5 menit** |
| Visibility | **Unlisted** | **Public** |
| Judul | `COMPFEST 18 AIC: PROOF OF WORK - sunib - StokCerdas` | `COMPFEST 18 AIC: sunib - StokCerdas` |
| Editing | **DILARANG KERAS memotong (cut).** Hanya fast-forward + voice over | Bebas |
| Wajib tampil | Double screen (terminal + aplikasi) **+ timestamp** | — |
| Format | — | MP4, min 720p |

**Konsekuensi aturan "dilarang cut":** video proof of work harus direkam **sekali jalan**. Kalau di menit ke-5 ada yang salah, ulang dari nol. Karena itu §1.2 (dry run) bukan saran — itu keharusan.

**Aturan lain yang mudah terlewat:**
- *"Semua fitur yang ditunjukkan di video inovasi harus ada di video proof of work."* → jangan pamer apa pun di video promosi yang tidak didemokan di proof of work.
- *"Video harus menggambarkan kondisi/status MVP terakhir saat dikumpulkan."* → **rekam setelah feature freeze**, panitia akan cross-check ke repo.
- **Dilarang menampilkan identitas institusi** — cek wallpaper, nama folder, tab browser, email di git config, notifikasi yang muncul.
- Boleh menunjukkan fitur yang belum sempurna, **asal dijelaskan jujur**.

---

## 1. Video Proof of Work (7 menit)

### 1.1 Persiapan teknis — sebelum rekam

- [ ] Tampilkan **jam/timestamp** di layar (widget jam atau `while true; do date; sleep 1; done` di pojok terminal)
- [ ] Layout **double screen**: terminal kiri, browser kanan — keduanya terbaca dalam satu frame
- [ ] Perbesar font terminal (min 16pt) — video 720p tidak akan terbaca dengan font kecil
- [ ] **Tutup semua notifikasi** (WhatsApp, email, Discord) — bisa membocorkan identitas atau merusak take
- [ ] Bersihkan tab browser & bookmark bar dari identitas apa pun
- [ ] `docker compose down` + `docker system prune` — supaya build dari nol terlihat asli
- [ ] Siapkan file CSV rusak untuk demo error (kolom kurang / tanggal salah format)
- [ ] Cek `git config user.email` tidak tampil identitas institusi saat `git log`

### 1.2 Dry run — WAJIB

Latih **minimal 2× penuh tanpa merekam**, dengan stopwatch. Target: selesai di menit ke-6, sisakan 1 menit buffer. Kalau lewat 7 menit, potong bagian §1.3 nomor 6 (arsitektur kode) lebih dulu.

Titik paling rawan: **build Docker makan waktu lama**. Rencanakan di mana akan fast-forward.

### 1.3 Alur rekaman (target ~6 menit)

**[0:00–0:30] Pembuka**
> "Halo, kami tim sunib dengan produk StokCerdas — sistem rekomendasi pengadaan stok untuk UMKM retail. Video ini menunjukkan MVP yang berjalan, apa adanya. Di layar kiri terminal, kanan aplikasi, dengan timestamp di pojok."

- Tunjukkan `git log --oneline | head -5` → bukti Conventional Commits
- Tunjukkan struktur repo singkat: `ls`

**[0:30–2:00] Menjalankan dari nol**
> "Kami mulai dari kondisi bersih, persis seperti yang akan dilakukan juri."

```bash
docker compose up --build
```
- Saat build jalan, **voice over** sambil fast-forward:
  > "Yang sedang berjalan: image backend memasang torch versi CPU dan mengunduh bobot model kami dari HuggingFace. Bobot ini kami tanam ke dalam image saat build — bukan diunduh saat aplikasi start. Alasannya, kalau diunduh saat start, aplikasi jadi bergantung pada koneksi internet penguji. Dengan cara ini, `docker compose up` tetap berhasil walau offline."
- Tunjukkan baris log `[fetch_model] selesai: 78 MB`
- Tunjukkan `[chronos] memuat bobot dari lokal (tertanam di image)`

**[2:00–3:30] Alur utama — dataset demo**
> "Buka localhost:3000."

- Tunjukkan halaman: hero, cara kerja, area unggah
- Klik **"Data Nyata FreshRetailNet (12 SKU)"**
- Tunggu loading (jangan dipercepat — ini cuma ~1 detik, justru buktinya)
- Saat hasil muncul, **bacakan satu kartu lengkap**:
  > "Perhatikan kartu ini. Sistem tidak hanya bilang 'kurangi 52 unit', tapi menjelaskan alasannya: stok saat ini 90, proyeksi permintaan **4 hari** — bukan 7 — karena sisa umur simpannya cuma 4 hari. Ini pembeda produk kami: yang dihitung bukan permintaan 7 hari, tapi berapa yang realistis terjual **sebelum barangnya rusak**."
- Tunjukkan catatan di ringkasan:
  > "Perhatikan dua keterangan ini. Yang pertama menyatakan dataset ini data nyata, bukan ilustrasi. Yang kedua menyatakan forecast-nya memakai model Chronos yang kami fine-tune. Kami sengaja menampilkannya supaya tidak ada yang tertukar."
- Klik filter chip "Kurangi" → tunjukkan penyaringan jalan

**[3:30–4:15] Dataset ilustrasi + dark mode**
- Klik **"Contoh Toko Kelontong (ilustrasi)"**
  > "Yang ini data buatan untuk contoh alur — dan aplikasinya mengatakan itu terus terang di keterangan."
- Klik toggle tema → tunjukkan dark mode
- Klik "Salin daftar order" → tunjukkan feedback "Tersalin"

**[4:15–5:00] Penanganan error — JANGAN DILEWATI**
> "Karena alur produk ini satu input satu output, menangani file yang jelek adalah bagian inti, bukan kasus pinggiran."

- Unggah CSV kolom kurang → tunjukkan pesan menyebut **kolom mana**
- Unggah CSV tanggal salah format → tunjukkan pesan menyebut **baris ke berapa**
  > "Pesannya berbahasa Indonesia dan menyebut persis di mana masalahnya — bukan stack trace."
- Tunjukkan chip cek kolom (hijau/merah) saat file dipilih

**[5:00–5:45] Bukti teknis di terminal**
```bash
# di terminal, sambil aplikasi tetap terbuka
docker compose exec backend python -m pytest tests -q     # atau tunjukkan hasil lokal
curl -s localhost:8000/api/health
```
> "26 test lolos. Health check menunjukkan `model_backend: chronos` — jadi yang berjalan benar-benar model fine-tuned, bukan baseline."

- Buka `localhost:8000/docs` → tunjukkan Swagger
  > "API terdokumentasi otomatis, satu endpoint sinkron sesuai batasan MVP."

**[5:45–6:30] Kejujuran — bagian yang membedakan kita**
> "Terakhir, yang belum sempurna. Keunggulan model kami atas moving average sederhana hanya sekitar satu persen pada WAPE, dan kami kalah pada metrik MASE. Sebagian besar kemampuan datang dari bobot pretrained Amazon, bukan dari fine-tuning kami. Nilai terbesar model justru ada di produk yang lakunya lambat, dan itu kami jelaskan di proposal. Yang paling belum kami ketahui: model ini dilatih di data fresh grocery Tiongkok — bagaimana perilakunya di warung Indonesia sungguhan belum teruji. Itu pekerjaan pertama kami di Babak Final."

**[6:30–6:45] Penutup**
> "Sekian demo MVP StokCerdas dari tim sunib. Terima kasih."

---

## 2. Video Promosi (5 menit) — bobot 15%

Rubrik menilai: *storytelling proses perancangan*, *bahasa lugas*, *daya tarik bagi stakeholder (pemerintah, industri)*. Ini **bukan** demo teknis — ini cerita.

### 2.1 Struktur (target ~4 menit)

**[0:00–0:45] Masalah — buat penonton merasakannya**

Jangan mulai dari teknologi. Mulai dari orang.

> "Setiap minggu, jutaan pemilik warung menghadapi pertanyaan yang sama: kulak apa, berapa banyak? Jawabannya diambil dari ingatan. Kalau kebanyakan, sayurnya busuk — modal menguap. Kalau kekurangan, pembeli pindah ke toko sebelah. Dua-duanya tidak pernah tercatat sebagai kerugian. Barang busuk dianggap biaya wajar; penjualan yang hilang tidak ada catatannya sama sekali. Masalah ini bertahan karena **tidak terlihat oleh pelakunya sendiri**."

*Visual: b-roll warung / animasi sederhana. Jangan pakai stok foto yang jelas bukan Indonesia.*

**[0:45–1:30] Skala — angka yang membuat stakeholder duduk tegak**

> "UMKM menyumbang 61,97 persen PDB Indonesia dan menyerap 97 persen tenaga kerja. Di sisi lain, Bappenas mencatat Indonesia membuang 23 sampai 48 juta ton makanan per tahun — kerugian 213 sampai 551 triliun rupiah, setara 4 sampai 5 persen PDB. Sebagian terjadi persis di titik ini: barang yang terlanjur dikulak, lalu rusak sebelum terjual."

*Visual: angka besar di layar, satu per satu. Sitasi kecil di bawah.*

**[1:30–2:30] Proses perancangan — yang dinilai rubrik**

> "Kami tidak mulai dari model. Kami mulai dari mencari data yang jujur."

Ceritakan **tiga keputusan**, singkat:
1. *"Kami butuh data yang tahu kapan barang habis. Tanpa itu, penjualan nol pada hari stok kosong akan disangka 'tidak ada yang mau beli' — padahal permintaannya ada, cuma tidak terlihat. Dataset yang kami pakai punya penanda kehabisan stok per jam."*
2. *"Saat pipeline dijalankan di data sungguhan, kami menemukan bug di kode kami sendiri: permintaan tergelembung sampai 16 kali lipat karena jam toko tutup ikut terhitung. Bug itu mustahil ketahuan dari data buatan sendiri."*
3. *"Kami sempat menyimpulkan model kami 10 persen lebih baik dari metode sederhana. Setelah diperiksa ulang, angka itu keliru — muncul dari cara kami merata-ratakan. Kami perbaiki, dan sekarang melaporkan keunggulan yang sebenarnya: sekitar satu persen."*

> "Kami menceritakan ini karena sistem yang menyangkut modal orang lain hanya layak dipercaya kalau pembuatnya jujur tentang apa yang belum diketahuinya."

**[2:30–3:30] Solusi — tunjukkan, jangan jelaskan**

- Screen recording: unggah CSV → hasil muncul
- Zoom ke satu kartu, bacakan alasannya
> "Bukan grafik yang harus ditafsirkan sendiri. Kalimat yang bisa langsung dikerjakan: kurangi 52 unit, ini alasannya, ini risikonya."

**[3:30–4:15] Dampak & ajakan**

> "Untuk pemilik warung: modal tidak lagi mengendap di barang yang salah. Untuk konsumen: barang lebih segar, lebih sering ada. Untuk Indonesia: berkurangnya makanan terbuang di titik yang selama ini tidak terpantau.
>
> StokCerdas berjalan di laptop biasa, tanpa GPU, tanpa langganan mahal. Jalur tercepatnya adalah bermitra dengan penyedia kasir digital yang sudah dipercaya jutaan pedagang — mereka punya datanya, kami punya lapisan keputusannya.
>
> Kami tim sunib. Ini baru langkah pertama."

### 2.2 Catatan produksi

- **Semua fitur di sini wajib ada di proof of work** — jangan tunjukkan apa pun yang tidak didemokan di sana
- Musik latar boleh, tapi jangan menenggelamkan narasi
- Subtitle sangat membantu (juri mungkin menonton tanpa suara)
- MP4, min 720p, **public**

---

## 3. Checklist sebelum upload

**Proof of Work**
- [ ] Durasi ≤ 7:00
- [ ] Tidak ada cut sama sekali (fast-forward saja)
- [ ] Timestamp terlihat sepanjang video
- [ ] Terminal + aplikasi dalam satu frame
- [ ] Bagian kejujuran (§1.3 menit 5:45) tidak dipotong
- [ ] Visibility **Unlisted**
- [ ] Judul: `COMPFEST 18 AIC: PROOF OF WORK - sunib - StokCerdas`

**Promosi**
- [ ] Durasi ≤ 5:00, MP4, ≥ 720p
- [ ] Semua fitur yang tampil ada juga di proof of work
- [ ] Visibility **Public**
- [ ] Judul: `COMPFEST 18 AIC: sunib - StokCerdas`

**Keduanya**
- [ ] Nol identitas institusi (wallpaper, tab, notifikasi, nama folder, git config, suara latar)
- [ ] Direkam **setelah** feature freeze — panitia cross-check ke repo
- [ ] Link disalin ke form submission COMPFEST
