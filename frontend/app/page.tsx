"use client"
import { useState, useEffect } from "react"
import { useDashboardWS, type Trade } from "@/lib/ws"
import { API_URL } from "@/lib/config"
import { Scanner }        from "@/components/Scanner"
import { ModeToggle }     from "@/components/ModeToggle"
import { PnLCards }       from "@/components/PnLCards"
import { TotalEarning }   from "@/components/TotalEarning"
import { PortfolioChart } from "@/components/PortfolioChart"
import { CoinTable }      from "@/components/CoinTable"
import { CoinDetailPanel } from "@/components/CoinDetailPanel"
import KillSwitchBanner from "@/components/KillSwitchBanner"

const THRESHOLD = 0.60

export default function Dashboard() {
  const { signals, portfolio, connected } = useDashboardWS()
  const [selectedCoin,  setSelectedCoin]  = useState<string | null>(null)
  const [closedTrades,  setClosedTrades]  = useState<Trade[]>([])

  useEffect(() => {
    fetch(`${API_URL}/api/trades?limit=500`)
      .then(r => r.json())
      .then(setClosedTrades)
      .catch(() => {})
  }, [])

  // Compute best signal across all coins
  const bestSignal = signals.reduce<{ coin: string; composite: number } | null>((best, s) => {
    const abs = Math.abs(s.composite)
    if (!best || abs > Math.abs(best.composite)) return { coin: s.coin, composite: s.composite }
    return best
  }, null)

  const openCount      = portfolio?.open_trades?.length ?? 0
  const openTradeCoins = (portfolio?.open_trades ?? []).map((t: any) => t.coin as string)
  const signalForSelected = signals.find(s => s.coin === selectedCoin) ?? null

  return (
    <>
      <KillSwitchBanner />
      <div className="p-4 max-w-[1600px] mx-auto">
      {/* Status banner */}
      {openCount > 0 ? (
        <div className="mb-3 px-4 py-2 rounded-lg border border-[#14532d]/50 bg-[#14532d]/20 text-[#22c55e] text-[11px] font-semibold flex items-center gap-2">
          <span>●</span>
          <span>{openCount} trade{openCount !== 1 ? "s" : ""} active</span>
        </div>
      ) : (
        <div className="mb-3 px-4 py-2 rounded-lg border border-[#f59e0b]/40 bg-[#f59e0b]/10 text-[#f59e0b] text-[11px] font-semibold flex items-center gap-2">
          <span>◎</span>
          <span>No active trades — watching for signals ≥ {THRESHOLD}</span>
        </div>
      )}

      {/* Signal strength panel */}
      {bestSignal && (
        <div className="mb-3 px-4 py-2.5 rounded-lg border border-[#21262d] bg-[#161b22] flex items-center gap-4 flex-wrap">
          <span className="text-[#8b949e] text-[10px] font-medium uppercase tracking-wide">Best Signal</span>
          <span className="text-[#e6edf3] text-[11px] font-bold">{bestSignal.coin}</span>
          <span className={[
            "text-[13px] font-bold tabular-nums",
            Math.abs(bestSignal.composite) >= THRESHOLD ? "text-[#22c55e]" :
            Math.abs(bestSignal.composite) >= 0.20      ? "text-[#f59e0b]" : "text-[#ef4444]",
          ].join(" ")}>
            {bestSignal.composite >= 0 ? "+" : ""}{bestSignal.composite.toFixed(3)}
          </span>
          <span className="text-[#8b949e] text-[10px]">/ {THRESHOLD} threshold</span>
          {Math.abs(bestSignal.composite) >= THRESHOLD && (
            <span className="px-2 py-0.5 rounded bg-[#14532d]/30 text-[#22c55e] text-[10px] font-bold border border-[#14532d]/50">
              ✓ TRADING!
            </span>
          )}
          {/* Strength bar */}
          <div className="flex-1 min-w-[120px] max-w-[200px]">
            <div className="h-1.5 rounded-full bg-[#21262d] overflow-hidden">
              <div
                className={[
                  "h-full rounded-full transition-all duration-500",
                  Math.abs(bestSignal.composite) >= THRESHOLD ? "bg-[#22c55e]" :
                  Math.abs(bestSignal.composite) >= 0.20      ? "bg-[#f59e0b]" : "bg-[#ef4444]",
                ].join(" ")}
                style={{ width: `${Math.min(Math.abs(bestSignal.composite) / THRESHOLD * 100, 100)}%` }}
              />
            </div>
          </div>
        </div>
      )}

      {/* Top nav */}
      <div className="flex items-center gap-4 bg-[#161b22] border border-[#21262d] rounded-lg px-4 py-2.5 mb-3">
        <span className="text-[#f59e0b] font-bold text-sm tracking-wide">⚡ BOOBOO</span>
        <div className="flex gap-1">
          {["Overview", "Per Coin", "All Signals"].map(tab => (
            <button key={tab} className={[
              "px-3 py-1 rounded text-[11px] transition-colors",
              tab === "Overview"
                ? "bg-[#f59e0b]/20 text-[#f59e0b] border border-[#f59e0b]/40"
                : "text-[#8b949e] hover:text-[#e6edf3]",
            ].join(" ")}>{tab}</button>
          ))}
        </div>
        <div className="flex-1" />
        <span className={`text-[10px] px-2 py-1 rounded font-semibold ${connected ? "bg-[#14532d]/30 text-[#22c55e]" : "bg-[#7f1d1d]/30 text-[#ef4444]"}`}>
          {connected ? "● LIVE" : "○ CONNECTING"}
        </span>
        {portfolio && (
          <span className="bg-[#14532d]/20 text-[#22c55e] text-[11px] font-semibold px-3 py-1 rounded border border-[#14532d]/40">
            ${portfolio.balance.toLocaleString(undefined, { maximumFractionDigits: 2 })} USDT
          </span>
        )}
      </div>

      {/* Mode toggle */}
      <div className="mb-3">
        <ModeToggle />
      </div>

      {/* Main layout: scanner | detail panel | right dashboard */}
      <div className="flex gap-3">
        <Scanner
          signals={signals}
          selected={selectedCoin}
          onSelect={setSelectedCoin}
          openTrades={openTradeCoins}
        />
        {selectedCoin && signalForSelected && (
          <CoinDetailPanel
            coin={selectedCoin}
            signal={signalForSelected}
            onClose={() => setSelectedCoin(null)}
          />
        )}

        <div className="flex-1 flex flex-col gap-3 min-w-0">
          {/* Stat row */}
          <div className="flex gap-3">
            <div className="flex-1">
              <PnLCards portfolio={portfolio} />
            </div>
            <TotalEarning portfolio={portfolio} closedTrades={closedTrades} />
          </div>

          {/* Open Positions */}
          <div className="bg-[#161b22] border border-[#21262d] rounded-lg p-3">
            <div className="flex items-center gap-2 mb-2">
              <span className="text-[11px] font-semibold text-[#e6edf3] flex-1">📂 Open Positions</span>
              <span className="text-[9px] text-[#8b949e]">{openCount} active</span>
            </div>
            {openCount > 0 ? (
              <div className="flex flex-wrap gap-2.5">
                {(portfolio?.open_trades ?? []).map((t: any) => (
                  <div
                    key={t.id}
                    className={[
                      "flex flex-col gap-1 bg-[#0d1117] rounded-lg px-3 py-2 border transition-colors min-w-[160px]",
                      t.unrealized_pnl != null
                        ? t.unrealized_pnl >= 0
                          ? "border-[#14532d]/60 hover:border-[#22c55e]/40"
                          : "border-[#7f1d1d]/60 hover:border-[#ef4444]/40"
                        : "border-[#30363d] hover:border-[#21262d]",
                    ].join(" ")}
                  >
                    {/* Row 1: coin name, side badge, unrealized PnL */}
                    <div className="flex items-center gap-2">
                      <span className="font-bold text-[#e6edf3] text-[12px]">{t.coin}</span>
                      <span className={`text-[10px] font-semibold px-1.5 py-0.5 rounded ${t.side === "long" ? "bg-[#14532d]/30 text-[#22c55e] border border-[#14532d]/40" : "bg-[#7f1d1d]/30 text-[#ef4444] border border-[#7f1d1d]/40"}`}>
                        {t.side.toUpperCase()}
                      </span>
                      {t.unrealized_pnl != null && (
                        <span className={`text-[11px] font-bold ml-auto ${t.unrealized_pnl >= 0 ? "text-[#22c55e]" : "text-[#ef4444]"}`}>
                          {t.unrealized_pnl >= 0 ? "+" : ""}{t.unrealized_pnl.toFixed(2)}
                        </span>
                      )}
                    </div>
                    {/* Row 2: size, entry → current, duration */}
                    <div className="flex items-center gap-2 text-[9px]">
                      <span className="text-[#8b949e]">${t.size_usd.toFixed(0)}</span>
                      <span className="text-[#4b5563]">@ {t.entry_price.toFixed(4)}</span>
                      {t.current_price != null && (
                        <>
                          <span className="text-[#4b5563]">→</span>
                          <span className={t.unrealized_pnl != null && t.unrealized_pnl >= 0 ? "text-[#22c55e]" : "text-[#ef4444]"}>
                            {t.current_price.toFixed(4)}
                          </span>
                        </>
                      )}
                      {t.duration_min != null && (
                        <span className="text-[#4b5563] ml-auto">{t.duration_min < 60 ? `${t.duration_min}m` : `${(t.duration_min / 60).toFixed(1)}h`}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="text-[#4b5563] text-[11px] py-1">No open positions — watching {signals.length} perps for signals ≥ {THRESHOLD}</div>
            )}
          </div>

          {/* Portfolio chart */}
          <PortfolioChart />

          {/* Coin comparison table */}
          <CoinTable signals={signals} openTrades={portfolio?.open_trades ?? []} />
        </div>
      </div>
      </div>
    </>
  )
}
