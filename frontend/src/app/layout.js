import './globals.css'

export const metadata = {
  title: 'AgentMemory Demo',
  description: 'Persistence for AI Agents',
}

export default function RootLayout({ children }) {
  return (
    <html lang="en">
      <body className="antialiased">{children}</body>
    </html>
  )
}
