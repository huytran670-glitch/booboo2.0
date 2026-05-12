"use client"
import { useEffect, useRef, useState } from "react"
import { WS_URL } from "@/lib/config"

export type CoinSignal = {
  coin:       string
  composite:  number
  decision:   "LONG" | "SHORT" | "HOLD"
  trend:      number
  funding:    number
  liquidity:  number
  macro:      number
  news:       number
  created_at: string
}

export type Trade = {
  id:          number
  coin:        string
  side:        string
  size_usd:    number
  entry_price: number
  exit_price?: number
  pnl?:        number
  opened_at:   string
  closed_at?:  string
  exit_reason?: string
  stop_pct?:   number
  tp1_price?:  number
  tp2_price?:  number
  tp1_hit?:    number
  tp2_hit?:    number
  mode:        string
  current_price?:  number
  unrealized_pnl?: number
}

export type PeriodStats = { pnl: number; trades: number; wins: number; pct: number }
export type PnLStats = { day: PeriodStats; week: PeriodStats; month: PeriodStats; year: PeriodStats }

export type PortfolioState = {
  balance:      number
  open_trades:  Trade[]
  total_trades: number
  win_rate:     number
  total_pnl:    number
  pnl_stats:    PnLStats
}

type WsMessage =
  | { type: "signals"; data: CoinSignal[] }
  | { type: "state";   data: PortfolioState }

export function useDashboardWS(url = WS_URL) {
  const [signals,   setSignals]   = useState<CoinSignal[]>([])
  const [portfolio, setPortfolio] = useState<PortfolioState | null>(null)
  const [connected, setConnected] = useState(false)
  const wsRef      = useRef<WebSocket | null>(null)
  const retryRef   = useRef<ReturnType<typeof setTimeout> | null>(null)

  useEffect(() => {
    function connect() {
      const ws = new WebSocket(url)
      wsRef.current = ws

      ws.onopen  = () => setConnected(true)
      ws.onclose = () => {
        setConnected(false)
        retryRef.current = setTimeout(connect, 3000)
      }
      ws.onerror = () => ws.close()
      ws.onmessage = (e: MessageEvent) => {
        const msg = JSON.parse(e.data) as WsMessage
        if (msg.type === "signals")  setSignals(msg.data)
        else if (msg.type === "state") setPortfolio(msg.data)
      }
    }

    connect()
    return () => {
      if (retryRef.current) clearTimeout(retryRef.current)
      wsRef.current?.close()
    }
  }, [url])

  return { signals, portfolio, connected }
}
