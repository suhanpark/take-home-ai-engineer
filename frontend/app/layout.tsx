import type { Metadata } from "next";
import type { ReactNode } from "react";
import { AppBootGate } from "@/components/AppBootGate";
import "./globals.css";

export const metadata: Metadata = {
  title: "Claims Copilot",
  description: "Adjuster-facing claims review workspace"
};

export default function RootLayout({
  children
}: Readonly<{
  children: ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <AppBootGate>{children}</AppBootGate>
      </body>
    </html>
  );
}
