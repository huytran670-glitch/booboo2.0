"use client"
import { useState, useEffect } from "react"
import { type CoinSignal } from "@/lib/ws"
import { API_URL } from "@/lib/config"
import { CandleChart } from "@/components/CandleChart"

interface Trade {
  id:          string
  coin:        string
  side:        string
  size_usd:    number
  entry_price: number
  exit_price:  number | null
  pnl:         number | null
  exit_reason: string | null
  opened_at:   string
  closed_at:   string | null
}

interface Props {
  coin:    string
  signal:  CoinSignal | null
  onClose: () => void
}

const SIGNAL_BARS: { key: keyof CoinSignal; label: string }[] = [
  { key: "trend",     label: "Trend"     },
  { key: "funding",   label: "Funding"   },
  { key: "liquidity", label: "Liquidity" },
  { key: "macro",     label: "Macro"     },
  { key: "news",      label: "News"      },
]

function SignalBar({ label, value }: { label: string; value: number }) {
  const fillPct = ((value + 1) / 2) * 100
  const isPos   = value >= 0
  return (
    <div className="flex items-center gap-1.5">
      <span className="w-16 text-[9px] text-[#8b949e] shrink-0">{label}</span>
      <div className="flex-1 h-1.5 bg-[#21262d] rounded-full overflow-hidden">
        <div
          className="h-full rounded-full transition-all duration-500"
          style={{
            width:           `${fillPct}%`,
            backgroundColor: isPos ? "#22c55e" : "#ef4444",
          }}
        />
      </div>
      <span
        className="w-10 text-[9px] text-right tabular-nums shrink-0"
        style={{ color: isPos ? "#22c55e" : "#ef4444" }}
      >
        {value >= 0 ? "+" : ""}{value.toFixed(2)}
      </span>
    </div>
  )
}

function durationMin(opened: string, closed: string | null): string {
  const end   = closed ? new Date(closed) : new Date()
  const start = new Date(opened)
  const mins  = Math.round((end.getTime() - start.getTime()) / 60000)
  return mins < 60 ? `${mins}m` : `${(mins / 60).toFixed(1)}h`
}

export function CoinDetailPanel({ coin, signal, onClose }: Props) {
  const [trades, setTrades] = useState<Trade[]>([])

  useEffect(() => {
    setTrades([])
    fetch(`${API_URL}/api/trades?coin=${coin}&limit=5`)
      .then(r => r.json())
      .then(setTrades)
      .catch(() => {})
  }, [coin])

  const decision    = signal?.decision ?? "hold"
  const composite   = signal?.composite ?? 0
  const decisionBg  = decision === "long"  ? "bg-[#14532d]/30 text-[#22c55e] border-[#14532d]/50"
                    : decision === "short" ? "bg-[#7f1d1d]/30 text-[#ef4444] border-[#7f1d1d]/50"
                    :                        "bg-[#1f2937]/60 text-[#8b949e] border-[#374151]/50"
  const compositeColor = decision === "long"  ? "#22c55e"
                       : decision === "short" ? "#ef4444"
                       :                        "#8b949e"

  return (
    <div className="w-80 flex-shrink-0 bg-[#161b22] border border-[#21262d] rounded-lg p-3 flex flex-col gap-3">
      {/* Header */}
      <div className="flex items-start gap-2">
        <div className="flex flex-col gap-1 flex-1 min-w-0">
          <div className="flex items-center gap-1.5">
            <span className="text-[#e6edf3] text-[14px] font-bold leading-none">{coin}</span>
            <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${decisionBg}`}>
              {decision.toUpperCase()}
            </span>
          </div>
          <span
            className="text-[16px] font-bold tabular-nums leading-none"
            style={{ color: compositeColor }}
          >
            {composite >= 0 ? "+" : ""}{composite.toFixed(3)}
          </span>
        </div>
        <button
          onClick={onClose}
          className="text-[#4b5563] hover:text-[#e6edf3] text-[12px] leading-none mt-0.5 transition-colors"
        >
          ✕
        </button>
      </div>

      {/* Live candlestick chart */}
      <CandleChart coin={coin} />

      {/* Signal breakdown */}
      {signal && (
        <div className="flex flex-col gap-1.5">
          <span className="text-[10px] text-[#8b949e] font-semibold">Signal Breakdown</span>
          {SIGNAL_BARS.map(({ key, label }) => (
            <SignalBar key={key} label={label} value={signal[key] as number} />
          ))}
        </div>
      )}

      {/* Recent trades */}
      <div className="flex flex-col gap-1">
        <span className="text-[10px] text-[#8b949e] font-semibold mb-1">Recent Trades</span>
        {trades.length === 0 ? (
          <span className="text-[#4b5563] text-[10px]">No trades yet for this coin</span>
        ) : (
          trades.map(t => (
            <div key={t.id} className="flex items-center gap-1.5">
              <span className={`text-[9px] font-bold px-1.5 py-0.5 rounded shrink-0 ${
                t.side === "long"
                  ? "bg-[#14532d]/30 text-[#22c55e]"
                  : "bg-[#7f1d1d]/30 text-[#ef4444]"
              }`}>
                {t.side.toUpperCase()}
              </span>
              <span className={`text-[10px] font-bold tabular-nums ${
                (t.pnl ?? 0) >= 0 ? "text-[#22c55e]" : "text-[#ef4444]"
              }`}>
                {(t.pnl ?? 0) >= 0 ? "+" : ""}${(t.pnl ?? 0).toFixed(2)}
              </span>
              <span className="text-[9px] text-[#4b5563] truncate flex-1">{t.exit_reason ?? "—"}</span>
              <span className="text-[9px] text-[#4b5563] shrink-0 ml-auto">
                {durationMin(t.opened_at, t.closed_at)}
              </span>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
