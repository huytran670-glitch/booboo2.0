import type { PortfolioState } from "@/lib/ws"

interface Props {
  portfolio: PortfolioState | null
}

function fmt(n: number) {
  const sign = n >= 0 ? "+" : "-"
  return `${sign}$${Math.abs(n).toFixed(2)}`
}

export function PnLCards({ portfolio }: Props) {
  const todayPnl  = portfolio?.pnl_stats.day?.pnl  ?? 0
  const todayPct  = portfolio?.pnl_stats.day?.pct   ?? 0
  const weeklyPnl = portfolio?.pnl_stats.week?.pnl  ?? 0
  const weeklyPct = portfolio?.pnl_stats.week?.pct  ?? 0
  const openCount = portfolio?.open_trades.length ?? 0
  const stats = portfolio?.pnl_stats

  const dailyWarn  = todayPct  <= -1
  const weeklyWarn = weeklyPct <= -3

  return (
    <div className="flex gap-3">
      {/* Daily P&L */}
      <div className={[
        "flex-1 bg-[#161b22] border rounded-lg p-3",
        dailyWarn ? "border-[#ef4444]/60 animate-pulse" : "border-[#21262d]",
      ].join(" ")}>
        <div className="text-[#8b949e] text-[10px] mb-1 flex items-center gap-1">
          🏆 Today&apos;s Profit &amp; Loss
        </div>
        <div className={[
          "text-xl font-bold",
          todayPnl >= 0 ? "text-[#22c55e]" : "text-[#ef4444]",
        ].join(" ")}>
          {fmt(todayPnl)} USDT
        </div>
        <div className={[
          "text-[10px] mt-1",
          dailyWarn ? "text-[#ef4444]" : "text-[#8b949e]",
        ].join(" ")}>
          {todayPct >= 0 ? "+" : ""}{todayPct.toFixed(2)}% · {openCount} pair{openCount !== 1 ? "s" : ""} running
        </div>
      </div>

      {/* Weekly P&L */}
      <div className={[
        "flex-1 bg-[#161b22] border rounded-lg p-3",
        weeklyWarn ? "border-[#ef4444]/60 animate-pulse" : "border-[#21262d]",
      ].join(" ")}>
        <div className="text-[#8b949e] text-[10px] mb-1 flex items-center gap-1">
          📅 Weekly Profit &amp; Loss
        </div>
        <div className={[
          "text-xl font-bold",
          weeklyPnl >= 0 ? "text-[#22c55e]" : "text-[#ef4444]",
        ].join(" ")}>
          {fmt(weeklyPnl)} USDT
        </div>
        <div className={[
          "text-[10px] mt-1",
          weeklyWarn ? "text-[#ef4444]" : "text-[#8b949e]",
        ].join(" ")}>
          {weeklyPct >= 0 ? "+" : ""}{weeklyPct.toFixed(2)}% this week
        </div>
      </div>

      {/* PnL Statistics — Horizontal Bars */}
      <div className="flex-1 bg-[#161b22] border border-[#21262d] rounded-lg p-3">
        <div className="text-[#8b949e] text-[10px] mb-2">📊 PnL Statistics</div>
        {(() => {
          const periods: [string, any][] = [
            ["Today",    stats?.day],
            ["7 Days",   stats?.week],
            ["30 Days",  stats?.month],
            ["All Time", stats?.year],
          ]
          const maxAbs = Math.max(...periods.map(([, d]) => Math.abs(d?.pnl ?? 0)), 1)
          return (
            <div className="flex flex-col gap-1.5">
              {periods.map(([label, d]) => {
                const pnl    = d?.pnl    ?? 0
                const pct    = d?.pct    ?? 0
                const trades = d?.trades ?? 0
                const wins   = d?.wins   ?? 0
                const pos    = pnl >= 0
                const barW   = Math.abs(pnl) / maxAbs * 100
                const winPct = trades > 0 ? Math.round(wins / trades * 100) : 0
                return (
                  <div key={label} className="flex items-center gap-2 bg-[#0d1117] rounded px-2 py-1.5">
                    <span className="text-[9px] text-[#8b949e] w-14 flex-shrink-0">{label}</span>
                    <div className="flex-1 h-1.5 bg-[#21262d] rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all duration-500 ${pos ? "bg-[#22c55e]" : "bg-[#ef4444]"}`}
                        style={{ width: `${barW}%` }}
                      />
                    </div>
                    <span className={`text-[10px] font-bold w-20 text-right tabular-nums ${pos ? "text-[#22c55e]" : "text-[#ef4444]"}`}>
                      {fmt(pnl)}
                    </span>
                    <span className={`text-[9px] w-12 text-right tabular-nums ${pos ? "text-[#22c55e]/70" : "text-[#ef4444]/70"}`}>
                      {pct >= 0 ? "+" : ""}{pct.toFixed(1)}%
                    </span>
                    <span className="text-[8px] text-[#4b5563] w-20 text-right">
                      {trades}t · {winPct}%w
                    </span>
                  </div>
                )
              })}
            </div>
          )
        })()}
      </div>
    </div>
  )
}
