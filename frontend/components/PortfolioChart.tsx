"use client"
import { useEffect, useState } from "react"
import { XAxis, YAxis, Tooltip, ResponsiveContainer, Area, AreaChart } from "recharts"
import { API_URL } from "@/lib/config"

type Candle = { time: number; close: number }
type Range  = "1W" | "1M" | "3M" | "1Y"

const RANGE_PARAMS: Record<Range, { interval: string; limit: number }> = {
  "1W": { interval: "1h", limit: 168 },
  "1M": { interval: "1d", limit: 30  },
  "3M": { interval: "1d", limit: 90  },
  "1Y": { interval: "1d", limit: 365 },
}

export function PortfolioChart() {
  const [range,   setRange]   = useState<Range>("1M")
  const [candles, setCandles] = useState<Candle[]>([])

  useEffect(() => {
    const { interval, limit } = RANGE_PARAMS[range]
    fetch(`${API_URL}/api/candles?coin=BTC&interval=${interval}&limit=${limit}`)
      .then(r => r.json())
      .then((data: { time: number; close: number }[]) => setCandles(data))
      .catch(() => {})
  }, [range])

  const data = candles.map(c => ({
    time:  new Date(c.time * 1000).toLocaleDateString(),
    price: c.close,
  }))

  return (
    <div className="bg-[#161b22] border border-[#21262d] rounded-lg p-3">
      <div className="flex items-center gap-2 mb-3">
        <span className="text-[11px] font-semibold text-[#e6edf3] flex-1">📈 BTC Price (Portfolio Proxy)</span>
        {(["1W", "1M", "3M", "1Y"] as Range[]).map(r => (
          <button
            key={r}
            onClick={() => setRange(r)}
            className={[
              "px-2.5 py-1 rounded text-[9px] border transition-colors",
              range === r
                ? "bg-[#f59e0b]/20 text-[#f59e0b] border-[#f59e0b]/40"
                : "text-[#8b949e] border-[#30363d] hover:text-[#e6edf3]",
            ].join(" ")}
          >
            {r}
          </button>
        ))}
      </div>

      {data.length > 0 ? (
        <ResponsiveContainer width="100%" height={140}>
          <AreaChart data={data}>
            <defs>
              <linearGradient id="priceGrad" x1="0" y1="0" x2="0" y2="1">
                <stop offset="5%"  stopColor="#3b82f6" stopOpacity={0.25} />
                <stop offset="95%" stopColor="#3b82f6" stopOpacity={0.02} />
              </linearGradient>
            </defs>
            <XAxis dataKey="time" tick={{ fill: "#8b949e", fontSize: 9 }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
            <YAxis domain={["auto", "auto"]} tick={{ fill: "#8b949e", fontSize: 9 }} tickLine={false} axisLine={false} width={55} tickFormatter={(v: number) => `$${(v/1000).toFixed(0)}k`} />
            <Tooltip
              contentStyle={{ background: "#161b22", border: "1px solid #21262d", borderRadius: 6, fontSize: 10 }}
              labelStyle={{ color: "#8b949e" }}
              formatter={(v) => [`$${Number(v).toLocaleString()}`, "BTC"]}
            />
            <Area type="monotone" dataKey="price" stroke="#3b82f6" strokeWidth={1.5} fill="url(#priceGrad)" dot={false} />
          </AreaChart>
        </ResponsiveContainer>
      ) : (
        <div className="h-36 flex items-center justify-center text-[#8b949e] text-[11px]">Loading chart…</div>
      )}
    </div>
  )
}
