"use client"
import { useState, useEffect } from "react"
import type { CoinSignal } from "@/lib/ws"

interface Props {
  signals:     CoinSignal[]
  selected:    string | null
  onSelect:    (coin: string) => void
  openTrades?: string[]
}

const THRESHOLD = 0.60

// Asset classification — mirrors backend/signals/macro.py
const EQUITY_TICKERS = new Set([
  "TSLA","AAPL","NVDA","AMZN","GOOGL","GOOG","META","MSFT",
  "NFLX","AMD","INTC","BABA","ORCL","SPY","QQQ","COIN",
  "PLTR","MSTR","HOOD","RKLB","IONQ","MARA","RIOT","HIMS",
  "GME","AMC","BBY","UBER","LYFT","SNAP","SPOT","PINS",
  "TWLO","SQ","PYPL","SHOP","MCD","NKE","DIS","BA",
])
const COMMODITY_TICKERS = new Set([
  "GOLD","SILVER","XAU","XAG","WTI","OIL","GAS","NATGAS",
  "WHEAT","CORN","SOYB","COPPER","PLAT","PALL",
])

function assetCategory(coin: string): "equity" | "commodity" | "crypto" {
  if (EQUITY_TICKERS.has(coin)) return "equity"
  if (COMMODITY_TICKERS.has(coin)) return "commodity"
  return "crypto"
}

function assetIcon(coin: string) {
  const cat = assetCategory(coin)
  if (cat === "equity")    return "📈"
  if (cat === "commodity") return "🏅"
  return "🪙"
}

type Tab = "all" | "long" | "short" | "hot" | "equity" | "commodity" | "crypto"

function signalDot(value: number) {
  const color =
    value > 0.1  ? "#22c55e" :
    value < -0.1 ? "#ef4444" : "#374151"
  return (
    <span
      style={{ width: 4, height: 4, borderRadius: "50%", backgroundColor: color, display: "inline-block", flexShrink: 0 }}
    />
  )
}

