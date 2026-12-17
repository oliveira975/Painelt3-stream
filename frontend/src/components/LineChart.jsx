// Gráfico de linhas em SVG puro, com crosshair + tooltip ao passar o mouse.
// series: [{ name, color, values: [número | null], dashed? }] — null = sem dado; dashed = linha tracejada
//   (ex.: meta da hora), sem rótulo na ponta.
// refLines: [{ value, label }] — linhas horizontais tracejadas (ex: 100%).
// refSeries: { name, values } — série de referência tracejada (ex: ritmo da meta).
import { useState } from 'react'
import { herda } from '../lib/escopo.js'
import { useLargura } from '../lib/ganchos.js'
import './LineChart.escopo.css'

const PAD = { top: 14, right: 64, bottom: 28, left: 46 }
const FMT = (v) => String(Math.round(v))
function niceStep(raw) {
  const p = Math.pow(10, Math.floor(Math.log10(raw)))
  const n = raw / p
  return (n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10) * p
}

export default function LineChart(props) {
  const { categories, series, refLines = [], refSeries = null, format = FMT, height = 240 } = props
  const [wrap, width] = useLargura(600, 280)
  const [hover, setHover] = useState(null)

  const innerW = width - PAD.left - PAD.right
  const innerH = height - PAD.top - PAD.bottom
  const vals = [...series.flatMap((s) => s.values), ...refLines.map((r) => r.value), ...(refSeries ? refSeries.values : [])].filter((v) => v != null)
  const max = Math.max(1, ...vals)
  const passo0 = niceStep(max / 4)
  const yMax = Math.ceil(max / passo0) * passo0
  const passo = niceStep(yMax / 4)
  const ticks = []
  for (let v = 0; v <= yMax + 1e-9; v += passo) ticks.push(v)

  const x = (i) => {
    const n = categories.length
    return PAD.left + (n <= 1 ? innerW / 2 : (i / (n - 1)) * innerW)
  }
  const y = (v) => PAD.top + innerH - (v / yMax) * innerH
  // Quebra a linha onde não tem dado (null), em vez de ligar por cima do buraco.
  function pathFor(values) {
    let d = ''
    let pen = false
    values.forEach((v, i) => {
      if (v == null) {
        pen = false
        return
      }
      d += `${pen ? 'L' : 'M'}${x(i).toFixed(1)},${y(v).toFixed(1)}`
      pen = true
    })
    return d
  }

  // Rótulo direto na ponta direita de cada série (último valor não nulo), afastando os sobrepostos.
  const endLabels = series
    .filter((s) => !s.dashed)
    .map((s) => {
      const i = s.values.findLastIndex((v) => v != null)
      return i === -1 ? null : { name: s.name, color: s.color, x: x(i), y: y(s.values[i]) }
    })
    .filter(Boolean)
    .sort((a, b) => a.y - b.y)
  for (let i = 1; i < endLabels.length; i++) if (endLabels[i].y - endLabels[i - 1].y < 13) endLabels[i].y = endLabels[i - 1].y + 13
  const bottom = PAD.top + innerH - 4
  const overflow = endLabels.length ? endLabels[endLabels.length - 1].y - bottom : 0
  if (overflow > 0) endLabels.forEach((l) => (l.y -= overflow))

  function onMove(ev) {
    const rect = wrap.current.getBoundingClientRect()
    const px = ev.clientX - rect.left
    const n = categories.length
    if (!n) return
    let best = 0
    for (let i = 1; i < n; i++) if (Math.abs(x(i) - px) < Math.abs(x(best) - px)) best = i
    setHover(best)
  }
  let tip = null
  if (hover != null && hover < categories.length) {
    const i = hover
    const rows = series
      .filter((s) => s.values[i] != null && !s.dashed)
      .map((s) => ({ name: s.name, color: s.color, dashed: !!s.dashed, value: format(s.values[i]) }))
    if (refSeries && refSeries.values[i] != null) rows.push({ name: refSeries.name, color: null, value: format(refSeries.values[i]) })
    const left = x(i)
    tip = { title: categories[i], rows, left, flip: left > width * 0.6 }
  }
  // Rótulos do eixo X: se forem muitos, mostra só alguns.
  const xLabelEvery = Math.max(1, Math.ceil(categories.length / Math.floor(innerW / 56)))

  return (
    <div {...herda(props)} ref={wrap} className="lc" onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <svg width={width} height={height} role="img">
        <g className="grid">
          {ticks.map((t) => (
            <g key={t}>
              <line x1={PAD.left} x2={PAD.left + innerW} y1={y(t)} y2={y(t)} className={t === 0 ? 'base' : undefined} />
              <text x={PAD.left - 8} y={y(t) + 3.5} textAnchor="end">
                {format(t)}
              </text>
            </g>
          ))}
        </g>
        <g className="xaxis">
          {categories.map((c, i) => (
            <text key={i} x={x(i)} y={height - 8} textAnchor="middle" style={i % xLabelEvery === 0 || i === categories.length - 1 ? undefined : { display: 'none' }}>
              {c}
            </text>
          ))}
        </g>
        {refLines.map((r) => (
          <g key={r.label} className="ref">
            <line x1={PAD.left} x2={PAD.left + innerW} y1={y(r.value)} y2={y(r.value)} />
            <text x={PAD.left + 6} y={y(r.value) - 5}>
              {r.label}
            </text>
          </g>
        ))}
        {refSeries && <path className="ref-path" d={pathFor(refSeries.values)} />}
        {hover != null && <line className="cross" x1={x(hover)} x2={x(hover)} y1={PAD.top} y2={PAD.top + innerH} />}
        {series.map((s) => (
          <g key={s.name}>
            <path
              d={pathFor(s.values)}
              fill="none"
              stroke={s.color}
              strokeWidth={s.dashed ? 1.75 : 2}
              strokeDasharray={s.dashed ? '6 5' : undefined}
              opacity={s.dashed ? 0.85 : 1}
              strokeLinejoin="round"
              strokeLinecap="round"
            />
            {(s.dashed ? [] : s.values).map((v, i) =>
              v != null && (hover === i || s.values.length === 1) ? <circle key={i} cx={x(i)} cy={y(v)} r="4.5" fill={s.color} className="dot" /> : null,
            )}
          </g>
        ))}
        {endLabels.map((l) => (
          <text key={l.name} className="endlbl" x={Math.min(l.x + 8, width - PAD.right + 8)} y={l.y + 3.5}>
            {l.name}
          </text>
        ))}
      </svg>
      {tip && (
        <div className="tip" style={tip.flip ? { right: width - tip.left + 12 + 'px' } : { left: tip.left + 12 + 'px' }}>
          <div className="tip-title">{tip.title}</div>
          {tip.rows.map((r) => (
            <div key={r.name} className="tip-row">
              <span className={'sw' + (!r.color || r.dashed ? ' dashed' : '')} style={r.dashed ? { borderTopColor: r.color } : r.color ? { background: r.color } : {}}></span>
              <span className="tip-name">{r.name}</span>
              <span className="tip-val">{r.value}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
