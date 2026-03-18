import { useState } from 'react'
import type { LevelEntry } from '../types'

interface Props {
  entry: LevelEntry
  onSave: (updated: LevelEntry) => void
  onDelete: () => void
}

export default function LevelRow({ entry, onSave, onDelete }: Props) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(entry)

  const handleEdit = () => {
    setDraft(entry)
    setEditing(true)
  }

  const handleSave = () => {
    onSave(draft)
    setEditing(false)
  }

  const handleCancel = () => {
    setDraft(entry)
    setEditing(false)
  }

  if (editing) {
    return (
      <tr className="border-b border-slate-700">
        <td className="px-4 py-2">
          <input
            value={draft.ticker}
            onChange={(e) => setDraft((p) => ({ ...p, ticker: e.target.value }))}
            className="bg-slate-700 border border-slate-600 rounded px-2 py-1 text-sm text-white w-20 focus:outline-none focus:border-blue-500"
          />
        </td>
        <td className="px-4 py-2">
          <input
            value={draft.holdPrice}
            onChange={(e) => setDraft((p) => ({ ...p, holdPrice: e.target.value }))}
            className="bg-slate-700 border border-slate-600 rounded px-2 py-1 text-sm text-white w-24 focus:outline-none focus:border-blue-500"
          />
        </td>
        <td className="px-4 py-2">
          <input
            value={draft.levels}
            onChange={(e) => setDraft((p) => ({ ...p, levels: e.target.value }))}
            className="bg-slate-700 border border-slate-600 rounded px-2 py-1 text-sm text-white w-full focus:outline-none focus:border-blue-500"
          />
        </td>
        <td className="px-4 py-2 text-right space-x-1">
          <button onClick={handleSave} className="text-xs text-green-400 hover:text-green-300">Save</button>
          <button onClick={handleCancel} className="text-xs text-slate-400 hover:text-slate-300">Cancel</button>
        </td>
      </tr>
    )
  }

  return (
    <tr className="border-b border-slate-700 hover:bg-slate-750">
      <td className="px-4 py-2 font-mono text-white">{entry.ticker}</td>
      <td className="px-4 py-2 font-mono text-slate-300">{entry.holdPrice || '-'}</td>
      <td className="px-4 py-2 text-slate-400 truncate max-w-xs">{entry.levels || '-'}</td>
      <td className="px-4 py-2 text-right space-x-2">
        <button onClick={handleEdit} className="text-xs text-blue-400 hover:text-blue-300">Edit</button>
        <button onClick={onDelete} className="text-xs text-red-400 hover:text-red-300">Delete</button>
      </td>
    </tr>
  )
}
