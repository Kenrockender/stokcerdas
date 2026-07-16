"use client";

import { useEffect, useRef, useState } from "react";

// Diporting dari artifact desain (StokCerdas v3), mock diganti fetch nyata
// ke backend FastAPI. Kontrak data identik dengan app/schemas.py.
// Warna memakai CSS variable (globals.css) supaya tema terang/gelap bisa
// ditukar tanpa menyentuh JSX.

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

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

interface DemoDataset {
  file: string;
  label: string;
}

type Phase = "idle" | "loading" | "results" | "error";
type Tema = "light" | "dark";

const REQUIRED = [
  "sku_id",
  "nama_produk",
  "tanggal",
  "qty_terjual",
  "stok_saat_ini",
];

const BADGE: Record<
  Aksi,
  { bg: string; fg: string; bd: string; text: (r: Rekomendasi) => string }
> = {
  tambah_order: {
    bg: "var(--b-blue-bg)",
    fg: "var(--b-blue-fg)",
    bd: "var(--b-blue-bd)",
    text: (r) => `Tambah order · ${r.jumlah_unit} unit`,
  },
  kurangi_order: {
    bg: "var(--b-amber-bg)",
    fg: "var(--b-amber-fg)",
    bd: "var(--b-amber-bd)",
    text: (r) => `Kurangi order · ${r.jumlah_unit} unit`,
  },
  stok_aman: {
    bg: "var(--b-green-bg)",
    fg: "var(--b-green-fg)",
    bd: "var(--b-green-bd)",
    text: () => "Stok aman",
  },
  data_belum_cukup: {
    bg: "var(--b-gray-bg)",
    fg: "var(--b-gray-fg)",
    bd: "var(--b-gray-bd)",
    text: () => "Data belum cukup",
  },
};

const FILTERS: { key: "semua" | Aksi; label: string }[] = [
  { key: "semua", label: "Semua" },
  { key: "tambah_order", label: "Tambah" },
  { key: "kurangi_order", label: "Kurangi" },
  { key: "stok_aman", label: "Aman" },
  { key: "data_belum_cukup", label: "Data belum cukup" },
];

const STAGES = [
  "Membaca file penjualan",
  "Validasi kolom & baris",
  "Menghitung forecast 7 hari",
];

const MONO = "'IBM Plex Mono',monospace";
const HEAD = "'Schibsted Grotesk',sans-serif";

