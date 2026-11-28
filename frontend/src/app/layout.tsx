import './globals.css'
import type { Metadata } from 'next'

export const metadata: Metadata = {
  title: 'GoldTrader AI — Intelligent XAU/USD Trading Platform',
  description: 'Advanced quantitative analysis and algorithmic trading platform for Gold.',
}

export default function RootLayout({
  children,
}: {
  children: React.ReactNode
}) {
  return (
    <html lang="en" className="dark">
      <body className="bg-slate-950 text-slate-100 min-h-screen">
        {children}
      </body>
    </html>
  )
}
