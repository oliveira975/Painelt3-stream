// Aviso dos batches acompanhados (caixinha no card da tela Batches): quando marca e depois a cada 5 min
// mostra como está cada batch (para montar / pick cart, current user, andar, totes terminados). Batch que
// sumiu da lista (todas as tarefas fecharam): avisa e sai do acompanhamento.
import { useEffect, useRef, useState } from 'react'
import { montarBatches, coletaDoPickCart, batchesAcompanhados } from '../lib/batches.js'
import { useReativo } from '../lib/reativo.js'
import { useUltimo } from '../lib/ganchos.js'
import { herda, cl } from '../lib/escopo.js'
import './AvisoBatch.escopo.css'

const CINCO_MIN = 5 * 60 * 1000
const CURTO = { 'Ready For Assignment': 'Ready', Assigned: 'Assigned', 'In Progress': 'In Progress' }

// "2 no M3, 1 no M1"
function porAndar(l) {
  const n = {}
  for (const w of l) n[w.andar || '?'] = (n[w.andar || '?'] || 0) + 1
  return Object.entries(n)
    .map(([a, q]) => `${q} no ${a}`)
    .join(', ')
}

export default function AvisoBatch(props) {
  const { resourceBatch = null, pickCart = null, onAviso } = props
  useReativo(batchesAcompanhados)
  const [balao, setBalao] = useState(null)
  const ultimo = useRef(0)
  const antes = useRef('')
  const vivo = useUltimo({ resourceBatch, pickCart, onAviso, balao })

  function linha(b, porBatch) {
    const x = porBatch[b]
    if (!x) return { batch: b, texto: 'saiu da lista (as tarefas do batch fecharam)', fim: true }
    const totes = x.totes.length ? ` · totes ${x.totes.filter((c) => c.coletado).length}/${x.totes.length} terminados` : ''
    if (x.picks.length) {
      const p = x.picks.map((t) => `${t.carrinho || t.tarefa} · ${t.usuario || 'sem usuário'} · ${t.andar} · ${CURTO[t.status] || t.status}`).join(' | ')
      const wr = x.wr.length ? ` · ${x.wr.length} WRPICK ainda para montar (${porAndar(x.wr)})` : ''
      return { batch: b, texto: p + totes + wr, fim: false }
    }
    return { batch: b, texto: `para montar · ${x.wr.length + x.outras.length} WRPICK (${porAndar([...x.wr, ...x.outras])})`, fim: false }
  }
  function avisar() {
    const { resourceBatch, pickCart, onAviso } = vivo.current
    if (!resourceBatch || !batchesAcompanhados.value.length) return
    ultimo.current = Date.now()
    const porBatch = {}
    for (const x of montarBatches(resourceBatch, coletaDoPickCart(pickCart))) porBatch[x.batch] = x
    const linhas = batchesAcompanhados.value.map((b) => linha(b, porBatch))
    setBalao({ linhas })
    for (const l of linhas) onAviso && onAviso({ chave: 'acomp-' + l.batch + '-' + ultimo.current, titulo: 'Batch ' + l.batch, texto: l.texto })
    try {
      if ('Notification' in window && Notification.permission === 'granted') {
        new Notification(linhas.length === 1 ? `Batch ${linhas[0].batch}` : `${linhas.length} batches acompanhados`, {
          body: linhas.map((l) => `${l.batch}: ${l.texto}`).join('\n'),
          tag: 'batch-acompanhado',
        })
      }
    } catch {}
    const fim = new Set(linhas.filter((l) => l.fim).map((l) => l.batch))
    if (fim.size) batchesAcompanhados.value = batchesAcompanhados.value.filter((b) => !fim.has(b))
  }

  const chave = batchesAcompanhados.value.join(',')
  useEffect(() => {
    const velho = antes.current
    antes.current = chave
    const novos = chave.split(',').filter((b) => b && !velho.split(',').includes(b))
    if (!batchesAcompanhados.value.length) {
      const b = vivo.current.balao
      if (b && !b.linhas.some((l) => l.fim)) setBalao(null)
      return
    }
    if (novos.length && vivo.current.resourceBatch) avisar()
  }, [chave]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (resourceBatch && batchesAcompanhados.value.length && !ultimo.current) avisar()
  }, [resourceBatch]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const t = setInterval(() => {
      if (batchesAcompanhados.value.length && Date.now() - ultimo.current >= CINCO_MIN) avisar()
    }, 15 * 1000)
    return () => clearInterval(t)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!balao) return null
  return (
    <div {...herda(props)} className="modal-fundo" role="alertdialog" aria-modal="true" aria-labelledby="pop-batch" onClick={(e) => e.target === e.currentTarget && setBalao(null)}>
      <div className={cl('modal pop', { fim: balao.linhas.every((l) => l.fim) })}>
        <h2 id="pop-batch">{balao.linhas.length === 1 ? 'Batch acompanhado' : `${balao.linhas.length} batches acompanhados`}</h2>
        <ul>
          {balao.linhas.map((l) => (
            <li key={l.batch} className={cl({ fim: l.fim })}>
              <b className="nome">{l.batch}</b>
              <span>{l.texto}</span>
            </li>
          ))}
        </ul>
        <p className="rodape">Próximo aviso em 5 min · desmarque o card na tela Batchs para parar</p>
        <div className="botoes">
          <button type="button" className="btn-pri" onClick={() => setBalao(null)}>
            Entendi
          </button>
        </div>
      </div>
    </div>
  )
}
