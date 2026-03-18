export interface ProcessStatus {
  name: string
  label: string | null
  running: boolean
  pid: number | null
  uptime_seconds: number
  error?: string
}

export interface ActionResult {
  ok: boolean
  pid?: number
  error?: string
}

export interface RiskState {
  daily_pnl: number
  max_daily_loss: number
  trade_count: number
  max_daily_trades: number
  open_positions: number
  max_open_positions: number
}

export interface DashboardSnapshot {
  processes: ProcessStatus[]
  risk: RiskState
  ib_prices: Record<string, {
    time: number
    open: number
    high: number
    low: number
    close: number
    volume: number
  }>
  recent_logs: string[]
}

export interface LevelEntry {
  ticker: string
  levels: string
  holdPrice: string
}

export interface SettingsResponse {
  sections: Record<string, Record<string, string>>
}
