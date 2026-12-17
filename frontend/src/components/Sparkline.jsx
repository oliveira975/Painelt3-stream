// Mini gráfico de área (como os dos cartões do template MUI), com tooltip ao passar o mouse.
// values: [número | null]; labels: rótulo de cada ponto (ex.: "22h").
// meta: [número | null] — meta da hora, linha tracejada na mesma cor.
// corte/trechos: dois trechos (Marshall: 19h–22h e 22h–06h), a linha não liga um no outro.
import { useMemo, useState } from 'react'
import { herda, cl } from '../lib/escopo.js'
import { useLargura } from '../lib/ganchos.js'
import './Sparkline.escopo.css'

const PAD = 3
const FMT = (v) => Math.round(v).toLocaleString('pt-BR')

export default function Sparkline(props) {
  const { values, labels = [], color = '#2a78d6', height = 50, meta = null, eixo = false, format = FMT, corte = 0, trechos = [] } = props
  const [wrap, width] = useLargura(160, 40)
  const [uid] = useState(() => 'sp' + Math.random().toString(36).slice(2, 8))
  const [hover, setHover] = useState(null)

  const max = Math.max(1, ...values.filter((v) => v != null), ...(meta || []).filter((v) => v != null))
  const x = (i) => (values.length <= 1 ? width / 2 : PAD + (i / (values.length - 1)) * (width - PAD * 2))
  const y = (v) => PAD + (height - PAD * 2) * (1 - v / max)

  const { linha, linhaMeta, area } = useMemo(() => {
    const g = corte > 0 ? [[0, corte], [corte, values.length]] : [[0, values.length]]
    const grupos = g.map(([a, b]) => values.map((v, i) => (v == null || i < a || i >= b ? null : [x(i), y(v)])).filter(Boolean))
    const caminho = (p) => p.map((q, i) => `${i ? 'L' : 'M'}${q[0].toFixed(1)},${q[1].toFixed(1)}`).join('')
    const base = height - PAD
    return {
      linha: grupos.map(caminho).join(''),
      linhaMeta: meta ? caminho(meta.map((v, i) => (v == null ? null : [x(i), y(v)])).filter(Boolean)) : '',
      area: grupos
        .filter((p) => p.length >= 2)
        .map((p) => `${caminho(p)}L${p.at(-1)[0].toFixed(1)},${base}L${p[0][0].toFixed(1)},${base}Z`)
        .join(''),
    }
  }, [values, meta, width, height, corte, max]) // eslint-disable-line react-hooks/exhaustive-deps
  const xCorte = corte > 0 ? (x(corte - 1) + x(corte)) / 2 : null

  function onMove(e) {
    const r = wrap.current.getBoundingClientRect()
    const n = values.length
    if (!n) return
    setHover(Math.max(0, Math.min(n - 1, Math.round(((e.clientX - r.left - PAD) / (r.width - PAD * 2)) * (n - 1)))))
  }
  let tip = null
  if (hover != null) {
    const v = values[hover]
    const m = meta ? meta[hover] : null
    tip = { x: x(hover), y: v == null ? null : y(v), label: labels[hover] || '', valor: v == null ? '—' : format(v), meta: m == null ? '' : format(m) }
  }

  return (
    <div {...herda(props)} ref={wrap} className={cl("sp", props.className)} style={{ height: height + 'px' }} onMouseMove={onMove} onMouseLeave={() => setHover(null)}>
      <svg width={width} height={height} role="img" aria-label={labels.map((l, i) => `${l}: ${values[i] ?? '—'}`).join(', ')}>
        <defs>
          <linearGradient id={uid} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={color} stopOpacity="0.28" />
            <stop offset="100%" stopColor={color} stopOpacity="0" />
          </linearGradient>
        </defs>
        {xCorte != null && <rect className="trecho1" x="0" y="0" width={xCorte} height={height} />}
        {xCorte != null && <line className="divisor" x1={xCorte} x2={xCorte} y1="0" y2={height} />}
        {area && <path d={area} fill={`url(#${uid})`} />}
        {linhaMeta && <path d={linhaMeta} fill="none" stroke={color} strokeWidth="1.5" strokeDasharray="5 4" opacity="0.8" />}
        <path d={linha} fill="none" stroke={color} strokeWidth="2" strokeLinejoin="round" strokeLinecap="round" />
        {tip && (
          <>
            <line className="cruz" x1={tip.x} x2={tip.x} y1={0} y2={height} />
            {tip.y != null && <circle cx={tip.x} cy={tip.y} r="4" fill={color} className="ponto" />}
          </>
        )}
      </svg>
      {xCorte != null && trechos.length > 0 && (
        <div className="trechos">
          <span style={{ right: `calc(100% - ${xCorte - 4}px)` }}>{trechos[0]}</span>
          <span style={{ left: xCorte + 4 + 'px' }}>{trechos[1]}</span>
        </div>
      )}
      {eixo && (
        <div className="eixo">
          {labels.map((l, i) => (
            <span key={i} style={{ left: x(i) + 'px', transform: i === 0 ? 'none' : i === labels.length - 1 ? 'translateX(-100%)' : 'translateX(-50%)' }}>
              {l}
            </span>
          ))}
        </div>
      )}
      {tip && (
        <div className="tip" style={{ left: tip.x + 'px' }}>
          <b>{tip.valor}</b> <span>{tip.label}</span>
          {tip.meta && <span> · meta {tip.meta}</span>}
        </div>
      )}
    </div>
  )
}
