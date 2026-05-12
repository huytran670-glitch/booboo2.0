import sqlite3, json, math, logging
from datetime import datetime, timezone
from collections import defaultdict

CHARTJS_CDN = "https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"
log = logging.getLogger(__name__)

class Reporter:
    def __init__(self, db_path: str, output_path: str):
        self.db_path     = db_path
        self.output_path = output_path

    def _conn(self):
        return sqlite3.connect(self.db_path)

    def _load_trades(self) -> list[dict]:
        conn = self._conn()
        rows = conn.execute("""
            SELECT coin,side,entry_time,exit_time,entry_price,exit_price,
                   size_usd,pnl,exit_reason,stop_pct,tp1_price,tp2_price,
                   tp1_hit,tp2_hit,news_score,macro_score,trend_score,
                   liq_score,funding_score,composite
            FROM bt_trades WHERE exit_time IS NOT NULL ORDER BY entry_time
        """).fetchall()
        conn.close()
        keys = ['coin','side','entry_time','exit_time','entry_price','exit_price',
                'size_usd','pnl','exit_reason','stop_pct','tp1_price','tp2_price',
                'tp1_hit','tp2_hit','news_score','macro_score','trend_score',
                'liq_score','funding_score','composite']
        return [dict(zip(keys, r)) for r in rows]

    def _summary_stats(self, trades: list[dict]) -> dict:
        if not trades:
            return {}
        pnls = [t['pnl'] for t in trades if t['pnl'] is not None]
        wins = [p for p in pnls if p > 0]
        losses = [p for p in pnls if p <= 0]
        total_pnl = sum(pnls)
        starting  = 1000.0
        final     = starting + total_pnl
        win_rate  = len(wins) / len(pnls) * 100 if pnls else 0
        profit_factor = abs(sum(wins) / sum(losses)) if losses else 999.0

        equity = starting
        peak   = starting
        max_dd = 0.0
        for p in pnls:
            equity += p
            if equity > peak:
                peak = equity
            dd = (peak - equity) / peak
            if dd > max_dd:
                max_dd = dd

        daily_groups = defaultdict(float)
        for t in trades:
            if t['exit_time'] is None:
                continue
            d = datetime.fromtimestamp(t['exit_time'] / 1000, tz=timezone.utc).strftime('%Y-%m-%d')
            daily_groups[d] += (t['pnl'] or 0.0)
        daily_returns = list(daily_groups.values())
        if len(daily_returns) > 1:
            mean_r = sum(daily_returns) / len(daily_returns)
            std_r  = math.sqrt(sum((r - mean_r) ** 2 for r in daily_returns) / (len(daily_returns) - 1))
            sharpe = (mean_r / std_r * math.sqrt(252)) if std_r > 0 else 0.0
        else:
            sharpe = 0.0

        coin_pnl = defaultdict(float)
        for t in trades:
            coin_pnl[t['coin']] += (t['pnl'] or 0.0)
        best_coin  = max(coin_pnl, key=coin_pnl.get) if coin_pnl else 'N/A'
        worst_coin = min(coin_pnl, key=coin_pnl.get) if coin_pnl else 'N/A'

        return {
            'total_trades': len(pnls),
            'win_rate': round(win_rate, 1),
            'profit_factor': round(profit_factor, 2),
            'total_pnl': round(total_pnl, 2),
            'starting_balance': starting,
            'final_balance': round(final, 2),
            'total_return_pct': round((final - starting) / starting * 100, 2),
            'max_drawdown_pct': round(max_dd * 100, 2),
            'sharpe': round(sharpe, 2),
            'best_coin': best_coin,
            'worst_coin': worst_coin,
        }

    def _equity_curve(self, trades: list[dict]) -> list[dict]:
        starting = 1000.0
        equity   = starting
        points   = []
        for t in sorted(trades, key=lambda x: x['exit_time'] or 0):
            equity += (t['pnl'] or 0.0)
            dt = datetime.fromtimestamp((t['exit_time'] or 0) / 1000, tz=timezone.utc)
            points.append({'x': dt.strftime('%Y-%m-%d'), 'y': round(equity, 2)})
        return points

    def _monthly_pnl(self, trades: list[dict]) -> dict:
        data = defaultdict(lambda: defaultdict(float))
        for t in trades:
            dt    = datetime.fromtimestamp(t['entry_time'] / 1000, tz=timezone.utc)
            month = dt.strftime('%Y-%m')
            data[t['coin']][month] += (t['pnl'] or 0.0)
        coin_counts = defaultdict(int)
        for t in trades:
            coin_counts[t['coin']] += 1
        top_coins = sorted(coin_counts, key=coin_counts.get, reverse=True)[:20]
        months    = sorted({datetime.fromtimestamp(t['entry_time']/1000, tz=timezone.utc).strftime('%Y-%m') for t in trades})
        return {'coins': top_coins, 'months': months, 'data': {c: dict(data[c]) for c in top_coins}}

    def _signal_effectiveness(self, trades: list[dict]) -> list[dict]:
        signals = ['news_score', 'macro_score', 'trend_score', 'liq_score', 'funding_score']
        results = []
        for sig in signals:
            wins   = [t[sig] for t in trades if (t['pnl'] or 0.0) > 0 and t[sig] is not None]
            losses = [t[sig] for t in trades if (t['pnl'] or 0.0) <= 0 and t[sig] is not None]
            results.append({
                'signal': sig.replace('_score', ''),
                'avg_win':  round(sum(wins)   / len(wins),   3) if wins   else 0.0,
                'avg_loss': round(sum(losses) / len(losses), 3) if losses else 0.0,
            })
        return results

    def _exit_breakdown(self, trades: list[dict]) -> dict:
        counts = defaultdict(int)
        for t in trades:
            counts[t['exit_reason'] or 'unknown'] += 1
        return dict(counts)

    def _per_coin_table(self, trades: list[dict]) -> list[dict]:
        grouped = defaultdict(list)
        for t in trades:
            grouped[t['coin']].append(t)
        rows = []
        for coin, ctrades in grouped.items():
            pnls     = [t['pnl'] or 0.0 for t in ctrades]
            wins     = [p for p in pnls if p > 0]
            hold_min = [(t['exit_time'] - t['entry_time']) / 60000
                        for t in ctrades if t['exit_time']]
            rows.append({
                'coin':        coin,
                'trades':      len(pnls),
                'wins':        len(wins),
                'win_rate':    round(len(wins) / len(pnls) * 100, 1) if pnls else 0,
                'total_pnl':   round(sum(pnls), 2),
                'avg_hold':    round(sum(hold_min) / len(hold_min), 1) if hold_min else 0,
                'best_trade':  round(max(pnls), 2) if pnls else 0,
                'worst_trade': round(min(pnls), 2) if pnls else 0,
            })
        return sorted(rows, key=lambda r: r['total_pnl'], reverse=True)

    def generate(self) -> None:
        trades   = self._load_trades()
        summary  = self._summary_stats(trades)
        equity   = self._equity_curve(trades)
        signals  = self._signal_effectiveness(trades)
        exits    = self._exit_breakdown(trades)
        per_coin = self._per_coin_table(trades)

        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>Booboo 2.0 Backtest Report</title>
