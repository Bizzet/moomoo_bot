import { useWebSocket } from '../hooks/useWebSocket'
import type { DashboardSnapshot } from '../types'
import RiskGauge from '../components/RiskGauge'
import PositionCard from '../components/PositionCard'

export default function Dashboard() {
  const { data, connected } = useWebSocket<DashboardSnapshot>('/api/ws/dashboard')

  if (!data) {
    return (
      <div className="text-slate-400">
        {connected ? 'Loading...' : 'Connecting to server...'}
      </div>
    )
  }

  const { processes, risk, ib_prices, recent_logs } = data

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Dashboard</h1>
        <span className={`text-xs px-2 py-1 rounded ${connected ? 'bg-green-900 text-green-300' : 'bg-red-900 text-red-300'}`}>
          {connected ? 'Live' : 'Disconnected'}
        </span>
      </div>

      {/* Process status indicators */}
      <div className="flex gap-4">
        {processes.map((p) => (
          <div key={p.name} className="flex items-center gap-2 bg-slate-800 rounded px-3 py-2 border border-slate-700">
            <span className={`w-2 h-2 rounded-full ${p.running ? 'bg-green-500' : 'bg-red-500'}`} />
            <span className="text-sm text-slate-300">{p.label ?? p.name}</span>
          </div>
        ))}
      </div>

      {/* Risk gauges */}
      <div className="grid grid-cols-3 gap-4">
        <RiskGauge
          label="Daily P&L"
          current={Math.abs(risk.daily_pnl)}
          max={risk.max_daily_loss}
          format={(n) => `$${n.toFixed(0)}`}
          invert
        />
        <RiskGauge
          label="Trades"
          current={risk.trade_count}
          max={risk.max_daily_trades}
        />
        <RiskGauge
          label="Open Positions"
          current={risk.open_positions}
          max={risk.max_open_positions}
        />
      </div>

      {/* IB Prices */}
      {Object.keys(ib_prices).length > 0 && (
        <div>
          <h2 className="text-sm font-medium text-slate-400 mb-3">Live Prices</h2>
          <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-3">
            {Object.entries(ib_prices).map(([ticker, price]) => (
              <PositionCard key={ticker} ticker={ticker} price={price} />
            ))}
          </div>
        </div>
      )}

      {/* Recent logs */}
      <div>
        <h2 className="text-sm font-medium text-slate-400 mb-2">Recent Logs</h2>
        <div className="bg-slate-900 rounded-lg border border-slate-700 p-3 max-h-64 overflow-y-auto font-mono text-xs leading-5">
          {recent_logs.length === 0 ? (
            <div className="text-slate-500">No logs yet</div>
          ) : (
            recent_logs.map((line, i) => (
              <div key={i} className="text-slate-400 hover:text-slate-200">
                {line}
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  )
}
