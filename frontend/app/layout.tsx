import type { Metadata } from "next";
import { Google_Sans_Flex } from "next/font/google";
import { Shell } from "@/components/shell";
import "./globals.css";

// One family for everything. The optical size axis draws large headlines tighter and small text wider.
const type = Google_Sans_Flex({ variable: "--font-studio", subsets: ["latin"], axes: ["opsz"], fallback: ["system-ui", "sans-serif"], adjustFontFallback: false });

export const metadata: Metadata = {
  title: "RenderMind AI",
  description: "Transform knowledge into cinema",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${type.variable} antialiased`}>
      <body className="min-h-dvh">
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
