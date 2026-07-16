import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "StokCerdas",
  description:
    "Rekomendasi pengadaan stok berbasis forecasting AI untuk UMKM retail",
};

export default function RootLayout({
  children,
}: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="id">
      <body className="min-h-screen bg-slate-50 text-slate-900 antialiased">
        {children}
      </body>
    </html>
  );
}
