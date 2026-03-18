import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { LevelEntry } from '../types'
import LevelRow from '../components/LevelRow'

export default function Levels() {
  const [entries, setEntries] = useState<LevelEntry[]>([])
  const [newEntry, setNewEntry] = useState<LevelEntry>({ ticker: '', levels: '', holdPrice: '' })
  const [pipelineRunning, setPipelineRunning] = useState(false)
  const [message, setMessage] = useState<string | null>(null)

  const refresh = async () => {
    try {
      const data = await api.getLevels()
      setEntries(data.entries)
    } catch { /* ignore */ }
  }

  useEffect(() => { refresh() }, [])

  const handleAdd = async () => {
    if (!newEntry.ticker.trim()) return
    setMessage(null)
    try {
      await api.addLevel(newEntry)
      setNewEntry({ ticker: '', levels: '', holdPrice: '' })
      await refresh()
    } catch (e: unknown) {
      setMessage(e instanceof Error ? e.message : 'Failed to add')
    }
  }

  const handleUpdate = async (ticker: string, entry: LevelEntry) => {
    try {
      await api.updateLevel(ticker, entry)
      await refresh()
    } catch (e: unknown) {
      setMessage(e instanceof Error ? e.message : 'Failed to update')
    }
  }

  const handleDelete = async (ticker: string) => {
    try {
      await api.deleteLevel(ticker)
      await refresh()
    } catch (e: unknown) {
      setMessage(e instanceof Error ? e.message : 'Failed to delete')
    }
  }

  const handleRunPipeline = async () => {
    setPipelineRunning(true)
    setMessage(null)
    try {
      const result = await api.runPipeline()
      setMessage(result.ok ? 'Pipeline completed' : 'Pipeline failed')
      if (result.ok) await refresh()
    } catch (e: unknown) {
      setMessage(e instanceof Error ? e.message : 'Pipeline error')
    } finally {
      setPipelineRunning(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Levels</h1>
        <button
          onClick={handleRunPipeline}
          disabled={pipelineRunning}
          className="px-4 py-2 bg-purple-600 hover:bg-purple-700 text-white text-sm rounded disabled:opacity-40 transition-colors"
        >
          {pipelineRunning ? 'Running...' : 'Run Scrape Pipeline'}
        </button>
      </div>

      {message && (
        <div className={`text-sm ${message.includes('completed') ? 'text-green-400' : 'text-red-400'}`}>
          {message}
        </div>
      )}

      {/* Add form */}
      <div className="bg-slate-800 rounded-lg border border-slate-700 p-4">
        <h2 className="text-sm font-medium text-slate-400 mb-3">Add Ticker</h2>
        <div className="flex gap-3 items-end">
          <div>
            <label className="text-xs text-slate-500 block mb-1">Ticker</label>
            <input
              value={newEntry.ticker}
              onChange={(e) => setNewEntry((p) => ({ ...p, ticker: e.target.value }))}
              placeholder="AAPL"
              className="bg-slate-700 border border-slate-600 rounded px-3 py-1.5 text-sm text-white w-24 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div>
            <label className="text-xs text-slate-500 block mb-1">Hold Price</label>
            <input
              value={newEntry.holdPrice}
              onChange={(e) => setNewEntry((p) => ({ ...p, holdPrice: e.target.value }))}
              placeholder="10.00"
              className="bg-slate-700 border border-slate-600 rounded px-3 py-1.5 text-sm text-white w-24 focus:outline-none focus:border-blue-500"
            />
          </div>
          <div className="flex-1">
            <label className="text-xs text-slate-500 block mb-1">Levels</label>
            <input
              value={newEntry.levels}
              onChange={(e) => setNewEntry((p) => ({ ...p, levels: e.target.value }))}
              placeholder="10.00 then 10.50 then 11.00"
              className="bg-slate-700 border border-slate-600 rounded px-3 py-1.5 text-sm text-white w-full focus:outline-none focus:border-blue-500"
            />
          </div>
          <button
            onClick={handleAdd}
            className="px-4 py-1.5 bg-green-600 hover:bg-green-700 text-white text-sm rounded transition-colors"
          >
            Add
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="bg-slate-800 rounded-lg border border-slate-700 overflow-hidden">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b border-slate-700 text-slate-400 text-left">
              <th className="px-4 py-3 w-24">Ticker</th>
              <th className="px-4 py-3 w-28">Hold Price</th>
              <th className="px-4 py-3">Levels</th>
              <th className="px-4 py-3 w-28 text-right">Actions</th>
            </tr>
          </thead>
          <tbody>
            {entries.map((entry) => (
              <LevelRow
                key={entry.ticker}
                entry={entry}
                onSave={(updated) => handleUpdate(entry.ticker, updated)}
                onDelete={() => handleDelete(entry.ticker)}
              />
            ))}
            {entries.length === 0 && (
              <tr>
                <td colSpan={4} className="px-4 py-8 text-center text-slate-500">
                  No entries. Add a ticker above or run the scrape pipeline.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  )
}
