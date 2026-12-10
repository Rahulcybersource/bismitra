import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

export const metadata: Metadata = {
  title: "BIS Mitra - AI Assistant for Indian Standards",
  description: "Intelligent assistant for BIS standards, certification schemes, testing labs, and consumer guidance",
  keywords: ["BIS", "Indian Standards", "ISI Mark", "CRS", "Hallmarking", "Certification", "Testing Labs"],
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" className={`${inter.variable} antialiased`}>
      <body className="min-h-screen bg-background font-sans">
        {children}
      </body>
    </html>
  );
}