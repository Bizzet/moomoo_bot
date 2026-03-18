import { useEffect, useState, useCallback } from 'react'
import { api } from '../api/client'
import type { ProcessStatus } from '../types'
import ProcessStatusCard from '../components/ProcessStatusCard'

export default function Pipeline() {
  const [statuses, setStatuses] = useState<ProcessStatus[]>([])
  const [logs, setLogs] = useState<Record<string, string[]>>({})
  const [expandedLog, setExpandedLog] = useState<string | null>(null)
  const [loading, setLoading] = useState<string | null>(null)

  const refresh = useCallback(async () => {
    try {
      const data = await api.getPipelineStatus()
      setStatuses(data)
    } catch { /* ignore */ }
  }, [])

  useEffect(() => {
    refresh()
    const id = setInterval(refresh, 3000)
    return () => clearInterval(id)
  }, [refresh])

  const handleStart = async (name: string) => {
    setLoading(name)
    try {
      await api.startComponent(name)
      await refresh()
    } finally {
      setLoading(null)
    }
  }

  const handleStop = async (name: string) => {
    setLoading(name)
    try {
      await api.stopComponent(name)
      await refresh()
    } finally {
      setLoading(null)
    }
  }

  const toggleLogs = async (name: string) => {
    if (expandedLog === name) {
      setExpandedLog(null)
      return
    }
    try {
      const data = await api.getComponentLogs(name)
      setLogs((prev) => ({ ...prev, [name]: data.lines }))
    } catch { /* ignore */ }
    setExpandedLog(name)
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-white">Pipeline</h1>

      <div className="grid grid-cols-3 gap-4">
        {statuses.map((s) => (
          <ProcessStatusCard
            key={s.name}
            status={s}
            onStart={() => handleStart(s.name)}
            onStop={() => handleStop(s.name)}
            loading={loading === s.name}
          />
        ))}
      </div>

      {/* Log viewers */}
      <div className="space-y-3">
        <h2 className="text-sm font-medium text-slate-400">Logs</h2>
        {statuses.map((s) => (
          <div key={s.name} className="border border-slate-700 rounded-lg overflow-hidden">
            <button
              onClick={() => toggleLogs(s.name)}
              className="w-full flex justify-between items-center px-4 py-2 bg-slate-800 text-sm text-slate-300 hover:bg-slate-750"
            >
              <span>{s.label ?? s.name}</span>
              <span className="text-xs text-slate-500">
                {expandedLog === s.name ? 'collapse' : 'expand'}
              </span>
            </button>
            {expandedLog === s.name && (
              <div className="bg-slate-900 p-3 max-h-80 overflow-y-auto font-mono text-xs leading-5">
                {(logs[s.name] ?? []).length === 0 ? (
                  <div className="text-slate-500">No logs available</div>
                ) : (
                  (logs[s.name] ?? []).map((line, i) => (
                    <div key={i} className="text-slate-400">{line}</div>
                  ))
                )}
              </div>
            )}
          </div>
        ))}
      </div>
    </div>
  )
}
