"use client";

import { useState } from "react";

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

type Aksi = "tambah_order" | "kurangi_order" | "stok_aman" | "data_belum_cukup";

interface Rekomendasi {
  sku_id: string;
  nama_produk: string;
  aksi: Aksi;
  forecast_permintaan: number | null;
  horizon_hari: number;
  stok_saat_ini: number;
  sisa_umur_simpan_hari: number | null;
  jumlah_unit: number | null;
  alasan: string;
}

interface ApiResponse {
  ringkasan: {
    total_sku: number;
    sku_data_belum_cukup: number;
    baris_diskip: number;
    catatan: string[];
  };
  rekomendasi: Rekomendasi[];
}

const AKSI_STYLE: Record<Aksi, { label: string; className: string }> = {
  tambah_order: {
    label: "Tambah order",
    className: "bg-blue-100 text-blue-800",
  },
  kurangi_order: {
    label: "Kurangi order",
    className: "bg-amber-100 text-amber-800",
  },
  stok_aman: { label: "Stok aman", className: "bg-green-100 text-green-800" },
  data_belum_cukup: {
    label: "Data belum cukup",
    className: "bg-slate-200 text-slate-600",
  },
};

export default function Home() {
  const [file, setFile] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<ApiResponse | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("Pilih file CSV terlebih dahulu.");
      return;
    }
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const body = new FormData();
      body.append("file", file);
      const res = await fetch(`${API_URL}/api/recommendations`, {
        method: "POST",
        body,
      });
      const data = await res.json();
      if (!res.ok) {
        setError(data.detail ?? "Terjadi kesalahan saat memproses file.");
        return;
      }
      setResult(data as ApiResponse);
    } catch {
      setError(
        "Tidak bisa terhubung ke server. Pastikan backend berjalan (docker compose up).",
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <main className="mx-auto max-w-4xl px-4 py-10">
      <header className="mb-8">
        <h1 className="text-3xl font-bold">StokCerdas</h1>
        <p className="mt-1 text-slate-600">
          Upload riwayat penjualan (CSV), dapatkan rekomendasi pengadaan stok
          per produk untuk {""}
          7 hari ke depan.
        </p>
        <p className="mt-1 text-xs text-slate-400">
          Model masih dalam pengembangan — hasil saat ini berbasis baseline
          sederhana dan paling akurat untuk pola data serupa dataset demo.
        </p>
      </header>

      <form
        onSubmit={handleSubmit}
        className="rounded-lg border border-slate-200 bg-white p-6 shadow-sm"
      >
        <label className="block text-sm font-medium" htmlFor="csv">
          File CSV riwayat penjualan
        </label>
        <p className="mt-1 text-xs text-slate-500">
          Kolom wajib: sku_id, nama_produk, tanggal (YYYY-MM-DD), qty_terjual,
          stok_saat_ini. Opsional: sisa_umur_simpan_hari. Contoh format ada di{" "}
          <code className="rounded bg-slate-100 px-1">data/demo/</code>.
        </p>
        <input
          id="csv"
          type="file"
          accept=".csv,text/csv"
          className="mt-3 block w-full text-sm file:mr-3 file:rounded file:border-0 file:bg-slate-800 file:px-4 file:py-2 file:text-white hover:file:bg-slate-700"
          onChange={(e) => setFile(e.target.files?.[0] ?? null)}
        />
        <button
          type="submit"
          disabled={loading}
          className="mt-4 rounded bg-emerald-600 px-5 py-2 font-medium text-white hover:bg-emerald-500 disabled:cursor-not-allowed disabled:opacity-50"
        >
          {loading ? "Memproses…" : "Buat Rekomendasi"}
        </button>
      </form>

      {error && (
        <div className="mt-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </div>
      )}

      {result && (
        <section className="mt-8">
          <h2 className="text-xl font-semibold">
            Rekomendasi ({result.ringkasan.total_sku} SKU)
          </h2>
          {result.ringkasan.catatan.map((c) => (
            <p key={c} className="mt-1 text-xs text-slate-500">
              {c}
            </p>
          ))}
          <div className="mt-4 space-y-3">
            {result.rekomendasi.map((r) => {
              const style = AKSI_STYLE[r.aksi];
              return (
                <div
                  key={r.sku_id}
                  className="rounded-lg border border-slate-200 bg-white p-4 shadow-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <span className="font-medium">{r.nama_produk}</span>{" "}
                      <span className="text-xs text-slate-400">
                        ({r.sku_id})
                      </span>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-xs font-semibold ${style.className}`}
                    >
                      {style.label}
                      {r.jumlah_unit != null ? ` · ${r.jumlah_unit} unit` : ""}
                    </span>
                  </div>
                  <dl className="mt-2 flex flex-wrap gap-x-6 gap-y-1 text-xs text-slate-500">
                    <div>
                      Forecast {r.horizon_hari} hari:{" "}
                      <b>{r.forecast_permintaan ?? "—"}</b>
                    </div>
                    <div>
                      Stok saat ini: <b>{r.stok_saat_ini}</b>
                    </div>
                    <div>
                      Sisa umur simpan:{" "}
                      <b>
                        {r.sisa_umur_simpan_hari != null
                          ? `${r.sisa_umur_simpan_hari} hari`
                          : "non-perishable"}
                      </b>
                    </div>
                  </dl>
                  <p className="mt-2 text-sm text-slate-700">{r.alasan}</p>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </main>
  );
}