<script src="{CHARTJS_CDN}"></script>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif;
          background: #0f0f0f; color: #e0e0e0; margin: 0; padding: 20px; }}
  h1 {{ color: #fff; font-size: 1.8rem; margin-bottom: 24px; }}
  h2 {{ color: #aaa; font-size: 1.1rem; margin: 32px 0 12px; border-bottom: 1px solid #333; padding-bottom: 6px; }}
  .cards {{ display: flex; flex-wrap: wrap; gap: 12px; margin-bottom: 24px; }}
  .card {{ background: #1a1a1a; border-radius: 8px; padding: 16px 24px; min-width: 160px; }}
  .card-label {{ font-size: 0.75rem; color: #888; margin-bottom: 4px; }}
  .card-value {{ font-size: 1.4rem; font-weight: 600; }}
  .pos {{ color: #22c55e; }} .neg {{ color: #ef4444; }} .neu {{ color: #e0e0e0; }}
  canvas {{ max-height: 320px; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 0.85rem; }}
  th {{ color: #888; text-align: left; padding: 8px 12px; border-bottom: 1px solid #333; cursor: pointer; user-select: none; }}
  td {{ padding: 7px 12px; border-bottom: 1px solid #222; }}
  tr:hover td {{ background: #1a1a1a; }}
  .green {{ color: #22c55e; }} .red {{ color: #ef4444; }}
  .chart-wrap {{ background: #1a1a1a; border-radius: 8px; padding: 16px; margin-bottom: 24px; }}
</style>
</head>
<body>
<h1>Booboo 2.0 Backtest Report</h1>

<h2>Summary</h2>
<div class="cards">
  <div class="card"><div class="card-label">Starting Balance</div>
    <div class="card-value neu">${summary.get('starting_balance', 1000):.2f}</div></div>
  <div class="card"><div class="card-label">Final Balance</div>
    <div class="card-value {'pos' if summary.get('total_pnl',0)>=0 else 'neg'}">${summary.get('final_balance',0):.2f}</div></div>
  <div class="card"><div class="card-label">Total Return</div>
    <div class="card-value {'pos' if summary.get('total_return_pct',0)>=0 else 'neg'}">{summary.get('total_return_pct',0):+.1f}%</div></div>
  <div class="card"><div class="card-label">Total Trades</div>
    <div class="card-value neu">{summary.get('total_trades',0)}</div></div>
  <div class="card"><div class="card-label">Win Rate</div>
    <div class="card-value neu">{summary.get('win_rate',0):.1f}%</div></div>
  <div class="card"><div class="card-label">Profit Factor</div>
    <div class="card-value neu">{summary.get('profit_factor',0):.2f}</div></div>
  <div class="card"><div class="card-label">Max Drawdown</div>
    <div class="card-value neg">-{summary.get('max_drawdown_pct',0):.1f}%</div></div>
  <div class="card"><div class="card-label">Sharpe Ratio</div>
    <div class="card-value neu">{summary.get('sharpe',0):.2f}</div></div>
  <div class="card"><div class="card-label">Best Coin</div>
    <div class="card-value pos">{summary.get('best_coin','N/A')}</div></div>
  <div class="card"><div class="card-label">Worst Coin</div>
    <div class="card-value neg">{summary.get('worst_coin','N/A')}</div></div>
</div>

<h2>Equity Curve</h2>
<div class="chart-wrap"><canvas id="equityChart"></canvas></div>

<h2>Exit Reason Breakdown</h2>
<div class="chart-wrap" style="max-width:400px"><canvas id="exitChart"></canvas></div>

<h2>Signal Effectiveness</h2>
<table>
  <tr><th>Signal</th><th>Avg Score (Winners)</th><th>Avg Score (Losers)</th></tr>
  {''.join(f'<tr><td>{s["signal"]}</td><td class="green">{s["avg_win"]:.3f}</td><td class="red">{s["avg_loss"]:.3f}</td></tr>' for s in signals)}
</table>

<h2>Per-Coin Results</h2>
<table id="coinTable">
  <tr>
    <th onclick="sortTable(0)">Coin</th>
    <th onclick="sortTable(1)">Trades</th>
    <th onclick="sortTable(2)">Wins</th>
    <th onclick="sortTable(3)">Win Rate</th>
    <th onclick="sortTable(4)">Total P&amp;L</th>
    <th onclick="sortTable(5)">Avg Hold (min)</th>
    <th onclick="sortTable(6)">Best Trade</th>
    <th onclick="sortTable(7)">Worst Trade</th>
  </tr>
  {''.join(f"""<tr>
    <td>{r['coin']}</td><td>{r['trades']}</td><td>{r['wins']}</td>
    <td>{"%.1f" % r['win_rate']}%</td>
    <td class="{'green' if r['total_pnl']>=0 else 'red'}">${r['total_pnl']:+.2f}</td>
    <td>{"%.1f" % r['avg_hold']}</td>
    <td class="green">${r['best_trade']:+.2f}</td>
    <td class="red">${r['worst_trade']:+.2f}</td>
  </tr>""" for r in per_coin)}
</table>

<script>
const equityData = {json.dumps(equity)};
const exitData   = {json.dumps(exits)};

new Chart(document.getElementById('equityChart'), {{
  type: 'line',
  data: {{
    labels: equityData.map(p => p.x),
    datasets: [{{ label: 'Balance ($)', data: equityData.map(p => p.y),
      borderColor: '#22c55e', backgroundColor: 'rgba(34,197,94,0.1)',
      fill: true, pointRadius: 0, tension: 0.3 }}]
  }},
  options: {{ plugins: {{ legend: {{ labels: {{ color: '#aaa' }} }} }},
    scales: {{ x: {{ ticks: {{ color: '#888', maxTicksLimit: 8 }}, grid: {{ color: '#222' }} }},
               y: {{ ticks: {{ color: '#888' }}, grid: {{ color: '#222' }} }} }} }}
}});

new Chart(document.getElementById('exitChart'), {{
  type: 'pie',
  data: {{
    labels: Object.keys(exitData),
    datasets: [{{ data: Object.values(exitData),
      backgroundColor: ['#ef4444','#22c55e','#3b82f6','#f59e0b','#8b5cf6'] }}]
  }},
  options: {{ plugins: {{ legend: {{ labels: {{ color: '#aaa' }} }} }} }}
}});

function sortTable(col) {{
  const table = document.getElementById('coinTable');
  const rows  = Array.from(table.rows).slice(1);
  const asc   = table.dataset.sortCol == col && table.dataset.sortDir == 'asc';
  rows.sort((a,b) => {{
    const av = a.cells[col].innerText.replace(/[$+%,]/g,'');
    const bv = b.cells[col].innerText.replace(/[$+%,]/g,'');
    const an = parseFloat(av), bn = parseFloat(bv);
    if (!isNaN(an) && !isNaN(bn)) return asc ? bn-an : an-bn;
    return asc ? bv.localeCompare(av) : av.localeCompare(bv);
  }});
  rows.forEach(r => table.appendChild(r));
  table.dataset.sortCol = col;
  table.dataset.sortDir = asc ? 'desc' : 'asc';
}}
</script>
</body>
</html>"""

        with open(self.output_path, 'w', encoding='utf-8') as f:
            f.write(html)
        log.info("Report written to %s", self.output_path)


if __name__ == '__main__':
    import sys
    db_path  = sys.argv[1] if len(sys.argv) > 1 else 'backtest/backtest.db'
    out_path = sys.argv[2] if len(sys.argv) > 2 else 'backtest/report.html'
    Reporter(db_path=db_path, output_path=out_path).generate()
