import { useEffect, useState } from 'react'
import { api } from '../api/client'
import type { ProcessStatus } from '../types'
import SettingField from '../components/SettingField'

export default function Settings() {
  const [sections, setSections] = useState<Record<string, Record<string, string>>>({})
  const [original, setOriginal] = useState<Record<string, string>>({})
  const [current, setCurrent] = useState<Record<string, string>>({})
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [botRunning, setBotRunning] = useState(false)

  useEffect(() => {
    api.getSettings().then((data) => {
      setSections(data.sections)
      const flat: Record<string, string> = {}
      for (const vals of Object.values(data.sections)) {
        for (const [k, v] of Object.entries(vals)) {
          flat[k] = v
        }
      }
      setOriginal({ ...flat })
      setCurrent({ ...flat })
    })

    api.getPipelineStatus().then((statuses) => {
      const bot = statuses.find((s: ProcessStatus) => s.name === 'bot')
      if (bot?.running) setBotRunning(true)
    })
  }, [])

  const handleChange = (key: string, value: string) => {
    setCurrent((prev) => ({ ...prev, [key]: value }))
  }

  const isDirty = Object.keys(current).some((k) => current[k] !== original[k])

  const handleSave = async () => {
    setSaving(true)
    setMessage(null)
    try {
      const changed: Record<string, string> = {}
      for (const k of Object.keys(current)) {
        if (current[k] !== original[k]) changed[k] = current[k]
      }
      await api.putSettings(changed)
      setOriginal({ ...current })
      setMessage('Saved')
    } catch (e: unknown) {
      setMessage(e instanceof Error ? e.message : 'Save failed')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-xl font-bold text-white">Settings</h1>
        <button
          onClick={handleSave}
          disabled={!isDirty || saving}
          className="px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm rounded disabled:opacity-40 transition-colors"
        >
          {saving ? 'Saving...' : 'Save Changes'}
        </button>
      </div>

      {botRunning && (
        <div className="bg-yellow-900/50 border border-yellow-700 text-yellow-300 text-sm rounded-lg px-4 py-2">
          Bot is running. Restart it for config changes to take effect.
        </div>
      )}

      {message && (
        <div className={`text-sm ${message === 'Saved' ? 'text-green-400' : 'text-red-400'}`}>
          {message}
        </div>
      )}

      {Object.entries(sections).map(([section, keys]) => (
        <div key={section} className="bg-slate-800 rounded-lg border border-slate-700 p-4">
          <h2 className="text-sm font-medium text-slate-400 mb-3">{section}</h2>
          <div className="divide-y divide-slate-700">
            {Object.keys(keys).map((key) => (
              <SettingField
                key={key}
                name={key}
                value={current[key] ?? ''}
                onChange={handleChange}
              />
            ))}
          </div>
        </div>
      ))}
    </div>
  )
}
