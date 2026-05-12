'use client'
import { useEffect, useState } from 'react'

type KSState = {
  blocked: boolean
  reason: string
  blocked_until: string
}

export default function KillSwitchBanner() {
  const [ks, setKs] = useState<KSState | null>(null)

  useEffect(() => {
    const poll = async () => {
      try {
        const res = await fetch('http://localhost:8000/kill-switch')
        if (res.ok) setKs(await res.json())
      } catch {}
    }
    poll()
    const id = setInterval(poll, 10_000)
    return () => clearInterval(id)
  }, [])

  if (!ks?.blocked) return null

  return (
    <div className="sticky top-0 w-full bg-red-600 text-white text-center py-3 px-4 font-semibold text-sm z-50">
      KILL SWITCH ACTIVE — {ks.reason}
      {ks.blocked_until && ` (until ${ks.blocked_until})`}
    </div>
  )
}
