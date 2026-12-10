import type { CSSProperties } from "react";
import type { Metadata } from "next";
import localFont from "next/font/local";
import "./globals.css";

/**
 * Local fonts only — avoids Google Fonts network hangs during build.
 * Display/reading fall back to Georgia for a bookish serif voice.
 */
const geistSans = localFont({
  src: "./fonts/GeistVF.woff",
  variable: "--font-sans",
  weight: "100 900",
});

const geistMono = localFont({
  src: "./fonts/GeistMonoVF.woff",
  variable: "--font-mono",
  weight: "100 900",
});

export const metadata: Metadata = {
  title: "OmniBook AI",
  description:
    "全龄段高定级 AI 定制阅读本 — 从幼龄绘本到学术精读，一键生成出版级互动书。",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="zh-CN">
      <body
        className={`${geistSans.variable} ${geistMono.variable} font-sans antialiased`}
        style={
          {
            // Bookish serif stacks for display / body reading (no remote fetch)
            ["--font-display"]:
              'Georgia, "Iowan Old Style", "Palatino Linotype", Palatino, serif',
            ["--font-reading"]:
              'Georgia, "Iowan Old Style", "Palatino Linotype", Palatino, serif',
          } as CSSProperties
        }
      >
        {children}
      </body>
    </html>
  );
}
