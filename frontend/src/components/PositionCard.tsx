interface Props {
  ticker: string
  price: {
    close: number
    high: number
    low: number
    volume: number
  }
}

export default function PositionCard({ ticker, price }: Props) {
  return (
    <div className="bg-slate-800 rounded-lg p-3 border border-slate-700">
      <div className="flex justify-between items-center mb-2">
        <span className="font-bold text-white">{ticker}</span>
        <span className="text-lg font-mono text-white">${price.close.toFixed(2)}</span>
      </div>
      <div className="grid grid-cols-3 gap-2 text-xs text-slate-400">
        <div>
          <div className="text-slate-500">High</div>
          <div>${price.high.toFixed(2)}</div>
        </div>
        <div>
          <div className="text-slate-500">Low</div>
          <div>${price.low.toFixed(2)}</div>
        </div>
        <div>
          <div className="text-slate-500">Vol</div>
          <div>{price.volume.toLocaleString()}</div>
        </div>
      </div>
    </div>
  )
}
