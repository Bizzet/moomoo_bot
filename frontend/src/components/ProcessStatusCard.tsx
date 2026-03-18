import type { ProcessStatus } from '../types'

function formatUptime(seconds: number): string {
  if (seconds < 60) return `${Math.floor(seconds)}s`
  if (seconds < 3600) return `${Math.floor(seconds / 60)}m ${Math.floor(seconds % 60)}s`
  const h = Math.floor(seconds / 3600)
  const m = Math.floor((seconds % 3600) / 60)
  return `${h}h ${m}m`
}

interface Props {
  status: ProcessStatus
  onStart: () => void
  onStop: () => void
  loading?: boolean
}

export default function ProcessStatusCard({ status, onStart, onStop, loading }: Props) {
  return (
    <div className="bg-slate-800 rounded-lg p-4 border border-slate-700">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <span
            className={`w-2.5 h-2.5 rounded-full ${
              status.running ? 'bg-green-500 shadow-[0_0_6px_rgba(34,197,94,0.5)]' : 'bg-red-500'
            }`}
          />
          <span className="font-medium text-white">{status.label ?? status.name}</span>
        </div>
        <button
          onClick={status.running ? onStop : onStart}
          disabled={loading}
          className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
            status.running
              ? 'bg-red-600 hover:bg-red-700 text-white'
              : 'bg-green-600 hover:bg-green-700 text-white'
          } disabled:opacity-50`}
        >
          {loading ? '...' : status.running ? 'Stop' : 'Start'}
        </button>
      </div>
      <div className="text-xs text-slate-400 space-y-0.5">
        {status.running && <div>PID: {status.pid}</div>}
        {status.running && <div>Uptime: {formatUptime(status.uptime_seconds)}</div>}
        {!status.running && <div>Stopped</div>}
      </div>
    </div>
  )
}
