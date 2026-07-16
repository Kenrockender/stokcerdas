"""Test integrasi endpoint (PLAN BE7) via TestClient — tanpa server jalan."""

from fastapi.testclient import TestClient

from app import config
from app.main import app

client = TestClient(app)

HEADER = "sku_id,nama_produk,tanggal,qty_terjual,stok_saat_ini,sisa_umur_simpan_hari"


def csv_15_hari(qty: int = 10, stok: int = 120, shelf: str = "10") -> bytes:
    rows = [HEADER] + [
        f"SKU9,Teh Botol,2026-07-{d:02d},{qty},{stok},{shelf}" for d in range(1, 16)
    ]
    return "\n".join(rows).encode()


def post_csv(raw: bytes):
    return client.post(
        "/api/recommendations", files={"file": ("test.csv", raw, "text/csv")}
    )


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_upload_valid_mengembalikan_rekomendasi():
    r = post_csv(csv_15_hari())
    assert r.status_code == 200
    body = r.json()
    assert body["ringkasan"]["total_sku"] == 1
    rek = body["rekomendasi"][0]
    assert rek["aksi"] == "kurangi_order"  # stok 120 >> permintaan ~70
    assert rek["alasan"]


def test_upload_invalid_mengembalikan_400_dengan_pesan():
    r = post_csv(b"kolom,acak\n1,2")
    assert r.status_code == 400
    assert "Kolom wajib" in r.json()["detail"]


def test_tanpa_file_dan_tanpa_demo_400():
    r = client.post("/api/recommendations")
    assert r.status_code == 400


def test_riwayat_pendek_data_belum_cukup():
    rows = [HEADER] + [
        f"SKU1,Baru,2026-07-{d:02d},5,10," for d in range(1, 6)  # 5 hari
    ]
    r = post_csv("\n".join(rows).encode())
    assert r.status_code == 200
    body = r.json()
    assert body["ringkasan"]["sku_data_belum_cukup"] == 1
    assert body["rekomendasi"][0]["aksi"] == "data_belum_cukup"


def test_daftar_demo_dataset_dan_pakai_demo():
    r = client.get("/api/demo-datasets")
    assert r.status_code == 200
    datasets = r.json()["datasets"]
    if datasets:  # folder demo ada saat test jalan dari repo
        assert all({"file", "label"} <= set(d) for d in datasets)
        r2 = client.post(
            "/api/recommendations", data={"demo_dataset": datasets[0]["file"]}
        )
        assert r2.status_code == 200
        assert r2.json()["ringkasan"]["total_sku"] >= 1

    r3 = client.post("/api/recommendations", data={"demo_dataset": "../etc/passwd"})
    assert r3.status_code == 400


def test_demo_dataset_menyertakan_catatan_asal_usul():
    """Pengguna/juri harus tahu mana data nyata dan mana ilustrasi —
    jangan sampai angka buatan disangka hasil pengukuran sungguhan."""
    for nama, info in config.DEMO_DATASET_INFO.items():
        if not (config.DEMO_DIR / nama).exists():
            continue
        r = client.post("/api/recommendations", data={"demo_dataset": nama})
        assert r.status_code == 200
        assert info["catatan"] in r.json()["ringkasan"]["catatan"]
