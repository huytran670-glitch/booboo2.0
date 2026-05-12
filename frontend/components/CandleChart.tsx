"use client"
import { useEffect, useRef, useState } from "react"
import { createChart, CandlestickSeries } from "lightweight-charts"
import type { IChartApi, ISeriesApi } from "lightweight-charts"
import { API_URL } from "@/lib/config"

const INTERVALS = ["1m", "5m", "15m", "1h", "4h", "1d"] as const
type Interval = typeof INTERVALS[number]

interface Candle {
  time:   number
  open:   number
  high:   number
  low:    number
  close:  number
  volume: number
}

interface Props {
  coin: string
}

export function CandleChart({ coin }: Props) {
  const containerRef  = useRef<HTMLDivElement>(null)
  const chartRef      = useRef<IChartApi | null>(null)
  const seriesRef     = useRef<ISeriesApi<"Candlestick"> | null>(null)
  const [iv, setIv]   = useState<Interval>("1h")
  const [loading, setLoading] = useState(true)
  const [error, setError]     = useState(false)

  // Create chart once on mount
  useEffect(() => {
    if (!containerRef.current) return
    const chart = createChart(containerRef.current, {
      autoSize: true,
      height: 200,
      layout: {
        background: { color: "#0d1117" },
        textColor:  "#8b949e",
        fontSize:   10,
      },
      grid: {
        vertLines: { color: "#21262d" },
        horzLines: { color: "#21262d" },
      },
      crosshair:       { mode: 1 },
      rightPriceScale: { borderColor: "#30363d", scaleMargins: { top: 0.1, bottom: 0.1 } },
      timeScale:       { borderColor: "#30363d", timeVisible: true, secondsVisible: false },
      handleScroll:    { mouseWheel: true, pressedMouseMove: true },
      handleScale:     { mouseWheel: true, pinch: true },
    })
    const series = chart.addSeries(CandlestickSeries, {
      upColor:        "#22c55e",
      downColor:      "#ef4444",
      borderUpColor:  "#22c55e",
      borderDownColor:"#ef4444",
      wickUpColor:    "#22c55e",
      wickDownColor:  "#ef4444",
    })
    chartRef.current  = chart
    seriesRef.current = series
    return () => { chart.remove(); chartRef.current = null; seriesRef.current = null }
  }, [])

  // Fetch candles whenever coin or interval changes
  useEffect(() => {
    if (!seriesRef.current) return
    let cancelled = false
    setLoading(true)
    setError(false)

    const limit = iv === "1d" ? 90 : iv === "4h" ? 120 : 100
    fetch(`${API_URL}/api/candles?coin=${encodeURIComponent(coin)}&interval=${iv}&limit=${limit}`)
      .then(r => {
        if (!r.ok) throw new Error("non-2xx")
        return r.json() as Promise<Candle[]>
      })
      .then(data => {
        if (cancelled || !seriesRef.current) return
        seriesRef.current.setData(
          data.map(c => ({ time: c.time as any, open: c.open, high: c.high, low: c.low, close: c.close }))
        )
        chartRef.current?.timeScale().fitContent()
        setLoading(false)
      })
      .catch(() => {
        if (!cancelled) { setLoading(false); setError(true) }
      })

    return () => { cancelled = true }
  }, [coin, iv])

  // Auto-refresh every 30s
  useEffect(() => {
    const id = window.setInterval(() => {
      if (!seriesRef.current) return
      const limit = iv === "1d" ? 90 : iv === "4h" ? 120 : 100
      fetch(`${API_URL}/api/candles?coin=${encodeURIComponent(coin)}&interval=${iv}&limit=${limit}`)
        .then(r => r.json() as Promise<Candle[]>)
        .then(data => {
          seriesRef.current?.setData(
            data.map(c => ({ time: c.time as any, open: c.open, high: c.high, low: c.low, close: c.close }))
          )
        })
        .catch(() => {})
    }, 30_000)
    return () => window.clearInterval(id)
  }, [coin, iv])

  return (
    <div className="flex flex-col gap-1">
      {/* Interval selector */}
      <div className="flex items-center gap-1">
        <span className="text-[9px] text-[#4b5563] mr-1">Interval:</span>
        {INTERVALS.map(i => (
          <button
            key={i}
            onClick={() => setIv(i)}
            className={[
              "px-1.5 py-0.5 rounded text-[9px] font-semibold transition-colors",
              iv === i
                ? "bg-[#f59e0b]/20 text-[#f59e0b] border border-[#f59e0b]/40"
                : "text-[#4b5563] hover:text-[#8b949e]",
            ].join(" ")}
          >
            {i}
          </button>
        ))}
        {loading && <span className="ml-auto text-[9px] text-[#4b5563] animate-pulse">Loading…</span>}
      </div>

      {/* Chart container */}
      <div className="relative rounded overflow-hidden border border-[#21262d]">
        <div ref={containerRef} style={{ width: "100%", height: 200 }} />
        {error && (
          <div className="absolute inset-0 flex items-center justify-center bg-[#0d1117]/80 text-[#ef4444] text-[10px]">
            Failed to load candles
          </div>
        )}
      </div>
    </div>
  )
}
