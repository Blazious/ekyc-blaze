import type { Metadata } from "next"

import { QueryProvider } from "@/components/providers/query-provider"

import "./globals.css"

export const metadata: Metadata = {
  title: "SecureKYC - Advanced Identity Verification",
  description: "Enterprise-grade KYC platform with face recognition, OCR, and multi-signal fraud detection. Secure customer onboarding in minutes.",
  keywords: ["KYC", "identity verification", "face recognition", "compliance", "financial", "onboarding"],
  openGraph: {
    title: "SecureKYC - Secure Customer Onboarding",
    description: "Advanced KYC platform combining face matching, document OCR, and fraud detection",
    type: "website"
  }
}

export default function RootLayout({
  children
}: Readonly<{
  children: React.ReactNode
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        <meta name="theme-color" content="#ffffff" />
        <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=5" />
      </head>
      <body suppressHydrationWarning>
        <QueryProvider>{children}</QueryProvider>
      </body>
    </html>
  )
}
