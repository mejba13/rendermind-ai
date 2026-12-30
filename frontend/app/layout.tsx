import type { Metadata } from "next";
import { Google_Sans } from "next/font/google";
import { Shell } from "@/components/shell";
import "./globals.css";

const type = Google_Sans({ variable: "--font-google-sans", subsets: ["latin"], fallback: ["system-ui", "sans-serif"] });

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
