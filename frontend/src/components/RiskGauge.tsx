interface Props {
  label: string
  current: number
  max: number
  format?: (n: number) => string
  invert?: boolean
}

export default function RiskGauge({ label, current, max, format }: Props) {
  const ratio = max > 0 ? Math.abs(current) / max : 0
  const clamped = Math.min(ratio, 1)
  const pct = Math.round(clamped * 100)

  let color = 'bg-green-500'
  if (clamped > 0.75) color = 'bg-red-500'
  else if (clamped > 0.5) color = 'bg-yellow-500'

  const display = format ? format(current) : `${current}`
  const maxDisplay = format ? format(max) : `${max}`

  return (
    <div className="bg-slate-800 rounded-lg p-3 border border-slate-700">
      <div className="flex justify-between text-xs text-slate-400 mb-1">
        <span>{label}</span>
        <span>
          {display} / {maxDisplay}
        </span>
      </div>
      <div className="w-full h-2 bg-slate-700 rounded-full overflow-hidden">
        <div
          className={`h-full ${color} rounded-full transition-all duration-500`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}
