FROM python:3.12-slim

WORKDIR /app

# --- dependensi aplikasi ---
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# --- dependensi model (torch CPU + chronos) ---
COPY requirements-model.txt .
RUN pip install --no-cache-dir -r requirements-model.txt

# --- bobot model ditanam SAAT BUILD ---
# Diunduh sekali di sini lalu ikut ke dalam image, sehingga `docker compose up`
# tetap berhasil walau juri sedang offline atau HuggingFace down. Kalau bobot
# diunduh saat container start, reproducibility bergantung pada jaringan juri
# — risiko yang tidak perlu diambil saat penjurian.
#
# Ganti nilai default ini dengan repo Model tim setelah checkpoint di-push
# (lihat model/training/push_to_hf.py). Repo WAJIB public — kalau private,
# build juri akan gagal karena mereka tidak punya token.
ARG CHRONOS_MODEL_ID=kenrockender/StockCerdasModel
ENV CHECKPOINT_DIR=/app/model/checkpoints/chronos-finetuned

COPY scripts/fetch_model.py ./scripts/fetch_model.py
RUN python scripts/fetch_model.py "${CHRONOS_MODEL_ID}" "${CHECKPOINT_DIR}"

COPY app ./app

# Alur juri memakai model sungguhan, bukan baseline naive.
ENV MODEL_BACKEND=chronos

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
