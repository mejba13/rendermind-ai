import type { Metadata } from "next";
import { Bricolage_Grotesque, Hanken_Grotesk } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const heading = Bricolage_Grotesque({ variable: "--font-heading", subsets: ["latin"] });
const body = Hanken_Grotesk({ variable: "--font-body", subsets: ["latin"] });

export const metadata: Metadata = {
  title: "RenderMind AI",
  description: "Turn lessons into narrated, checked 4K videos",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${heading.variable} ${body.variable} antialiased`}>
      <body className="min-h-dvh">
        <header className="flex h-14 items-center border-b border-line px-4 md:px-8">
          <Link href="/" className="font-display text-lg font-semibold">
            RenderMind AI
          </Link>
        </header>
        {children}
      </body>
    </html>
  );
}
