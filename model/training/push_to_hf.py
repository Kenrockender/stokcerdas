"""Unggah checkpoint fine-tuned ke repo Model HuggingFace (PLAN BE9).

Checkpoint (~79 MB) terlalu besar untuk git biasa, jadi bobotnya dititipkan di
HuggingFace Hub dan diunduh saat `docker build` (lihat backend/Dockerfile).

PRASYARAT (dilakukan sekali, oleh anggota tim — bukan oleh script ini):
  1. Buat akun di https://huggingface.co
  2. Buat repo **Model** (BUKAN Space, BUKAN Dataset):
     https://huggingface.co/new  ->  Model  ->  visibility **Public**
     Public itu wajib: kalau private, `docker build` juri gagal karena mereka
     tidak punya token.
  3. Buat token tulis: https://huggingface.co/settings/tokens (role: Write)
  4. Login di mesin ini:  huggingface-cli login

Lalu jalankan:
    python push_to_hf.py <username>/<nama-repo>

Setelah berhasil, pasang repo id itu sebagai default:
  - backend/Dockerfile  -> ARG CHRONOS_MODEL_ID=...
  - docker-compose.yml  -> CHRONOS_MODEL_ID: ${CHRONOS_MODEL_ID:-...}
  - README.md
"""

import argparse
from pathlib import Path

# Kartu model: HuggingFace menampilkannya di halaman repo. Isinya menyatakan
# asal-usul & keterbatasan model secara jujur — repo ini publik dan akan
# dilihat juri, jadi tidak boleh mengesankan hasilnya lebih hebat dari nyatanya.
MODEL_CARD = """---
license: apache-2.0
base_model: amazon/chronos-t5-mini
tags:
  - time-series-forecasting
  - chronos
  - retail
datasets:
  - Dingdong-Inc/FreshRetailNet-50K
---

# StokCerdas — Chronos-T5-mini fine-tuned untuk permintaan ritel perishable

Checkpoint ini dipakai oleh **StokCerdas**, sistem rekomendasi pengadaan stok
untuk UMKM ritel (submission AIC COMPFEST 18).

## Asal & cara latih

- **Base model**: [amazon/chronos-t5-mini](https://huggingface.co/amazon/chronos-t5-mini) (20M parameter)
- **Data**: [FreshRetailNet-50K](https://huggingface.co/datasets/Dingdong-Inc/FreshRetailNet-50K)
  (CC BY 4.0), 100 toko, setelah koreksi *censored demand* (penjualan pada jam
  stockout dikoreksi/dibuang) dan penskalaan global.
- **Objektif**: horizon 7 hari (bukan 64 seperti pretraining) — sesuai horizon
  produk.
- 3 epoch, lr 1e-4, batch 32, ~3.600 step, GPU tunggal (~4 menit).
- 7 hari terakhir tiap deret **dipotong** dari data latih dan dipakai sebagai
  jendela evaluasi, sehingga tidak ada kebocoran.

## Hasil (184 store-SKU, horizon 7 hari, seed 42, num_samples 100)

| Model | MASE | WAPE macro | WAPE micro | MAE |
|---|---|---|---|---|
| Moving average 7 hari (baseline) | **0,949** | 0,632 | 0,517 | 15,59 |
| Chronos-T5-mini zero-shot | 0,973 | 0,569 | 0,520 | 15,66 |
| **Checkpoint ini (fine-tuned)** | 0,964 | **0,556** | **0,512** | **15,44** |

## Keterbatasan — baca sebelum memakai

- **Keunggulannya kecil.** Model menang atas moving average sederhana sebesar
  ~1% pada WAPE micro dan MAE; lantai derau evaluasi ±0,2%. Model **kalah**
  pada MASE (0,964 vs 0,949).
- **Sebagian besar kemampuan berasal dari bobot pretrained**, bukan dari
  fine-tuning ini (zero-shot 0,520 -> fine-tuned 0,512 pada WAPE micro).
- Nilai terbesarnya ada di **SKU lambat/bervolume kecil** (WAPE 0,77 vs 1,32
  milik moving average) — bagian yang paling tidak stabil untuk metode naif.
- Dilatih pada data *fresh grocery* di Tiongkok. Generalisasi ke toko kelontong
  Indonesia **belum diuji** (domain shift).
- Angka penjualan pada dataset sumber sudah dinormalisasi global oleh
  penerbitnya; skala absolutnya bukan satuan fisik.

## Sitasi dataset

```bibtex
@article{2025freshretailnet-50k,
  title={FreshRetailNet-50K: A Stockout-Annotated Censored Demand Dataset for Latent Demand Recovery and Forecasting in Fresh Retail},
  author={Yangyang Wang, Jiawei Gu, Li Long, Xin Li, Li Shen, Zhouyu Fu, Xiangjun Zhou, Xu Jiang},
  year={2025}
}
```
"""


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("repo_id", help="mis. namauser/stokcerdas-chronos-mini")
    ap.add_argument("--checkpoint", type=Path, default=Path("../checkpoints/chronos-finetuned"))
    ap.add_argument("--private", action="store_true",
                    help="JANGAN dipakai untuk submission: repo private membuat docker build juri gagal.")
    args = ap.parse_args()

    from huggingface_hub import HfApi, whoami

    try:
        user = whoami()["name"]
    except Exception:
        raise SystemExit(
            "Belum login. Jalankan dulu:  huggingface-cli login\n"
            "(butuh token Write dari https://huggingface.co/settings/tokens)"
        )
    print(f"Login sebagai: {user}")

    if not (args.checkpoint / "config.json").exists():
        raise SystemExit(
            f"Checkpoint tidak ditemukan di {args.checkpoint}. "
            f"Latih dulu: python finetune_chronos.py ../data_work/train.parquet"
        )

    if args.private:
        print("\nPERINGATAN: repo private -> `docker build` juri akan GAGAL "
              "(mereka tidak punya token). Untuk submission, pakai public.\n")

    kartu = args.checkpoint / "README.md"
    kartu.write_text(MODEL_CARD, encoding="utf-8")

    api = HfApi()
    api.create_repo(args.repo_id, repo_type="model", private=args.private, exist_ok=True)
    print(f"Mengunggah {args.checkpoint} -> {args.repo_id} ...")
    api.upload_folder(
        folder_path=str(args.checkpoint),
        repo_id=args.repo_id,
        repo_type="model",
        commit_message="checkpoint Chronos-T5-mini fine-tuned di FreshRetailNet-50K",
    )

    print(f"\nSelesai: https://huggingface.co/{args.repo_id}")
    print("\nLangkah berikutnya — pasang repo id ini sebagai default:")
    print(f"  backend/Dockerfile : ARG CHRONOS_MODEL_ID={args.repo_id}")
    print(f"  docker-compose.yml : CHRONOS_MODEL_ID: ${{CHRONOS_MODEL_ID:-{args.repo_id}}}")
    print("  README.md          : sebut sumber bobot")


if __name__ == "__main__":
    main()
