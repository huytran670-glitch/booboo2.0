import type { PortfolioState, Trade } from "@/lib/ws"

interface Props {
  portfolio:    PortfolioState | null
  closedTrades: Trade[]
}

function fmt(n: number) {
  const sign = n >= 0 ? "+" : "-"
  return `${sign}$${Math.abs(n).toFixed(2)}`
}

export function TotalEarning({ portfolio, closedTrades }: Props) {
  const totalPnl   = portfolio?.total_pnl ?? 0
  const totalTrades = portfolio?.total_trades ?? 0
  const winRate    = portfolio?.win_rate ?? 0
  const avgPnl     = totalTrades > 0 ? totalPnl / totalTrades : 0

  const hero = closedTrades.reduce<Trade | null>(
    (best, t) => (!best || (t.pnl ?? -Infinity) > (best.pnl ?? -Infinity)) ? t : best,
    null
  )
  const worst = closedTrades.reduce<Trade | null>(
    (worst, t) => (!worst || (t.pnl ?? Infinity) < (worst.pnl ?? Infinity)) ? t : worst,
    null
  )

  return (
    <div className="bg-[#161b22] border border-[#21262d] rounded-lg p-3 min-w-[180px]">
      <div className="text-[#8b949e] text-[10px] mb-1">💰 Total Earning</div>
      <div className={[
        "text-xl font-bold mb-1",
        totalPnl >= 0 ? "text-[#22c55e]" : "text-[#ef4444]",
      ].join(" ")}>
        {fmt(totalPnl)}
      </div>

      <div className="text-[#8b949e] text-[9px] mb-2">
        {totalTrades} trades · {winRate}% win · avg {fmt(avgPnl)}
      </div>

      {hero && (
        <div className="flex items-center gap-2 py-1.5 border-t border-[#21262d]/40">
          <div className="w-7 h-7 rounded-md bg-[#14532d]/20 flex items-center justify-center text-xs flex-shrink-0">📈</div>
          <div className="flex-1 min-w-0">
            <div className="text-[10px] font-semibold text-[#e6edf3] truncate">Hero Trade</div>
            <div className="text-[9px] text-[#8b949e]">{hero.coin} {hero.side?.toUpperCase()}</div>
          </div>
          <div className="text-[11px] font-bold text-[#22c55e]">{fmt(hero.pnl ?? 0)}</div>
        </div>
      )}

      {worst && (
        <div className="flex items-center gap-2 py-1.5 border-t border-[#21262d]/40">
          <div className="w-7 h-7 rounded-md bg-[#7f1d1d]/20 flex items-center justify-center text-xs flex-shrink-0">📉</div>
          <div className="flex-1 min-w-0">
            <div className="text-[10px] font-semibold text-[#e6edf3] truncate">Worst Trade</div>
            <div className="text-[9px] text-[#8b949e]">{worst.coin} {worst.side?.toUpperCase()}</div>
          </div>
          <div className="text-[11px] font-bold text-[#ef4444]">{fmt(worst.pnl ?? 0)}</div>
        </div>
      )}
    </div>
  )
}
