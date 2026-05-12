"use client"
import { useState, useEffect } from "react"
import type { CoinSignal } from "@/lib/ws"
import { API_URL } from "@/lib/config"

type Row = {
  coin:         string
  trades_count: number
  win_count:    number
  pnl:          number
  avg_pnl_pct:  number
  volume:       number
}

type SortKey = keyof Row

const THRESHOLD = 0.40

interface Props {
  signals: CoinSignal[]
  openTrades: any[]
}

export function CoinTable({ signals, openTrades }: Props) {
  const [rows,    setRows]    = useState<Row[]>([])
  const [sortKey, setSortKey] = useState<SortKey>("pnl")
  const [sortAsc, setSortAsc] = useState(false)
  const [search,  setSearch]  = useState("")

  useEffect(() => {
    function load() {
      fetch(`${API_URL}/api/performance`)
        .then(r => r.json())
        .then(setRows)
        .catch(() => {})
    }
    load()
    const timer = setInterval(load, 10_000)
    return () => clearInterval(timer)
  }, [])

  function signalFor(coin: string): CoinSignal | undefined {
    return signals.find(s => s.coin === coin)
  }

  function handleSort(key: SortKey) {
    if (sortKey === key) setSortAsc(p => !p)
    else { setSortKey(key); setSortAsc(false) }
  }

  const filtered = rows
    .filter(r => r.coin.toLowerCase().includes(search.toLowerCase()))
    .sort((a, b) => {
      const av = a[sortKey] as number, bv = b[sortKey] as number
      return sortAsc ? av - bv : bv - av
    })

  const Th = ({ k, label }: { k: SortKey; label: string }) => (
    <th
      onClick={() => handleSort(k)}
      className="px-3 py-2 text-left text-[#8b949e] text-[9px] font-medium uppercase cursor-pointer hover:text-[#e6edf3] select-none whitespace-nowrap"
    >
      {label} {sortKey === k ? (sortAsc ? "↑" : "↓") : ""}
    </th>
  )

  return (
    <div className="bg-[#161b22] border border-[#21262d] rounded-lg overflow-hidden">
      <div className="flex items-center gap-3 px-4 py-2.5 border-b border-[#21262d]">
        <span className="text-[11px] font-semibold flex-1">⚖️ Compare Coins</span>
        <input
          value={search}
          onChange={e => setSearch(e.target.value)}
          placeholder="Search…"
          className="bg-[#0d1117] border border-[#30363d] rounded px-2 py-1 text-[10px] text-[#8b949e] w-28 outline-none focus:border-[#f59e0b]/50"
        />
      </div>
      {openTrades.length > 0 && (
        <div className="px-3 py-2 border-b border-[#21262d] bg-[#0d1117]/40">
          <div className="text-[9px] text-[#8b949e] uppercase font-medium mb-1.5">Open Positions</div>
          <div className="flex flex-wrap gap-1.5">
            {openTrades.map(t => (
              <div key={t.id} className="flex items-center gap-1.5 bg-[#161b22] border border-[#22c55e]/30 rounded px-2 py-1">
                <span className="text-[#22c55e] text-[9px] font-bold">{t.coin}</span>
                <span className="text-[#8b949e] text-[9px]">{t.side.toUpperCase()}</span>
                <span className="text-[10px] font-semibold text-[#e6edf3]">${t.size_usd.toFixed(0)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
      <div className="overflow-x-auto">
        <table className="w-full border-collapse text-[11px]">
          <thead>
            <tr className="border-b border-[#21262d]">
              <Th k="coin"         label="Coin"    />
              <Th k="trades_count" label="Trades"  />
              <Th k="win_count"    label="Wins"    />
              <Th k="avg_pnl_pct"  label="Avg PnL%" />
              <Th k="volume"       label="Volume"  />
              <Th k="pnl"          label="Total PnL" />
              <th className="px-3 py-2 text-left text-[#8b949e] text-[9px] font-medium uppercase">Signal</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map(row => {
              const sig     = signalFor(row.coin)
              const pnlPos  = row.pnl >= 0
              const pctPos  = row.avg_pnl_pct >= 0
              const winRate = row.trades_count > 0
                ? Math.round(row.win_count / row.trades_count * 100)
                : 0
              return (
                <tr key={row.coin} className="border-b border-[#21262d]/20 hover:bg-[#1c2333] transition-colors">
                  <td className="px-3 py-2 font-semibold">{row.coin}</td>
                  <td className="px-3 py-2 text-[#8b949e]">{row.trades_count}</td>
                  <td className={`px-3 py-2 ${winRate >= 50 ? "text-[#22c55e]" : "text-[#ef4444]"}`}>{winRate}%</td>
                  <td className={`px-3 py-2 font-semibold ${pctPos ? "text-[#22c55e]" : "text-[#ef4444]"}`}>
                    {pctPos ? "+" : ""}{row.avg_pnl_pct?.toFixed(2) ?? "0.00"}%
                  </td>
                  <td className="px-3 py-2 text-[#8b949e]">${(row.volume / 1000).toFixed(1)}K</td>
                  <td className={`px-3 py-2 font-semibold ${pnlPos ? "text-[#22c55e]" : "text-[#ef4444]"}`}>
                    {pnlPos ? "+" : "-"}${Math.abs(row.pnl).toFixed(2)}
                  </td>
                  <td className="px-3 py-2">
                    {sig ? (
                      <div className="flex flex-col gap-0.5 min-w-[80px]">
                        <span className={[
                          "px-2 py-0.5 rounded text-[9px] font-semibold border self-start",
                          sig.decision === "long"  ? "bg-[#14532d]/20 text-[#22c55e] border-[#14532d]/40" :
                          sig.decision === "short" ? "bg-[#7f1d1d]/20 text-[#ef4444] border-[#7f1d1d]/40" :
                                                     "bg-[#21262d] text-[#8b949e] border-[#30363d]",
                        ].join(" ")}>
                          {sig.decision.toUpperCase()} {sig.composite >= 0 ? "+" : ""}{sig.composite.toFixed(2)}
                        </span>
                        <div className="h-0.5 rounded-full bg-[#21262d] overflow-hidden">
                          <div
                            className={[
                              "h-full rounded-full",
                              Math.abs(sig.composite) >= THRESHOLD ? "bg-[#22c55e]" :
                              Math.abs(sig.composite) >= 0.20      ? "bg-[#f59e0b]" : "bg-[#ef4444]/50",
                            ].join(" ")}
                            style={{ width: `${Math.min(Math.abs(sig.composite) / THRESHOLD * 100, 100)}%` }}
                          />
                        </div>
                      </div>
                    ) : (
                      <span className="text-[#4b5563] text-[9px]">—</span>
                    )}
                  </td>
                </tr>
              )
            })}
            {filtered.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-6 text-center text-[#8b949e] text-[11px]">
                  {rows.length === 0 ? "No trades yet — waiting for Booboo to make moves…" : "No coins match search"}
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
