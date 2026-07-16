import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StokCerdas — Rekomendasi Stok AI untuk UMKM",
  description:
    "Unggah riwayat penjualan, dapatkan rekomendasi pengadaan stok per produk dari forecasting AI.",
};

// Dijalankan sebelum paint pertama: memasang tema tersimpan ke <html> supaya
// halaman tidak berkedip terang dulu saat pengguna memilih gelap.
const INIT_THEME = `
try {
  var t = localStorage.getItem("tema");
  if (t === "dark" || t === "light") document.documentElement.dataset.theme = t;
} catch (e) {}
`;

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id" suppressHydrationWarning>
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link
          rel="preconnect"
          href="https://fonts.gstatic.com"
          crossOrigin="anonymous"
        />
        <link
          href="https://fonts.googleapis.com/css2?family=Schibsted+Grotesk:wght@500;600;700;800&family=Instrument+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
        <script dangerouslySetInnerHTML={{ __html: INIT_THEME }} />
      </head>
      <body>{children}</body>
    </html>
  );
}
