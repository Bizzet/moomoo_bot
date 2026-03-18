interface Props {
  name: string
  value: string
  onChange: (key: string, value: string) => void
}

export default function SettingField({ name, value, onChange }: Props) {
  return (
    <div className="flex items-center justify-between gap-4 py-2">
      <label className="text-sm text-slate-300 font-mono shrink-0">{name}</label>
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(name, e.target.value)}
        className="bg-slate-700 border border-slate-600 rounded px-3 py-1.5 text-sm text-white w-48 focus:outline-none focus:border-blue-500"
      />
    </div>
  )
}
