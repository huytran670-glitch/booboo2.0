"use client"
import { useState, useEffect } from "react"
import { API_URL } from "@/lib/config"

type Connection = { connected: boolean; address?: string; balance_usdt?: number; reason?: string }

export function ModeToggle() {
  const [mode,      setMode]      = useState<"paper" | "live">("paper")
  const [conn,      setConn]      = useState<Connection | null>(null)
  const [showInput, setShowInput] = useState(false)
  const [key,       setKey]       = useState("")
  const [saving,    setSaving]    = useState(false)
  const [error,     setError]     = useState("")

  useEffect(() => {
    fetch(`${API_URL}/api/connection`)
      .then(r => r.json())
      .then((c: Connection) => setConn(c))
      .catch(() => {})
  }, [])

  async function switchToPaper() {
    await fetch(`${API_URL}/api/mode`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mode: "paper" }),
    })
    setMode("paper")
    setShowInput(false)
  }

  async function connectAndGoLive() {
    if (!key.startsWith("0x") || key.length < 10) {
      setError("Enter a valid 0x… private key")
      return
    }
    setSaving(true)
    setError("")
    try {
      const kr = await fetch(`${API_URL}/api/config/private-key`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ private_key: key }),
      })
      const kd = await kr.json()
      if (!kd.ok) { setError(kd.error ?? "Failed to save key"); return }

      await fetch(`${API_URL}/api/mode`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ mode: "live" }),
      })

      const cr = await fetch(`${API_URL}/api/connection`)
      const cd: Connection = await cr.json()
      setConn(cd)

      if (cd.connected) {
        setMode("live")
        setShowInput(false)
        setKey("")
      } else {
        setError((cd as any).error ?? cd.reason ?? "Connection failed")
      }
    } catch (e: any) {
      setError(e.message ?? "Network error")
    } finally {
      setSaving(false)
    }
  }

  const addrShort = conn?.address
    ? `${conn.address.slice(0, 6)}…${conn.address.slice(-4)}`
    : null

  return (
    <div className="bg-[#161b22] border border-[#21262d] rounded-lg px-4 py-2.5 flex flex-col gap-2">
      <div className="flex items-center gap-3">
        <span className="text-[#8b949e] text-[11px]">Trading mode:</span>

        <div className="flex bg-[#0d1117] border border-[#30363d] rounded-md overflow-hidden">
          <button
            onClick={switchToPaper}
            disabled={saving}
            className={[
              "px-4 py-1.5 text-[11px] font-semibold transition-colors",
              mode === "paper" ? "bg-[#1e3a5f] text-[#3b82f6]" : "text-[#4b5563] hover:text-[#8b949e]",
            ].join(" ")}
          >
            📄 Paper
          </button>
          <button
            onClick={() => { setShowInput(true); setError("") }}
            disabled={saving}
            className={[
              "px-4 py-1.5 text-[11px] font-semibold transition-colors",
              mode === "live" ? "bg-[#7f1d1d] text-[#ef4444]" : "text-[#4b5563] hover:text-[#8b949e]",
            ].join(" ")}
          >
            💸 Live
          </button>
        </div>

        <span className="ml-auto text-[9px]">
          {conn === null ? (
            <span className="text-[#4b5563]">checking…</span>
          ) : conn.connected ? (
            <span className="text-[#22c55e] font-semibold">
              ● {addrShort}
              {conn.balance_usdt !== undefined && (
                <span className="text-[#22c55e]/70 ml-1">
                  ${conn.balance_usdt.toLocaleString(undefined, { maximumFractionDigits: 2 })}
                </span>
              )}
            </span>
          ) : (
            <span className="text-[#4b5563]">🔑 No key set</span>
          )}
        </span>
      </div>

      {showInput && mode !== "live" && (
        <div className="flex items-center gap-2 flex-wrap">
          <input
            type="password"
            value={key}
            onChange={e => setKey(e.target.value)}
            placeholder="0x private key…"
            className="flex-1 min-w-[200px] bg-[#0d1117] border border-[#30363d] text-[#e6edf3] text-[11px] rounded px-2 py-1 outline-none focus:border-[#3b82f6]"
            onKeyDown={e => e.key === "Enter" && connectAndGoLive()}
          />
          <button
            onClick={connectAndGoLive}
            disabled={saving}
            className="bg-[#14532d]/30 text-[#22c55e] border border-[#14532d]/50 text-[10px] px-3 py-1 rounded font-semibold"
          >
            {saving ? "Connecting…" : "Connect"}
          </button>
          <button
            onClick={() => { setShowInput(false); setKey(""); setError("") }}
            disabled={saving}
            className="text-[#4b5563] text-[10px] px-2 py-1"
          >
            Cancel
          </button>
          {error && <span className="text-[#ef4444] text-[10px] w-full">{error}</span>}
        </div>
      )}

      {mode === "live" && (
        <div className="text-[#ef4444] text-[9px] font-semibold animate-pulse">
          ● LIVE — real money trading active
        </div>
      )}
    </div>
  )
}