export default function Home() {
  const [phase, setPhase] = useState<Phase>("idle");
  const [stage, setStage] = useState(0);
  const [file, setFile] = useState<File | null>(null);
  const [cols, setCols] = useState<string[] | null>(null);
  const [missing, setMissing] = useState<string[]>([]);
  const [filter, setFilter] = useState<"semua" | Aksi>("semua");
  const [fileHint, setFileHint] = useState<string | null>(null);
  const [dragging, setDragging] = useState(false);
  const [copied, setCopied] = useState(false);
  const [data, setData] = useState<ApiResponse | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [demoDatasets, setDemoDatasets] = useState<DemoDataset[]>([]);
  const [tema, setTema] = useState<Tema | null>(null);

  const resultsRef = useRef<HTMLElement>(null);
  const uploadRef = useRef<HTMLElement>(null);
  const timers = useRef<ReturnType<typeof setTimeout>[]>([]);

  const clearTimers = () => {
    timers.current.forEach(clearTimeout);
    timers.current = [];
  };

  useEffect(() => {
    fetch(`${API_URL}/api/demo-datasets`)
      .then((r) => r.json())
      .then((d) => setDemoDatasets(d.datasets ?? []))
      .catch(() => setDemoDatasets([]));
    return () => clearTimers();
  }, []);

  // Tema aktual baru diketahui di klien (localStorage / preferensi sistem),
  // jadi ikon toggle dirender setelah mount agar tidak bentrok dengan SSR.
  useEffect(() => {
    const tersimpan = localStorage.getItem("tema");
    if (tersimpan === "dark" || tersimpan === "light") {
      setTema(tersimpan);
    } else {
      setTema(
        window.matchMedia("(prefers-color-scheme: dark)").matches
          ? "dark"
          : "light",
      );
    }
  }, []);

  function gantiTema() {
    const baru: Tema = tema === "dark" ? "light" : "dark";
    setTema(baru);
    document.documentElement.dataset.theme = baru;
    try {
      localStorage.setItem("tema", baru);
    } catch {
      /* mode privat: tema tetap jalan, hanya tidak tersimpan */
    }
  }

  function scrollTo(ref: React.RefObject<HTMLElement | null>) {
    setTimeout(() => {
      const el = ref.current;
      if (el)
        window.scrollTo({
          top: el.getBoundingClientRect().top + window.pageYOffset - 64,
          behavior: "smooth",
        });
    }, 60);
  }

  function parseFile(f: File) {
    f.slice(0, 65536)
      .text()
      .then((t) => {
        const first = t.split(/\r?\n/)[0] || "";
        const parsed = first
          .split(/[,;]/)
          .map((c) => c.trim().toLowerCase().replace(/^"|"$/g, ""))
          .filter(Boolean);
        setFile(f);
        setCols(parsed);
        setMissing(REQUIRED.filter((r) => !parsed.includes(r)));
        setFileHint(null);
        setPhase("idle");
        setErrorMsg(null);
      });
  }

  async function runForecast(demoFile?: string) {
    if (!demoFile) {
      if (!file) {
        setFileHint("Pilih file CSV dulu, atau coba salah satu dataset demo.");
        return;
      }
      if (missing.length) {
        setFileHint("Perbaiki kolom CSV dulu — lihat peringatan di bawah.");
        return;
      }
    }

    clearTimers();
    setPhase("loading");
    setStage(0);
    setFileHint(null);
    setErrorMsg(null);
    setFilter("semua");
    scrollTo(resultsRef);

    // Animasi tahap (visual) berjalan paralel dengan request nyata
    timers.current = [
      setTimeout(() => setStage(1), 380),
      setTimeout(() => setStage(2), 760),
    ];

    const started = Date.now();
    try {
      const body = new FormData();
      if (demoFile) body.append("demo_dataset", demoFile);
      else body.append("file", file as File);

      const res = await fetch(`${API_URL}/api/recommendations`, {
        method: "POST",
        body,
      });
      const json = await res.json();

      // jaga loading minimal ~1.1s supaya tidak berkedip
      const wait = Math.max(0, 1100 - (Date.now() - started));
      await new Promise((r) => setTimeout(r, wait));
      clearTimers();

      if (!res.ok) {
        setErrorMsg(json.detail ?? "Terjadi kesalahan saat memproses file.");
        setPhase("error");
        scrollTo(resultsRef);
        return;
      }
      setData(json as ApiResponse);
      setPhase("results");
      scrollTo(resultsRef);
    } catch {
      clearTimers();
      setErrorMsg(
        "Tidak bisa terhubung ke server. Pastikan backend berjalan (docker compose up).",
      );
      setPhase("error");
      scrollTo(resultsRef);
    }
  }

  function downloadSample() {
    const items: [string, string, number, string][] = [
      ["SKU001", "Roti Tawar Keluarga", 90, "4"],
      ["SKU002", "Susu UHT 1L", 40, "30"],
      ["SKU003", "Sabun Mandi Batang", 35, ""],
    ];
    const base = [12, 15, 6];
    const rows = [
      "sku_id,nama_produk,tanggal,qty_terjual,stok_saat_ini,sisa_umur_simpan_hari",
    ];
    for (let d = 13; d >= 0; d--) {
      const dt = new Date(Date.now() - d * 86400000).toISOString().slice(0, 10);
      items.forEach((it, i) => {
        rows.push(
          `${it[0]},${it[1]},${dt},${base[i] + ((d * 7 + i * 3) % 5)},${it[2]},${it[3]}`,
        );
      });
    }
    const url = URL.createObjectURL(
      new Blob([rows.join("\n")], { type: "text/csv" }),
    );
    const a = document.createElement("a");
    a.href = url;
    a.download = "contoh-penjualan-toko-kelontong.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  function copyOrders(recs: Rekomendasi[]) {
    const lines = recs
      .filter((r) => r.jumlah_unit != null)
      .map(
        (r) =>
          `${r.nama_produk} (${r.sku_id}) — ${
            r.aksi === "tambah_order" ? "tambah" : "kurangi"
          } ${r.jumlah_unit} unit`,
      );
    const txt = ["Daftar order — StokCerdas", ...lines].join("\n");
    const done = () => {
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    };
    if (navigator.clipboard?.writeText)
      navigator.clipboard.writeText(txt).then(done, done);
    else done();
  }

  // ---- derived view state ----
  const showError = phase === "error";
  const showLoading = phase === "loading";
  const showResults = phase === "results" && !!data;
  const showResultsHeader = showError || showLoading || showResults;

  const recs = data?.rekomendasi ?? [];
  const counts = { tambah_order: 0, kurangi_order: 0, stok_aman: 0, data_belum_cukup: 0 };
  recs.forEach((r) => counts[r.aksi]++);
  const filtered = recs.filter((r) => filter === "semua" || r.aksi === filter);

  return (
    <div style={{ minHeight: "100vh", display: "flex", flexDirection: "column" }}>
      {/* ============ TOP BAR ============ */}
      <header
        style={{
          background: "var(--topbar-bg)",
          backdropFilter: "blur(8px)",
          borderBottom: "1px solid var(--border)",
          position: "sticky",
          top: 0,
          zIndex: 20,
        }}
      >
        <div
          style={{
            maxWidth: 1080,
            margin: "0 auto",
            padding: "14px 24px",
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
            gap: 12,
          }}
        >
          <div style={{ display: "flex", alignItems: "baseline", gap: 10 }}>
            <div style={{ display: "flex", alignItems: "center", gap: 9 }}>
              <div
                style={{
                  width: 28,
                  height: 28,
                  borderRadius: 8,
                  background: "var(--brand)",
                  display: "flex",
                  alignItems: "center",
                  justifyContent: "center",
                  transform: "translateY(5px)",
                }}
              >
                <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--brand-on)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
                  <polyline points="22 7 13.5 15.5 8.5 10.5 2 17" />
                  <polyline points="16 7 22 7 22 13" />
                </svg>
              </div>
              <span style={{ fontFamily: HEAD, fontWeight: 800, fontSize: 19, letterSpacing: "-0.02em" }}>
                StokCerdas
              </span>
            </div>
            <span style={{ fontFamily: MONO, fontSize: 10.5, color: "var(--text-5)" }}>v0.2-beta</span>
          </div>
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span
              style={{
                fontSize: 12,
                fontWeight: 600,
                color: "var(--brand)",
                background: "var(--brand-bg)",
                border: "1px solid var(--brand-border)",
                borderRadius: 999,
                padding: "5px 13px",
                whiteSpace: "nowrap",
              }}
            >
              AI Forecasting untuk UMKM
            </span>
            <button
              onClick={gantiTema}
              className="sc-outline"
              aria-label={tema === "dark" ? "Ganti ke tema terang" : "Ganti ke tema gelap"}
              title={tema === "dark" ? "Tema terang" : "Tema gelap"}
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                width: 34,
                height: 34,
                borderRadius: 9,
                background: "var(--surface)",
                border: "1px solid var(--border-soft)",
                color: "var(--text-3)",
                cursor: "pointer",
                transition: "background 150ms ease",
                flexShrink: 0,
              }}
            >
              {tema === "dark" ? (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <circle cx="12" cy="12" r="4" />
                  <path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41" />
                </svg>
              ) : (
                <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                  <path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z" />
                </svg>
              )}
            </button>
          </div>
        </div>
      </header>

      <main style={{ flex: 1, width: "100%" }}>
        {/* ============ HERO ============ */}
        <section style={{ background: "var(--surface)", borderBottom: "1px solid var(--border)" }}>
          <div
            style={{
              maxWidth: 1080,
              margin: "0 auto",
              padding: "64px 24px 72px",
              display: "flex",
              flexWrap: "wrap",
              gap: 48,
              alignItems: "center",
            }}
          >
            <div style={{ flex: "1 1 460px", display: "flex", flexDirection: "column", gap: 20, minWidth: 0 }}>
              <span style={{ fontFamily: MONO, fontSize: 12, fontWeight: 500, color: "var(--brand)", letterSpacing: "0.06em" }}>
                FORECAST PERMINTAAN · HORIZON 7 HARI
              </span>
              <h1 style={{ margin: 0, fontFamily: HEAD, fontSize: "clamp(38px,5.5vw,60px)", fontWeight: 800, letterSpacing: "-0.035em", lineHeight: 1.02 }}>
                Stok pas,
                <br />
                untung maksimal.
              </h1>
              <p style={{ margin: 0, fontSize: 17, lineHeight: 1.65, color: "var(--text-3)", maxWidth: 480 }}>
                Unggah riwayat penjualan toko Anda — AI meramal permintaan 7 hari ke depan dan menyusun rekomendasi order per produk. Jelas alasannya, tanpa istilah rumit.
              </p>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 12, marginTop: 4 }}>
                <button
                  onClick={() => scrollTo(uploadRef)}
                  className="sc-primary"
                  style={{ fontFamily: "inherit", fontSize: 15, fontWeight: 600, color: "var(--brand-on)", background: "var(--brand)", border: "none", borderRadius: 10, padding: "13px 24px", cursor: "pointer", transition: "background 150ms ease", minHeight: 44, boxShadow: "var(--shadow-brand)" }}
                >
                  Mulai analisis — gratis
                </button>
                {demoDatasets.length > 0 && (
                  <button
                    onClick={() => runForecast(demoDatasets[0].file)}
                    className="sc-outline"
                    style={{ fontFamily: "inherit", fontSize: 15, fontWeight: 600, color: "var(--text-2)", background: "var(--surface)", border: "1px solid var(--border-soft)", borderRadius: 10, padding: "13px 20px", cursor: "pointer", transition: "background 150ms ease", minHeight: 44 }}
                  >
                    Coba dataset demo
                  </button>
                )}
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "10px 24px", marginTop: 12, borderTop: "1px solid var(--border-3)", paddingTop: 16 }}>
                {[
                  { icon: <><polyline points="22 7 13.5 15.5 8.5 10.5 2 17" /><polyline points="16 7 22 7 22 13" /></>, label: "Forecast AI per produk" },
                  { icon: <><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" /><line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" /></>, label: "Hitung risiko kadaluarsa" },
                  { icon: <><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" /><polyline points="14 2 14 8 20 8" /><line x1="16" y1="13" x2="8" y2="13" /><line x1="16" y1="17" x2="8" y2="17" /></>, label: "Tanpa install — cukup CSV" },
                ].map((t) => (
                  <div key={t.label} style={{ display: "flex", alignItems: "center", gap: 7, fontSize: 13.5, fontWeight: 500, color: "var(--text-3)" }}>
                    <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="var(--brand)" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round">
                      {t.icon}
                    </svg>
                    {t.label}
                  </div>
                ))}
              </div>
            </div>

            {/* Vignette contoh hasil */}
            <div style={{ flex: "0 1 400px", minWidth: 300, position: "relative", padding: "28px 12px", backgroundImage: "radial-gradient(var(--dot-grid) 1px,transparent 1px)", backgroundSize: "22px 22px" }}>
              <div style={{ position: "absolute", top: 6, right: 4, background: "var(--vignette-chip-bg)", color: "var(--vignette-chip-fg)", fontFamily: MONO, fontSize: 10.5, padding: "5px 10px", borderRadius: 6, zIndex: 3, boxShadow: "0 4px 12px rgba(11,59,56,0.25)" }}>
                contoh hasil rekomendasi
              </div>
              <div style={{ background: "var(--surface)", border: "1px solid var(--border-2)", borderRadius: 14, padding: "16px 18px", boxShadow: "var(--shadow-float)", transform: "rotate(-1.2deg)", position: "relative", zIndex: 2, display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "flex-start" }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
                    <span style={{ fontFamily: HEAD, fontSize: 15, fontWeight: 700 }}>Susu UHT 1L</span>
                    <span style={{ fontSize: 11, color: "var(--text-5)", fontFamily: MONO }}>SKU002</span>
                  </div>
                  <span style={{ fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 999, whiteSpace: "nowrap", background: "var(--b-blue-bg)", color: "var(--b-blue-fg)", border: "1px solid var(--b-blue-bd)" }}>
                    Tambah order · 84 unit
                  </span>
                </div>
                <p style={{ margin: 0, fontSize: 12.5, lineHeight: 1.55, color: "var(--text-3)" }}>
                  Stok saat ini (40) di bawah proyeksi permintaan 7 hari (105 unit) plus stok pengaman.
                </p>
              </div>
              <div style={{ background: "var(--surface)", border: "1px solid var(--border-2)", borderRadius: 14, padding: "16px 18px", boxShadow: "var(--shadow-float)", transform: "rotate(1.4deg) translateY(-6px)", marginLeft: 26, position: "relative", zIndex: 1, display: "flex", flexDirection: "column", gap: 10 }}>
                <div style={{ display: "flex", justifyContent: "space-between", gap: 10, alignItems: "flex-start" }}>
                  <div style={{ display: "flex", flexDirection: "column", gap: 1 }}>
                    <span style={{ fontFamily: HEAD, fontSize: 15, fontWeight: 700 }}>Roti Tawar Keluarga</span>
                    <span style={{ fontSize: 11, color: "var(--text-5)", fontFamily: MONO }}>SKU001</span>
                  </div>
                  <span style={{ display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12, fontWeight: 600, padding: "4px 10px", borderRadius: 999, whiteSpace: "nowrap", background: "var(--b-amber-bg)", color: "var(--b-amber-fg)", border: "1px solid var(--b-amber-bd)" }}>
                    <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round">
                      <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                      <line x1="12" y1="9" x2="12" y2="13" />
                      <line x1="12" y1="17" x2="12.01" y2="17" />
                    </svg>
                    Kurangi order · 52 unit
                  </span>
                </div>
                <p style={{ margin: 0, fontSize: 12.5, lineHeight: 1.55, color: "var(--text-3)" }}>
                  Sisa umur simpan 4 hari — kelebihan stok berisiko kadaluarsa sebelum terjual.
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* ============ CARA KERJA ============ */}
        <section style={{ maxWidth: 1080, margin: "0 auto", padding: "48px 24px 8px", width: "100%" }}>
          <SectionHeading num="01" title="Cara kerja" />
          <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(240px,1fr))", gap: 16 }}>
            {[
              ["Langkah 1", "Unggah CSV penjualan", "Riwayat penjualan harian minimal 14 hari — ekspor dari kasir atau catatan Excel."],
              ["Langkah 2", "AI meramal permintaan", "Model forecasting memproyeksikan penjualan 7 hari ke depan untuk tiap produk."],
              ["Langkah 3", "Terima rekomendasi order", "Tambah, kurangi, atau tahan — lengkap dengan jumlah unit dan alasannya."],
            ].map(([step, title, desc]) => (
              <div key={step} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12, padding: "18px 20px", display: "flex", flexDirection: "column", gap: 6 }}>
                <span style={{ fontFamily: MONO, fontSize: 12, color: "var(--brand)", fontWeight: 600 }}>{step}</span>
                <span style={{ fontSize: 15, fontWeight: 600 }}>{title}</span>
                <span style={{ fontSize: 13, color: "var(--text-4)", lineHeight: 1.55 }}>{desc}</span>
              </div>
            ))}
          </div>
        </section>

        {/* ============ UPLOAD ============ */}
        <section ref={uploadRef} style={{ maxWidth: 1080, margin: "0 auto", padding: "40px 24px 8px", width: "100%" }}>
          <SectionHeading num="02" title="Mulai analisis" />

          <div style={{ background: "var(--surface)", border: "1px solid var(--border-2)", borderRadius: 16, boxShadow: "var(--shadow-panel)", padding: 26, display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(280px,1fr))", gap: 26 }}>
            <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
              <label
                onDragOver={(e) => { e.preventDefault(); if (!dragging) setDragging(true); }}
                onDragLeave={() => setDragging(false)}
                onDrop={(e) => { e.preventDefault(); setDragging(false); const f = e.dataTransfer.files?.[0]; if (f) parseFile(f); }}
                style={{
                  display: "flex",
                  flexDirection: "column",
                  alignItems: "center",
                  justifyContent: "center",
                  gap: 10,
                  padding: "34px 22px",
                  border: `1.5px dashed ${dragging ? "var(--brand)" : file ? (missing.length ? "var(--err-bd)" : "var(--brand-accent)") : "var(--border-dash)"}`,
                  background: dragging ? "var(--brand-bg)" : "var(--surface-2)",
                  borderRadius: 14,
                  cursor: "pointer",
                  textAlign: "center",
                  transition: "background 150ms ease,border-color 150ms ease",
                  minHeight: 190,
                  position: "relative",
                }}
              >
                <input
                  type="file"
                  accept=".csv,text/csv"
                  onChange={(e) => { const f = e.target.files?.[0]; if (f) parseFile(f); }}
                  style={{ position: "absolute", width: 1, height: 1, opacity: 0, overflow: "hidden" }}
                  aria-label="Pilih file CSV riwayat penjualan"
                />
                {!file ? (
                  <>
                    <div style={{ width: 46, height: 46, borderRadius: 12, background: "var(--brand)", display: "flex", alignItems: "center", justifyContent: "center", boxShadow: "0 4px 10px rgba(15,118,110,0.28)" }}>
                      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="var(--brand-on)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                        <polyline points="17 8 12 3 7 8" />
                        <line x1="12" y1="3" x2="12" y2="15" />
                      </svg>
                    </div>
                    <div style={{ fontSize: 15.5, fontWeight: 600 }}>Letakkan file CSV Anda</div>
                    <div style={{ fontSize: 13, color: "var(--text-4)" }}>
                      Tarik &amp; letakkan di sini, atau{" "}
                      <span style={{ color: "var(--brand)", fontWeight: 600, textDecoration: "underline" }}>pilih file</span>
                    </div>
                  </>
                ) : (
                  <>
                    <div style={{ width: 46, height: 46, borderRadius: 12, background: "var(--brand-bg)", border: "1px solid var(--brand-border-2)", display: "flex", alignItems: "center", justifyContent: "center" }}>
                      <svg width="21" height="21" viewBox="0 0 24 24" fill="none" stroke="var(--brand)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
                        <path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z" />
                        <polyline points="14 2 14 8 20 8" />
                      </svg>
                    </div>
                    <div style={{ fontSize: 15, fontWeight: 600, wordBreak: "break-all" }}>{file.name}</div>
                    <div style={{ fontSize: 12.5, color: "var(--text-4)", fontVariantNumeric: "tabular-nums" }}>
                      {(file.size / 1024).toFixed(1)} KB
                    </div>
                    <button
                      onClick={(e) => { e.preventDefault(); e.stopPropagation(); setFile(null); setCols(null); setMissing([]); setFileHint(null); }}
                      className="sc-soft"
                      style={{ fontFamily: "inherit", display: "inline-flex", alignItems: "center", gap: 5, fontSize: 12.5, fontWeight: 600, color: "var(--text-6)", background: "var(--surface-3)", border: "1px solid var(--border-2)", borderRadius: 8, padding: "5px 12px", cursor: "pointer", transition: "background 150ms ease" }}
                    >
                      <svg width="11" height="11" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round">
                        <line x1="18" y1="6" x2="6" y2="18" />
                        <line x1="6" y1="6" x2="18" y2="18" />
                      </svg>
                      Hapus file
                    </button>
                  </>
                )}
              </label>

              {file && cols && (
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }} aria-live="polite">
                  <span style={{ fontSize: 12, color: "var(--text-4)", marginRight: 2 }}>Cek kolom:</span>
                  {REQUIRED.map((r) => {
                    const ok = cols.includes(r);
                    return (
                      <span key={r} style={{ display: "inline-flex", alignItems: "center", gap: 4, fontFamily: MONO, fontSize: 11, padding: "3px 9px", borderRadius: 999, background: ok ? "var(--brand-bg)" : "var(--err-bg)", color: ok ? "var(--brand)" : "var(--err-text)", border: `1px solid ${ok ? "var(--brand-border-2)" : "var(--err-bd)"}` }}>
                        {ok ? (
                          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12" /></svg>
                        ) : (
                          <svg width="10" height="10" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3" strokeLinecap="round"><line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" /></svg>
                        )}
                        {r}
                      </span>
                    );
                  })}
                </div>
              )}
            </div>

            <div style={{ display: "flex", flexDirection: "column", gap: 14, justifyContent: "center" }}>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                <h3 style={{ margin: 0, fontFamily: HEAD, fontSize: 19, fontWeight: 700, letterSpacing: "-0.01em" }}>Unggah data penjualan</h3>
                <p style={{ margin: 0, fontSize: 14, color: "var(--text-4)" }}>File CSV riwayat penjualan harian per produk.</p>
              </div>
              <div style={{ background: "var(--surface-2)", border: "1px solid var(--border-3)", borderRadius: 10, padding: "12px 14px", display: "flex", flexDirection: "column", gap: 8 }}>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5, alignItems: "center" }}>
                  <span style={{ fontSize: 11.5, fontWeight: 600, color: "var(--text-6)", textTransform: "uppercase", letterSpacing: "0.04em", marginRight: 3 }}>Wajib</span>
                  {["sku_id", "nama_produk", "tanggal", "qty_terjual", "stok_saat_ini"].map((c) => (
                    <span key={c} style={{ fontFamily: MONO, fontSize: 11, color: "var(--text-2)", background: "var(--surface)", border: "1px solid var(--border-2)", borderRadius: 6, padding: "2px 8px" }}>{c}</span>
                  ))}
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 5, alignItems: "center" }}>
                  <span style={{ fontSize: 11.5, fontWeight: 600, color: "var(--text-5)", textTransform: "uppercase", letterSpacing: "0.04em", marginRight: 3 }}>Opsional</span>
                  <span style={{ fontFamily: MONO, fontSize: 11, color: "var(--text-6)", background: "var(--surface)", border: "1px dashed var(--border-soft)", borderRadius: 6, padding: "2px 8px" }}>sisa_umur_simpan_hari</span>
                </div>
                <div style={{ fontSize: 12, color: "var(--text-5)", borderTop: "1px solid var(--border-3)", paddingTop: 8 }}>
                  Format tanggal YYYY-MM-DD · maks 200 SKU / 5 MB · riwayat min 14 hari ·{" "}
                  <button onClick={downloadSample} className="sc-linkbtn" style={{ fontFamily: "inherit", fontSize: 12, fontWeight: 600, color: "var(--brand)", background: "none", border: "none", padding: 0, cursor: "pointer", textDecoration: "underline" }}>
                    unduh contoh CSV
                  </button>
                </div>
              </div>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center" }}>
                <button onClick={() => runForecast()} className="sc-primary" style={{ fontFamily: "inherit", fontSize: 15, fontWeight: 600, color: "var(--brand-on)", background: "var(--brand)", border: "none", borderRadius: 10, padding: "12px 22px", cursor: "pointer", transition: "background 150ms ease", minHeight: 44 }}>
                  Buat Rekomendasi
                </button>
              </div>
              {demoDatasets.length > 0 && (
                <div style={{ borderTop: "1px solid var(--border-3)", paddingTop: 12, display: "flex", flexDirection: "column", gap: 8 }}>
                  <span style={{ fontSize: 12.5, color: "var(--text-4)" }}>
                    Belum punya file? Coba dataset bawaan:
                  </span>
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                    {demoDatasets.map((d) => (
                      <button
                        key={d.file}
                        onClick={() => runForecast(d.file)}
                        className="sc-demo"
                        style={{ fontFamily: "inherit", fontSize: 13.5, fontWeight: 600, color: "var(--brand)", background: "var(--surface)", border: "1px solid var(--brand-border-2)", borderRadius: 10, padding: "10px 16px", cursor: "pointer", transition: "background 150ms ease", minHeight: 40 }}
                      >
                        {d.label}
                      </button>
                    ))}
                  </div>
                </div>
              )}
              {fileHint && (
                <span style={{ fontSize: 13, color: "var(--b-amber-fg)" }} role="status">{fileHint}</span>
              )}
            </div>
          </div>

          {missing.length > 0 && (
            <div role="alert" style={{ display: "flex", gap: 12, background: "var(--err-bg)", border: "1px solid var(--err-bd)", borderRadius: 12, padding: "16px 18px", marginTop: 14 }}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--err-icon)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0, marginTop: 2 }}>
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
              <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
                <div style={{ fontSize: 14.5, fontWeight: 600, color: "var(--err-title)" }}>Kolom wajib tidak ditemukan: {missing.join(", ")}.</div>
                <div style={{ fontSize: 13.5, color: "var(--err-text)" }}>
                  Kolom yang dibutuhkan: <span style={{ fontFamily: MONO }}>sku_id, nama_produk, tanggal, qty_terjual, stok_saat_ini</span>.
                </div>
              </div>
            </div>
          )}
        </section>

        {/* ============ RESULTS ============ */}
        <section ref={resultsRef} aria-live="polite" style={{ maxWidth: 1080, margin: "0 auto", padding: "40px 24px 16px", width: "100%" }}>
          {showResultsHeader && <SectionHeading num="03" title="Hasil rekomendasi" />}

          {showError && (
            <div role="alert" style={{ display: "flex", gap: 12, background: "var(--err-bg)", border: "1px solid var(--err-bd)", borderRadius: 12, padding: "16px 18px" }}>
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="var(--err-icon)" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" style={{ flexShrink: 0, marginTop: 2 }}>
                <path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" />
                <line x1="12" y1="9" x2="12" y2="13" />
                <line x1="12" y1="17" x2="12.01" y2="17" />
              </svg>
              <div style={{ fontSize: 14.5, fontWeight: 600, color: "var(--err-title)", lineHeight: 1.55 }}>{errorMsg}</div>
            </div>
          )}

          {showLoading && (
            <div style={{ display: "flex", flexDirection: "column", gap: 18 }}>
              <div style={{ display: "flex", flexDirection: "column", gap: 8, background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 12, padding: "16px 18px", maxWidth: 380 }}>
                {STAGES.map((label, i) => {
                  const done = i < stage, active = i === stage;
                  return (
                    <div key={label} style={{ display: "flex", alignItems: "center", gap: 10, fontSize: 13.5, fontWeight: 500, color: done ? "var(--brand)" : active ? "var(--text)" : "var(--text-5)" }}>
                      {done ? (
                        <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="var(--brand)" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12" /></svg>
                      ) : active ? (
                        <span style={{ width: 13, height: 13, border: "2px solid var(--brand-border)", borderTopColor: "var(--brand)", borderRadius: "50%", display: "inline-block", animation: "scSpin 700ms linear infinite" }} />
                      ) : (
                        <span style={{ width: 13, height: 13, border: "1.5px solid var(--border-soft)", borderRadius: "50%", display: "inline-block" }} />
                      )}
                      {label}
                    </div>
                  );
                })}
              </div>
              {[1, 2, 3].map((s) => (
                <div key={s} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 14, padding: 20, display: "flex", flexDirection: "column", gap: 12, animation: "scPulse 1.4s ease-in-out infinite" }}>
                  <div style={{ display: "flex", justifyContent: "space-between", gap: 12 }}>
                    <div style={{ height: 16, width: "40%", background: "var(--skeleton)", borderRadius: 6 }} />
                    <div style={{ height: 24, width: 140, background: "var(--skeleton)", borderRadius: 999 }} />
                  </div>
                  <div style={{ height: 12, width: "85%", background: "var(--skeleton-2)", borderRadius: 6 }} />
                  <div style={{ height: 12, width: "60%", background: "var(--skeleton-2)", borderRadius: 6 }} />
                </div>
              ))}
            </div>
          )}

          {showResults && data && (
            <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: "10px 16px", alignItems: "center", justifyContent: "space-between" }}>
                <h3 style={{ margin: 0, fontFamily: HEAD, fontSize: 24, fontWeight: 800, letterSpacing: "-0.02em" }}>Rekomendasi order</h3>
                <button
                  onClick={() => copyOrders(recs)}
                  style={{ fontFamily: "inherit", display: "inline-flex", alignItems: "center", gap: 7, fontSize: 13.5, fontWeight: 600, color: copied ? "var(--brand)" : "var(--text-2)", background: copied ? "var(--brand-bg)" : "var(--surface)", border: `1px solid ${copied ? "var(--brand-border-2)" : "var(--border-soft)"}`, borderRadius: 9, padding: "9px 14px", cursor: "pointer", transition: "background 150ms ease,color 150ms ease" }}
                >
                  {copied ? (
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12" /></svg>
                  ) : (
                    <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><rect x="9" y="9" width="13" height="13" rx="2" ry="2" /><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1" /></svg>
                  )}
                  {copied ? "Tersalin ke clipboard" : "Salin daftar order"}
                </button>
              </div>

              <div style={{ display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(130px,1fr))", gap: 1, background: "var(--border-2)", border: "1px solid var(--border-2)", borderRadius: 12, overflow: "hidden" }}>
                {[
                  { label: "Total SKU", value: data.ringkasan.total_sku, bg: "var(--stat-hero-bg)", vc: "var(--stat-hero-fg)", lc: "var(--text-5)" },
                  { label: "Tambah order", value: counts.tambah_order, bg: "var(--surface)", vc: "var(--b-blue-fg)", lc: "var(--text-6)" },
                  { label: "Kurangi order", value: counts.kurangi_order, bg: "var(--surface)", vc: "var(--b-amber-fg)", lc: "var(--text-6)" },
                  { label: "Stok aman", value: counts.stok_aman, bg: "var(--surface)", vc: "var(--b-green-fg)", lc: "var(--text-6)" },
                  { label: "Data belum cukup", value: counts.data_belum_cukup, bg: "var(--surface)", vc: "var(--b-gray-fg)", lc: "var(--text-6)" },
                  ...(data.ringkasan.baris_diskip > 0
                    ? [{ label: "Baris di-skip", value: data.ringkasan.baris_diskip, bg: "var(--surface)", vc: "var(--err-icon)", lc: "var(--text-6)" }]
                    : []),
                ].map((st) => (
                  <div key={st.label} style={{ background: st.bg, padding: "14px 16px", display: "flex", flexDirection: "column", gap: 2 }}>
                    <span style={{ fontSize: 24, fontWeight: 800, fontVariantNumeric: "tabular-nums", fontFamily: HEAD, color: st.vc }}>{st.value}</span>
                    <span style={{ fontSize: 12, color: st.lc }}>{st.label}</span>
                  </div>
                ))}
              </div>

              {data.ringkasan.catatan.map((c) => (
                <p key={c} style={{ margin: 0, fontSize: 12.5, color: "var(--text-5)", fontStyle: "italic" }}>{c}</p>
              ))}

              <div role="group" aria-label="Filter rekomendasi" style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                {FILTERS.map((f) => {
                  const active = filter === f.key;
                  const n = f.key === "semua" ? recs.length : counts[f.key];
                  return (
                    <button key={f.key} onClick={() => setFilter(f.key)} aria-pressed={active} style={{ fontFamily: "inherit", fontSize: 13.5, fontWeight: 600, padding: "7px 14px", borderRadius: 999, cursor: "pointer", transition: "background 150ms ease", background: active ? "var(--brand)" : "var(--surface)", color: active ? "var(--brand-on)" : "var(--text-2)", border: `1px solid ${active ? "var(--brand)" : "var(--border-2)"}`, fontVariantNumeric: "tabular-nums" }}>
                      {f.label} · {n}
                    </button>
                  );
                })}
              </div>

              {filtered.length === 0 ? (
                <div style={{ border: "1.5px dashed var(--border-soft)", borderRadius: 14, padding: "36px 24px", textAlign: "center", display: "flex", flexDirection: "column", gap: 8, alignItems: "center" }}>
                  <span style={{ fontSize: 14.5, fontWeight: 600, color: "var(--text-3)" }}>Tidak ada produk dalam kategori ini</span>
                  <button onClick={() => setFilter("semua")} className="sc-linkbtn" style={{ fontFamily: "inherit", fontSize: 13, fontWeight: 600, color: "var(--brand)", background: "none", border: "none", cursor: "pointer", textDecoration: "underline", padding: 0 }}>
                    Tampilkan semua
                  </button>
                </div>
              ) : (
                <div style={{ display: "flex", flexDirection: "column", gap: 12 }}>
                  {filtered.map((r, i) => {
                    const b = BADGE[r.aksi];
                    const warn = r.aksi === "kurangi_order" && r.sisa_umur_simpan_hari != null && r.sisa_umur_simpan_hari <= r.horizon_hari;
                    return (
                      <article key={r.sku_id} style={{ background: "var(--surface)", border: "1px solid var(--border)", borderRadius: 14, boxShadow: "var(--shadow-card)", animation: "scIn 320ms ease both", animationDelay: `${i * 70}ms`, display: "grid", gridTemplateColumns: "auto 1fr", gap: 16, padding: 20 }}>
                        <div style={{ width: 40, height: 40, borderRadius: 11, background: b.bg, border: `1px solid ${b.bd}`, display: "flex", alignItems: "center", justifyContent: "center", color: b.fg }}>
                          {r.aksi === "tambah_order" && <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="7" y1="17" x2="17" y2="7" /><polyline points="7 7 17 7 17 17" /></svg>}
                          {r.aksi === "kurangi_order" && <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><line x1="7" y1="7" x2="17" y2="17" /><polyline points="17 7 17 17 7 17" /></svg>}
                          {r.aksi === "stok_aman" && <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round"><polyline points="20 6 9 17 4 12" /></svg>}
                          {r.aksi === "data_belum_cukup" && <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round"><circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3" /><line x1="12" y1="17" x2="12.01" y2="17" /></svg>}
                        </div>
                        <div style={{ display: "flex", flexDirection: "column", gap: 12, minWidth: 0 }}>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 16px", alignItems: "flex-start", justifyContent: "space-between" }}>
                            <div style={{ display: "flex", flexDirection: "column", gap: 2, minWidth: 0 }}>
                              <span style={{ fontFamily: HEAD, fontSize: 17, fontWeight: 700, letterSpacing: "-0.01em" }}>{r.nama_produk}</span>
                              <span style={{ fontSize: 12, color: "var(--text-5)", fontFamily: MONO }}>{r.sku_id}</span>
                            </div>
                            <span style={{ display: "inline-flex", alignItems: "center", gap: 6, fontSize: 13, fontWeight: 600, padding: "5px 12px", borderRadius: 999, whiteSpace: "nowrap", background: b.bg, color: b.fg, border: `1px solid ${b.bd}` }}>
                              {warn && (
                                <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-label="Peringatan kadaluarsa"><path d="M10.29 3.86 1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z" /><line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" /></svg>
                              )}
                              {b.text(r)}
                            </span>
                          </div>
                          <p style={{ margin: 0, fontSize: 14.5, lineHeight: 1.62, color: "var(--text-2)" }}>{r.alasan}</p>
                          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 32px", borderTop: "1px solid var(--border-3)", paddingTop: 12 }}>
                            <Stat label={`Forecast ${r.horizon_hari} hari`} value={r.forecast_permintaan == null ? "—" : `${r.forecast_permintaan} unit`} />
                            <Stat label="Stok saat ini" value={`${r.stok_saat_ini} unit`} />
                            <Stat label="Sisa umur simpan" value={r.sisa_umur_simpan_hari == null ? "non-perishable" : `${r.sisa_umur_simpan_hari} hari`} />
                          </div>
                        </div>
                      </article>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </section>
      </main>

      {/* ============ FOOTER ============ */}
      <footer style={{ background: "var(--footer-bg)", marginTop: 56 }}>
        <div style={{ maxWidth: 1080, margin: "0 auto", padding: 24, display: "flex", flexWrap: "wrap", gap: "8px 32px", justifyContent: "space-between", alignItems: "center" }}>
          <span style={{ fontSize: 13, color: "#94a3b8", maxWidth: 520, lineHeight: 1.6 }}>
            Rekomendasi bersifat estimasi — keputusan akhir tetap di tangan Anda.
          </span>
          <span style={{ fontFamily: MONO, fontSize: 11, color: "#64748b" }}>
            model dilatih di atas data FreshRetailNet-50K
          </span>
        </div>
      </footer>
    </div>
  );
}

function SectionHeading({ num, title }: { num: string; title: string }) {
  return (
    <div style={{ display: "flex", alignItems: "baseline", gap: 14, marginBottom: 20 }}>
      <span style={{ fontFamily: MONO, fontSize: 12, color: "var(--text-5)" }}>{num}</span>
      <h2 style={{ margin: 0, fontFamily: HEAD, fontSize: 15, fontWeight: 700, letterSpacing: "0.02em", textTransform: "uppercase", color: "var(--text-2)" }}>{title}</h2>
      <div style={{ flex: 1, borderTop: "1px solid var(--border-2)", transform: "translateY(-3px)" }} />
    </div>
  );
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 1, minWidth: 105 }}>
      <span style={{ fontSize: 11, color: "var(--text-5)", textTransform: "uppercase", letterSpacing: "0.05em", fontFamily: MONO }}>{label}</span>
      <span style={{ fontSize: 14.5, fontWeight: 600, fontVariantNumeric: "tabular-nums" }}>{value}</span>
    </div>
  );
}
