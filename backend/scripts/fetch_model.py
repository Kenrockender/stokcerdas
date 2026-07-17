"""Unduh bobot Chronos dari HuggingFace Hub ke direktori lokal (dipakai saat
`docker build`, bukan saat runtime).

Menanam bobot ke dalam image membuat `docker compose up` tidak lagi bergantung
pada jaringan juri maupun ketersediaan HuggingFace saat penjurian.

Pakai:
    python scripts/fetch_model.py <repo_id> <tujuan>
"""

import shutil
import sys
from pathlib import Path

# File yang tidak dibutuhkan inference — dibuang agar image tidak membengkak
# (bobot .bin duplikat dari .safetensors, contoh notebook, gambar, dll).
POLA_ABAIKAN = ["*.msgpack", "*.h5", "*.bin", "*.onnx", ".gitattributes", "README.md"]


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"pakai: {sys.argv[0]} <repo_id> <tujuan>")
    repo_id, tujuan = sys.argv[1], Path(sys.argv[2])

    from huggingface_hub import snapshot_download

    print(f"[fetch_model] mengunduh {repo_id} -> {tujuan}")
    tujuan.mkdir(parents=True, exist_ok=True)

    jalur = snapshot_download(
        repo_id=repo_id,
        ignore_patterns=POLA_ABAIKAN,
        local_dir=str(tujuan),
    )

    if not (tujuan / "config.json").exists():
        raise SystemExit(
            f"[fetch_model] GAGAL: config.json tidak ada di {tujuan}. "
            f"Pastikan {repo_id} adalah repo Model (bukan Dataset/Space) dan public."
        )

    # cache HF di dalam image tidak berguna lagi setelah file disalin
    shutil.rmtree(Path(jalur) / ".cache", ignore_errors=True)

    total = sum(f.stat().st_size for f in tujuan.rglob("*") if f.is_file())
    print(f"[fetch_model] selesai: {total / 1024 / 1024:.0f} MB di {tujuan}")


if __name__ == "__main__":
    main()
