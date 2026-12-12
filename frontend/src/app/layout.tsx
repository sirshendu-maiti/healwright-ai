import type { Metadata } from "next";
import { Toaster } from "sonner";
import { AppProvider } from "@/lib/auth-context";
import { AppShell } from "@/components/layout/AppShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "HealWright AI — Self-Healing UI Automation Platform",
  description:
    "AI-powered Playwright self-healing UI automation framework with DOM fingerprinting, weighted similarity scoring, analytics, and CI/CD integration.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className="dark" suppressHydrationWarning>
      <body>
        <AppProvider>
          <AppShell>{children}</AppShell>
          <Toaster richColors position="top-right" />
        </AppProvider>
      </body>
    </html>
  );
}
