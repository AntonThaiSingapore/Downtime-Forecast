import type { CurvePoint } from "@/lib/types"

type Series = { label: string; color: string; points: CurvePoint[]; dashed?: boolean; stepAfter?: boolean }
const shades = ["#10816e", "#315eaa", "#b35823", "#64768a", "#a35d90"]
export const seriesColors = shades

function linePoints(series: Series): CurvePoint[] {
  if (!series.stepAfter) return series.points
  return series.points.flatMap((point, index) => index === 0 ? [point] : [
    [point[0], series.points[index - 1][1]], point,
  ])
}

export function Plot({
  series, domain = [0, 1], formatX = value => `${Math.round(100 * value)}%`, label, xLabel, yLabel,
}: {
  series: Series[]; domain?: [number, number]; formatX?: (value: number) => string; label: string;
  xLabel?: string; yLabel?: string;
}) {
  if (!series.some(item => item.points.length > 0)) {
    return <div className="empty">No forecast observations in this window.</div>
  }
  const width = 660, height = 208
  const left = 53, right = 27, top = 15, bottom = 34
  const innerWidth = width - left - right, innerHeight = height - top - bottom
  const range = domain[1] - domain[0]
  const x = (value: number) => left + (range > 0 ? (value - domain[0]) / range : 0) * innerWidth
  const y = (value: number) => top + (1 - value) * innerHeight
  const ticks = [0, 0.25, 0.5, 0.75, 1]

  return <figure className="plot">
    {yLabel ? <div className="axis-label">{yLabel}</div> : null}
    <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label={label}>
      {ticks.map(value => <g key={value}>
        <line x1={left} x2={width - right} y1={y(value)} y2={y(value)} className="plot-grid" />
        <text x={left - 9} y={y(value) + 4} textAnchor="end">{Math.round(value * 100)}%</text>
      </g>)}
      {ticks.map(fraction => <text key={fraction} x={left + fraction * innerWidth} y={height - 10} textAnchor="middle">
        {formatX(domain[0] + fraction * range)}
      </text>)}
      {series.map(item => <g key={item.label}>
        <polyline points={linePoints(item).map(([time, value]) => `${x(time).toFixed(2)},${y(value).toFixed(2)}`).join(" ")}
          stroke={item.color} strokeWidth={item.dashed ? 1.6 : 2.3} strokeDasharray={item.dashed ? "5 5" : undefined}
          strokeLinejoin="round" strokeLinecap="round" fill="none" />
        {item.points.length === 1 ? <circle r={3.5} cx={x(item.points[0][0])} cy={y(item.points[0][1])} fill={item.color} /> : null}
      </g>)}
    </svg>
    {xLabel ? <div className="axis-label horizontal">{xLabel}</div> : null}
    <figcaption className="plot-legend">
      {series.map(item => <span key={item.label}><i style={{ borderColor: item.color, borderStyle: item.dashed ? "dashed" : "solid" }} />{item.label}</span>)}
    </figcaption>
  </figure>
}
