interface Datum { x: number; y: number }

interface LineChartProps {
  data: Datum[]
  xLabel: string
  yLabel: string
  formatY?: (value: number) => string
}

export function LineChart({ data, xLabel, yLabel, formatY = compact }: LineChartProps) {
  const width = 680
  const height = 250
  const margin = { top: 18, right: 24, bottom: 44, left: 74 }
  const xValues = data.map((point) => point.x)
  const yValues = data.map((point) => point.y)
  const minX = Math.min(...xValues)
  const maxX = Math.max(...xValues)
  const maxY = Math.max(...yValues, 1)
  const sx = (value: number) => margin.left + ((value - minX) / Math.max(maxX - minX, 1)) * (width - margin.left - margin.right)
  const sy = (value: number) => height - margin.bottom - (value / maxY) * (height - margin.top - margin.bottom)
  const points = data.map((point) => `${sx(point.x)},${sy(point.y)}`).join(' ')
  const ticks = [0, 0.25, 0.5, 0.75, 1]

  if (!data.length) return <p className="empty-copy">No experiment records are available.</p>

  return (
    <svg className="line-chart" viewBox={`0 0 ${width} ${height}`} role="img" aria-label={`${xLabel} versus ${yLabel}`}>
      {ticks.map((tick) => {
        const y = sy(maxY * tick)
        return (
          <g key={tick}>
            <line x1={margin.left} y1={y} x2={width - margin.right} y2={y} className="chart-gridline" />
            <text x={margin.left - 12} y={y + 4} textAnchor="end" className="chart-label">{formatY(maxY * tick)}</text>
          </g>
        )
      })}
      <polyline points={points} className="chart-line" />
      {data.map((point) => (
        <g key={`${point.x}-${point.y}`}>
          <circle cx={sx(point.x)} cy={sy(point.y)} r="4.5" className="chart-point" />
          <text x={sx(point.x)} y={height - 20} textAnchor="middle" className="chart-label">{point.x}</text>
        </g>
      ))}
      <text x={(margin.left + width - margin.right) / 2} y={height - 2} textAnchor="middle" className="chart-axis-title">{xLabel}</text>
      <text transform={`translate(16 ${(margin.top + height - margin.bottom) / 2}) rotate(-90)`} textAnchor="middle" className="chart-axis-title">{yLabel}</text>
    </svg>
  )
}

function compact(value: number) {
  return new Intl.NumberFormat('en', { notation: 'compact', maximumFractionDigits: 1 }).format(value)
}
