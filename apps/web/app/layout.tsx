import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "OpenCivic AI", template: "%s | OpenCivic AI" },
  description: "Traceable public-data discovery, analysis, and grounded AI answers"
};

export default function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  return <html lang="en"><body><a className="skip" href="#main">Skip to main content</a>{children}</body></html>;
}