export function Scanner({ signals, selected, onSelect, openTrades = [] }: Props) {
  const [search, setSearch] = useState("")
  const [tab,    setTab]    = useState<Tab>("all")
  const [pulse,  setPulse]  = useState(false)

  // Flash pulse dot on every new signal batch
  useEffect(() => {
    if (signals.length === 0) return
    setPulse(true)
    const id = window.setTimeout(() => setPulse(false), 300)
    return () => window.clearTimeout(id)
  }, [signals])

  const longs      = signals.filter(s => s.decision === "LONG").length
  const shorts     = signals.filter(s => s.decision === "SHORT").length
  const hots       = signals.filter(s => Math.abs(s.composite) >= THRESHOLD).length
  const equities   = signals.filter(s => assetCategory(s.coin) === "equity").length
  const commodities= signals.filter(s => assetCategory(s.coin) === "commodity").length
  const cryptos    = signals.filter(s => assetCategory(s.coin) === "crypto").length

  const tabCounts: Record<Tab, number> = {
    all:       signals.length,
    long:      longs,
    short:     shorts,
    hot:       hots,
    equity:    equities,
    commodity: commodities,
    crypto:    cryptos,
  }

  const filtered = signals
    .filter(s => s.coin.toLowerCase().includes(search.toLowerCase()))
    .filter(s => {
      if (tab === "long")      return s.decision === "LONG"
      if (tab === "short")     return s.decision === "SHORT"
      if (tab === "hot")       return Math.abs(s.composite) >= THRESHOLD
      if (tab === "equity")    return assetCategory(s.coin) === "equity"
      if (tab === "commodity") return assetCategory(s.coin) === "commodity"
      if (tab === "crypto")    return assetCategory(s.coin) === "crypto"
      return true
    })
    .sort((a, b) => Math.abs(b.composite) - Math.abs(a.composite))

  const dirTabs: { key: Tab; label: string }[] = [
    { key: "all",   label: "All" },
    { key: "long",  label: "🟢 Long" },
    { key: "short", label: "🔴 Short" },
    { key: "hot",   label: "⚡ Hot" },
  ]

  const typeTabs: { key: Tab; label: string }[] = [
    { key: "crypto",    label: "🪙 Crypto" },
    { key: "equity",    label: "📈 Stocks" },
    { key: "commodity", label: "🏅 Commod" },
  ]

  return (
    <div className="w-64 flex-shrink-0 bg-[#161b22] border border-[#21262d] rounded-lg overflow-hidden flex flex-col">
      {/* Header */}
      <div className="px-3 py-2 border-b border-[#21262d] flex items-center gap-2">
        <div className="flex-1">
          <div className="text-[#f59e0b] font-bold text-[11px] tracking-wide">🔍 PERP SCANNER</div>
          <div className="text-[#8b949e] text-[10px] mt-0.5">{signals.length} assets · live</div>
        </div>
        <span className={[
          "text-[10px] transition-colors duration-150",
          pulse ? "text-[#22c55e]" : "text-[#4b5563]",
        ].join(" ")}>●</span>
      </div>

      {/* Search */}
      <input
        type="text"
        value={search}
        onChange={e => setSearch(e.target.value)}
        placeholder="Search coins…"
        className="w-full bg-[#0d1117] border-b border-[#21262d] px-3 py-1.5 text-[10px] text-[#e6edf3] outline-none placeholder-[#4b5563]"
      />

      {/* Direction filter tabs */}
      <div className="flex border-b border-[#21262d]">
        {dirTabs.map(t => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={[
              "flex-1 py-1 text-[9px] font-semibold transition-colors",
              tab === t.key
                ? "bg-[#f59e0b]/15 text-[#f59e0b]"
                : "text-[#4b5563] hover:text-[#8b949e]",
            ].join(" ")}
          >
            {t.label} ({tabCounts[t.key]})
          </button>
        ))}
      </div>

      {/* Asset type filter tabs */}
      <div className="flex border-b border-[#21262d]">
        {typeTabs.map(t => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={[
              "flex-1 py-1 text-[9px] font-semibold transition-colors",
              tab === t.key
                ? "bg-[#3b82f6]/15 text-[#3b82f6]"
                : "text-[#4b5563] hover:text-[#8b949e]",
            ].join(" ")}
          >
            {t.label} ({tabCounts[t.key]})
          </button>
        ))}
      </div>

      {/* Coin list */}
      <div className="overflow-y-auto flex-1 max-h-[520px]">
        {filtered.map((s) => {
          const isLong    = s.decision === "LONG"
          const isShort   = s.decision === "SHORT"
          const isActive  = selected === s.coin
          const hasPos    = openTrades.includes(s.coin)
          return (
            <button
              key={s.coin}
              onClick={() => onSelect(s.coin)}
              className={[
                "w-full flex flex-col px-3 py-1.5 text-left",
                "hover:bg-[#1c2333] border-b border-[#21262d]/20 transition-colors",
                isActive ? "bg-[#f59e0b]/10 border-l-2 border-l-[#f59e0b]" : "",
              ].join(" ")}
            >
              {/* Top line */}
              <div className="flex items-center gap-1.5">
                <span className={[
                  "w-1.5 h-1.5 rounded-full flex-shrink-0",
                  isLong ? "bg-[#22c55e]" : isShort ? "bg-[#ef4444]" : "bg-gray-600",
                ].join(" ")} />
                <span className="font-bold text-[11px] flex-1 text-[#e6edf3] flex items-center gap-0.5">
                  <span className="text-[9px] leading-none">{assetIcon(s.coin)}</span>
                  {s.coin}
                </span>
                {hasPos && (
                  <span className="text-[#f59e0b] text-[9px] leading-none mr-0.5">●</span>
                )}
                <span className={[
                  "text-[10px] font-bold tabular-nums",
                  isLong ? "text-[#22c55e]" : isShort ? "text-[#ef4444]" : "text-gray-500",
                ].join(" ")}>
                  {s.composite >= 0 ? "+" : ""}{s.composite.toFixed(2)}
                </span>
              </div>

              {/* Composite bar */}
              <div className="mt-0.5 h-1 rounded-full bg-[#21262d] overflow-hidden ml-3">
                <div
                  className={[
                    "h-full rounded-full",
                    Math.abs(s.composite) >= THRESHOLD ? "bg-[#22c55e]" :
                    Math.abs(s.composite) >= 0.20      ? "bg-[#f59e0b]" : "bg-[#ef4444]/50",
                  ].join(" ")}
                  style={{ width: `${Math.min(Math.abs(s.composite) / THRESHOLD * 100, 100)}%` }}
                />
              </div>

              {/* Signal component dots: T F L K N */}
              <div className="flex items-center gap-1.5 ml-3 mt-0.5">
                {([
                  ["T", s.trend],
                  ["F", s.funding],
                  ["L", s.liquidity],
                  ["K", s.macro],
                  ["N", s.news],
                ] as [string, number][]).map(([label, val]) => (
                  <span key={label} className="flex items-center gap-0.5">
                    {signalDot(val)}
                    <span className="text-[8px] text-[#4b5563]">{label}</span>
                  </span>
                ))}
              </div>
            </button>
          )
        })}
        {filtered.length === 0 && (
          <div className="p-4 text-center text-[#8b949e] text-[10px]">
            {signals.length === 0 ? "Connecting…" : "No matches"}
          </div>
        )}
      </div>

      {/* Footer */}
      <div className="px-3 py-1.5 border-t border-[#21262d] text-[#8b949e] text-[9px] text-center">
        Showing {filtered.length} of {signals.length} · 🟢 {longs} · 🔴 {shorts}
      </div>
    </div>
  )
}
