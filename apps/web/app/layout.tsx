import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Footflow | Manufacturing Operations",
  description: "Leather footwear order and production management",
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
