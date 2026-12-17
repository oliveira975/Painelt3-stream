// Tela WRPICK Ready (grupo Putwall): as WRPICK* com batch que estão em Ready e o ciclo de cada uma
// (Ready -> Held -> Ready). WRPICK em Ready há PARADA_MIN min ou mais sem trocar de status = parada:
// vai marcada pra tela Batchs. Dados: fotos resource_batch e para_montar_held (lista "wrpick");
// o histórico fica neste navegador (batches.js, registrarCiclo).
import { useEffect, useState } from 'react'
import { usePainel, ANDARES } from '../lib/painel.js'
import { useAgora } from '../lib/tempo.js'
import { termos, bateAlgum } from '../lib/termos.js'
import { wrCiclo, registrarCiclo, PARADA_MIN } from '../lib/batches.js'
import { useReativo } from '../lib/reativo.js'
import { herda, cl } from '../lib/escopo.js'
import './WrReady.escopo.css'

const dur = (m) => (m >= 60 ? `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}` : `${m} min`)
const hhmm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
const CLASSE = { Ready: 'ready', Held: 'held', Assigned: 'assigned', 'In Progress': 'progress', Saiu: 'saiu' }
const TITULO = { Saiu: 'Saiu da lista: virou carrinho (PICK) ou fechou' }

export default function WrReady(props) {
  const rb = usePainel('resource_batch')
  const held = usePainel('para_montar_held')
  useReativo(wrCiclo)
  useEffect(() => {
    registrarCiclo(rb.dados, held.dados)
  }, [rb.dados, held.dados])
  const semHeld = held.dados && !Array.isArray(held.dados.wrpick)
  const agora = useAgora()
  const min = (iso) => Math.max(0, Math.floor((agora - Date.parse(iso)) / 60000))

  const [filtro, setFiltro] = useState('ready') // ready | paradas | held | voltaram | todas
  const [andar, setAndar] = useState('')
  const [busca, setBusca] = useState('')
  const termo = termos(busca)

  const todas = Object.entries(wrCiclo.value || {}).map(([tarefa, r]) => {
    const m = min(r.desde)
    return { tarefa, ...r, min: m, parada: r.status === 'Ready' && m >= PARADA_MIN }
  })
  const conta = {
    ready: todas.filter((x) => x.status === 'Ready').length,
    paradas: todas.filter((x) => x.parada).length,
    held: todas.filter((x) => x.status === 'Held').length,
    voltaram: todas.filter((x) => x.status === 'Ready' && x.voltas > 0).length,
    todas: todas.length,
  }
  const lista = todas
    .filter((x) => {
      if (filtro === 'ready' && x.status !== 'Ready') return false
      if (filtro === 'paradas' && !x.parada) return false
      if (filtro === 'held' && x.status !== 'Held') return false
      if (filtro === 'voltaram' && !(x.status === 'Ready' && x.voltas > 0)) return false
      if (andar && x.andar !== andar) return false
      if (termo.length && !bateAlgum(x.tarefa, termo) && !(x.batches || []).some((b) => bateAlgum(b, termo))) return false
      return true
    })
    // Paradas primeiro, depois as há mais tempo no status
    .sort((p, q) => q.parada - p.parada || q.min - p.min || p.tarefa.localeCompare(q.tarefa))

  const F = [
    ['ready', 'Em Ready'],
    ['paradas', 'Paradas'],
    ['held', 'Em Held'],
    ['voltaram', 'Voltaram p/ Ready'],
    ['todas', 'Todas'],
  ]
  return (
    <div {...herda(props)} className="wrr">
      {rb.erro ? (
        <p className="erro">⚠ {rb.erro}</p>
      ) : !rb.dados ? (
        <p className="hint">{rb.carregando ? 'Carregando…' : 'Ainda não chegou nada do coletor.'}</p>
      ) : (
        <>
          <div className="filtros">
            <div className="seg" role="group" aria-label="Situação">
              {F.map(([id, nome]) => (
                <button key={id} type="button" className={cl({ on: filtro === id })} onClick={() => setFiltro(id)}>
                  {nome} {conta[id]}
                </button>
              ))}
            </div>
            <div className="seg" role="group" aria-label="Andar">
              <button type="button" className={cl({ on: !andar })} onClick={() => setAndar('')}>
                Todos
              </button>
              {ANDARES.map((a) => (
                <button key={a} type="button" className={cl({ on: andar === a })} onClick={() => setAndar(a)}>
                  {a}
                </button>
              ))}
            </div>
            <input value={busca} onChange={(e) => setBusca(e.target.value)} type="search" className="busca" placeholder="Buscar WRPICK ou batch" aria-label="Buscar WRPICK ou batch" />
          </div>
          <p className="hint">
            Banco lido às {rb.lido || '—'} · atualiza a cada 1 min · parada = em Ready há {PARADA_MIN} min ou mais sem mudar de status (aparece marcada na tela Batchs) · o histórico é deste
            navegador, desde que o site está aberto
          </p>
          {semHeld && <p className="aviso">⚠ A lista das WRPICK em Held não veio: uma WRPICK que some aparece como "Saiu" (Held ou carrinho) e, se voltar pra Ready, conta como volta.</p>}

          {lista.length ? (
            <div className="tabela-wrap">
              <table className="tab">
                <thead>
                  <tr>
                    <th>Tarefa</th>
                    <th>Tipo</th>
                    <th>Andar</th>
                    <th>Batch</th>
                    <th>Status agora</th>
                    <th>Ciclo</th>
                  </tr>
                </thead>
                <tbody>
                  {lista.map((x) => (
                    <tr key={x.tarefa} className={cl({ parada: x.parada })}>
                      <td className="mono">
                        <b>{x.tarefa}</b>
                      </td>
                      <td>{x.tipo && <span className={cl('tp', x.tipo === 'PP' ? 'pp' : 'b2c')}>{x.tipo}</span>}</td>
                      <td>
                        <b>{x.andar || '—'}</b>
                      </td>
                      <td className="mono batches">{(x.batches || []).join(', ') || '—'}</td>
                      <td>
                        <span className={cl('st', CLASSE[x.status])} title={TITULO[x.status] || ''}>
                          {x.status}
                        </span>
                        <small className="ha">há {dur(x.min)}</small>
                      </td>
                      <td className="ciclo">
                        {(x.hist || []).map((h, i) => (
                          <span key={i} style={{ display: 'contents' }}>
                            {i > 0 && <span className="seta">→</span>}
                            <span className={cl('passo', CLASSE[h.s])}>
                              {h.s} <small>{hhmm(h.em)}</small>
                            </span>
                          </span>
                        ))}
                        {x.voltas > 0 && <small className="voltas">{x.voltas}× voltou pra Ready</small>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="hint">Nenhuma WRPICK com esse filtro.</p>
          )}
        </>
      )}
    </div>
  )
}
