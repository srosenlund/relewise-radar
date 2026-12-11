import type { Metadata } from "next";
import { Archivo } from "next/font/google";
import "./globals.css";

const archivo = Archivo({ subsets: ["latin"], axes: ["wdth"], variable: "--font-archivo" });

export const metadata: Metadata = {
  title: "Relewise Radar",
  description: "A live competitor and market radar built on the Parallel Monitor API.",
  robots: { index: false },
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${archivo.variable} antialiased`}>
      <body className="min-h-screen px-3 pb-6 pt-3 font-sans sm:px-6 sm:pb-8">{children}</body>
    </html>
  );
}
