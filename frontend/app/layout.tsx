import type { Metadata } from "next";
import { Google_Sans_Flex, Inter } from "next/font/google";
import { Shell } from "@/components/shell";
import "./globals.css";

const interfaceFont = Inter({ variable: "--font-interface", subsets: ["latin"], display: "swap" });
const type = Google_Sans_Flex({ variable: "--font-studio", subsets: ["latin"], axes: ["opsz"], fallback: ["system-ui", "sans-serif"], adjustFontFallback: false });

export const metadata: Metadata = {
  title: "RenderMind AI",
  description: "Transform knowledge into cinema",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${type.variable} ${interfaceFont.variable} antialiased`}>
      <body className="min-h-dvh">
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
