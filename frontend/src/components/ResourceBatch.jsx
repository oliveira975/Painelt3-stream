// Aba "Resource batch": tarefas Ready For Assignment, Assigned e In Progress com alguma linha num resource
// batch. Cards pequenos por andar e uma tabela com uma linha por tarefa (andar, tarefa, status, current
// user, pick cart) e os totes dois por linha: slot, planned container e o horário em que o batch do tote
// foi criado. Foto do coletor (chave resource_batch).
import { Fragment, useState } from 'react'
import { termos, bateAlgum } from '../lib/termos.js'
import { useAgora, tempoDesde } from '../lib/tempo.js'
import { usePainel } from '../lib/painel.js'
import { liberadaDepois } from '../lib/batches.js'
import { herda, cl } from '../lib/escopo.js'
import './ResourceBatch.escopo.css'

const ANDARES = ['MT', 'M1', 'M2', 'M3']
const STATUS = ['Ready For Assignment', 'Assigned', 'In Progress']
const CURTO = { 'Ready For Assignment': 'Ready', Assigned: 'Assigned', 'In Progress': 'In Progress' }
const fmt = (n) => (n == null || isNaN(n) ? '—' : Math.round(n).toLocaleString('pt-BR'))
const ordem = (a) => (ANDARES.indexOf(a) < 0 ? 99 : ANDARES.indexOf(a))
const hhmm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
const dia = (iso) => new Date(iso).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit' })
const classeStatus = (s) => ({ 'Ready For Assignment': 'ready', Assigned: 'assigned', 'In Progress': 'progress' })[s] || ''
const desdeMaisAntigo = (t) =>
  Object.values(t.batch_tempo || {})
    .map((x) => x && x.desde)
    .filter(Boolean)
    .sort()[0] || null
const SLOTS_CARRINHO = 6
function ordemSlots(conts, slots) {
  const num = (s) => (/^\d+$/.test(String(s || '').trim()) ? Number(String(s).trim()) : 0)
  const usados = new Set()
  const certos = []
  const extras = []
  for (const c of conts) {
    const n = num(slots[c])
    if (n >= 1 && n <= 60 && !usados.has(n)) {
      usados.add(n)
      certos.push({ n, c })
    } else extras.push(c)
  }
  certos.sort((a, b) => a.n - b.n)
  let prox = Math.max(SLOTS_CARRINHO, ...certos.map((x) => x.n)) + 1
  const dois = (n) => String(n).padStart(2, '0')
  return [...certos.map(({ n, c }) => ({ slot: dois(n), c, manh: '' })), ...extras.map((c) => ({ slot: dois(prox++), c, manh: String(slots[c] || '').trim() || 'sem slot' }))]
}

export default function ResourceBatch(props) {
  const { dados, erro, carregando, lido } = usePainel('resource_batch')
  const pc = usePainel('pick_cart')
  const [andar, setAndar] = useState('')
  const [status, setStatus] = useState('')
  const [busca, setBusca] = useState('')
  const termo = termos(busca)
  const agora = useAgora()

  const coletaPorTarefa = {}
  for (const t of (pc.dados && pc.dados.lista) || []) {
    const porTote = {}
    for (const c of t.totes || []) {
      porTote[c.tote] = c
      if (c.olpn) porTote[c.olpn] = c
    }
    coletaPorTarefa[t.tarefa] = porTote
  }
  const idadeDe = (desde) => {
    const i = tempoDesde(desde, agora)
    return { hora: hhmm(desde), dia: dia(desde), idade: i ? i.texto : '—', cor: i ? i.cor : '' }
  }
  function criacao(t, batch) {
    const bt = t.batch_tempo || {}
    let desde = batch && bt[batch] && bt[batch].desde
    if (!desde)
      desde = Object.values(bt)
        .map((x) => x && x.desde)
        .filter(Boolean)
        .sort()[0]
    if (!desde) return null
    const idade = tempoDesde(desde, agora)
    return { hora: hhmm(desde), titulo: `Batch ${batch || ''} criado ${dia(desde)} ${hhmm(desde)} · há ${idade ? idade.texto : '—'}`.replace('  ', ' '), cor: idade ? idade.cor : '' }
  }
  const andaresDados = [...((dados && dados.andares) || [])].sort((x, y) => ordem(x.andar) - ordem(y.andar))
  const antigos = andaresDados.flatMap((a) => (a.lista || []).map((t) => ({ andar: a.andar, t, desde: desdeMaisAntigo(t) })).filter((x) => x.desde))
  const antigoPorAndar = {}
  for (const x of antigos) if (!antigoPorAndar[x.andar] || x.desde < antigoPorAndar[x.andar].desde) antigoPorAndar[x.andar] = x
  for (const k of Object.keys(antigoPorAndar)) antigoPorAndar[k] = { ...antigoPorAndar[k], ...idadeDe(antigoPorAndar[k].desde) }
  const oMaisAntigo = (l) => {
    const x = [...l].sort((a, b) => (a.desde < b.desde ? -1 : 1))[0]
    return x ? { ...x, ...idadeDe(x.desde) } : null
  }
  const avisosCarrinho = [
    { tit: 'Carrinho Ready com o batch mais antigo', x: oMaisAntigo(antigos.filter((x) => x.t.status === 'Ready For Assignment')), vazio: 'Nenhuma tarefa Ready com batch agora.' },
    { tit: 'Carrinho em progresso com o batch mais antigo', x: oMaisAntigo(antigos.filter((x) => x.t.status === 'In Progress')), vazio: 'Nenhuma tarefa In Progress com batch agora.' },
  ]
  const andaresPorIdade = Object.values(antigoPorAndar).sort((a, b) => (a.desde < b.desde ? -1 : 1))
  const cards = andaresDados.map((a) => ({
    andar: a.andar,
    tarefas: a.tarefas,
    pecas: a.pecas_batch,
    status: STATUS.map((s) => [s, (a.por_status && a.por_status[s]) || 0]),
    antigo: antigoPorAndar[a.andar] || null,
  }))
  const tarefas = andaresDados
    .filter((a) => !andar || a.andar === andar)
    .flatMap((a) =>
      (a.lista || [])
        .filter((t) => !status || t.status === status)
        .filter((t) => {
          if (!termo.length) return true
          const bate = (v) => bateAlgum(v, termo)
          const col = coletaPorTarefa[t.tarefa] || {}
          return bate(t.carrinho) || bate(t.tarefa) || Object.keys(t.batch_tempo || {}).some(bate) || (t.containers || []).some((c) => bate(c) || bate(col[c] && col[c].olpn))
        })
        .map((t) => {
          const totes = ordemSlots(t.containers || [], t.slots || {}).map(({ slot, c, manh }) => {
            const b = (t.tote_batch || {})[c] || null
            const col = (coletaPorTarefa[t.tarefa] || {})[c] || null
            const outros = col && !col.coletado ? (col.andares || []).filter((x) => x !== a.andar) : []
            return { slot, c, manh, batch: b, criado: criacao(t, b), col, outros }
          })
          const ids = new Set([...Object.keys(t.batch_tempo || {}), ...Object.values(t.tote_batch || {}).filter(Boolean)])
          const batches = [...ids]
            .map((b) => ({ b, criado: criacao(t, b), desde: (t.batch_tempo || {})[b] && t.batch_tempo[b].desde }))
            .sort((x, y) => String(x.desde || '9').localeCompare(String(y.desde || '9')) || x.b.localeCompare(y.b))
          return {
            andar: a.andar,
            t,
            batches,
            depois: batches.map((b) => ({ b: b.b, ...liberadaDepois(t, b.b) })).filter((d) => d.curto),
            linhas: totes.length ? totes : [{ slot: '', c: '', batch: null, criado: criacao(t, null), outros: [] }],
          }
        }),
    )
  const nTarefas = tarefas.length
  const nTotes = tarefas.reduce((s, x) => s + x.linhas.filter((l) => l.c).length, 0)

  return (
    <div {...herda(props)} className="rb">
      {erro ? <p className="erro">⚠ {erro}</p> : !dados && carregando ? <p className="vazio">Carregando…</p> : !dados && <p className="vazio">Ainda não chegou nada do coletor.</p>}
      {dados && (
        <>
          <div className="filtros">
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
            <div className="seg" role="group" aria-label="Status">
              <button type="button" className={cl({ on: !status })} onClick={() => setStatus('')}>
                Todos
              </button>
              {STATUS.map((s) => (
                <button key={s} type="button" className={cl({ on: status === s })} onClick={() => setStatus(s)}>
                  {CURTO[s]}
                </button>
              ))}
            </div>
            <span className="hint">Banco lido às {lido} · atualiza a cada 1 min</span>
          </div>

          {antigos.length > 0 && (
            <div className="avisos-antigo">
              <div className={cl('aviso-antigo', andaresPorIdade[0].cor)} role="status">
                <div className="aa-linha">
                  <span className="aa-tit">Andar com os batches mais antigos</span>
                </div>
                <div className="aa-linha">
                  <b className="aa-grande">{andaresPorIdade[0].andar}</b>
                  <span>
                    mais antigo <span className={cl('hora', andaresPorIdade[0].cor)}>{andaresPorIdade[0].hora}</span>
                  </span>
                  <span className="aa-idade">há {andaresPorIdade[0].idade}</span>
                </div>
                {andaresPorIdade.length > 1 && (
                  <div className="aa-linha aa-andares">
                    <small>Depois:</small>
                    {andaresPorIdade.slice(1).map((x, k) => (
                      <span key={x.andar} className="aa-andar">
                        <b>
                          {k + 2}º {x.andar}
                        </b>{' '}
                        <span className={cl('hora', x.cor)}>{x.hora}</span>
                      </span>
                    ))}
                  </div>
                )}
              </div>
              {avisosCarrinho.map((a) => (
                <div key={a.tit} className={cl('aviso-antigo', a.x ? a.x.cor : '')} role="status">
                  <div className="aa-linha">
                    <span className="aa-tit">{a.tit}</span>
                    {a.x && (
                      <>
                        <span className={cl('hora', a.x.cor)} title={`Criado ${a.x.dia} ${a.x.hora}`}>
                          {a.x.hora}
                        </span>
                        <span className="aa-idade">há {a.x.idade}</span>
                      </>
                    )}
                  </div>
                  {a.x ? (
                    <div className="aa-linha aa-dados">
                      <span>
                        <small>Carrinho</small>
                        {a.x.t.carrinho ? <span className="cart">{a.x.t.carrinho}</span> : <b>sem carrinho</b>}
                      </span>
                      <span>
                        <small>Andar</small>
                        <b>{a.x.andar}</b>
                      </span>
                      <span>
                        <small>Status</small>
                        <b>{CURTO[a.x.t.status] || a.x.t.status || '—'}</b>
                      </span>
                      <span>
                        <small>Current user</small>
                        <b>{a.x.t.usuario || '—'}</b>
                      </span>
                      <span>
                        <small>Tarefa</small>
                        <b className="mono">{a.x.t.tarefa}</b>
                      </span>
                    </div>
                  ) : (
                    <p className="aa-vazio">{a.vazio}</p>
                  )}
                </div>
              ))}
            </div>
          )}

          <div className="cards-linha">
            {cards.length ? (
              <div className="cards">
                {cards.map((c) => (
                  <button key={c.andar} type="button" className={cl('card-andar', { on: andar === c.andar })} aria-pressed={andar === c.andar} onClick={() => setAndar(andar === c.andar ? '' : c.andar)}>
                    <span className="ca-topo">
                      <b>{c.andar}</b>
                      <span className="ca-n">
                        {c.tarefas}
                        <small> tarefa{c.tarefas === 1 ? '' : 's'}</small>
                      </span>
                      <span className="ca-pc">{fmt(c.pecas)} pç</span>
                    </span>
                    {c.antigo && (
                      <span className="ca-antigo" title={`Batch mais antigo do ${c.andar}: criado ${c.antigo.dia} ${c.antigo.hora}, há ${c.antigo.idade} (${c.antigo.t.tarefa})`}>
                        mais antigo <span className={cl('hora', c.antigo.cor)}>{c.antigo.hora}</span>
                        {c.antigo.t.carrinho && ` · ${c.antigo.t.carrinho}`}
                      </span>
                    )}
                    <span className="ca-st">
                      {c.status.map(([s, n]) => (
                        <span key={s} className={cl(classeStatus(s), { zero: !n })} title={s}>
                          <i></i>
                          {CURTO[s]} <b>{n}</b>
                        </span>
                      ))}
                    </span>
                  </button>
                ))}
              </div>
            ) : (
              <p className="vazio">Nenhuma tarefa com resource batch em aberto.</p>
            )}
            <input
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              type="search"
              className="busca"
              placeholder="Buscar pick cart, tote, cross reference ou batch (vários: espaço ou vírgula)"
              aria-label="Buscar por pick cart number, planned tote, cross reference ou resource batch"
            />
          </div>

          {cards.length > 0 && (
            <div className="panel">
              <div className="panel-head">
                <h3>
                  {nTarefas} tarefa{nTarefas === 1 ? '' : 's'} · {nTotes} tote{nTotes === 1 ? '' : 's'}
                </h3>
                <span className="hint">
                  {andar || 'todos os andares'} · {status || 'todos os status'}
                </span>
              </div>
              {tarefas.length ? (
                <div className="scroll-x">
                  <table className="tbl cartoes">
                    <thead>
                      <tr>
                        <th>Andar</th>
                        <th>Tarefa</th>
                        <th>Status</th>
                        <th>Current user</th>
                        <th>Pick cart</th>
                        <th title="Resource batches da tarefa, dois por linha, do mais antigo pro mais novo, com o horário de criação">Resource batch</th>
                        <th title="Dois totes por linha, na ordem do slot. Ao lado de cada tote: horário em que o resource batch dele foi criado (cor pela idade: verde até 5h, amarelo até 8h, vermelho acima)">
                          Slot · planned container · batch criado
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {tarefas.map((x) => (
                        <tr key={x.t.tarefa} className="tarefa">
                          <td className="andar">{x.andar}</td>
                          <td className="mono forte">
                            {x.t.tarefa}
                            {x.depois.map((d) => (
                              <span key={d.b} className="nova" title={d.titulo}>
                                nova {d.curto}
                              </span>
                            ))}
                          </td>
                          <td>
                            <span className={cl('st', classeStatus(x.t.status))}>{CURTO[x.t.status] || x.t.status}</span>
                          </td>
                          <td>{x.t.usuario || '—'}</td>
                          <td>{x.t.carrinho ? <span className="cart">{x.t.carrinho}</span> : <span className="hint">—</span>}</td>
                          <td className="largo">
                            {x.batches.length ? (
                              <div className="batches">
                                {x.batches.map((b) => (
                                  <Fragment key={b.b}>
                                    <span className={cl('batch mono', { achado: bateAlgum(b.b, termo) })}>{b.b}</span>
                                    {b.criado ? (
                                      <span className={cl('hora', b.criado.cor)} title={b.criado.titulo}>
                                        {b.criado.hora}
                                      </span>
                                    ) : (
                                      <span className="hint">—</span>
                                    )}
                                  </Fragment>
                                ))}
                              </div>
                            ) : (
                              <span className="hint">—</span>
                            )}
                          </td>
                          <td className="largo">
                            {x.linhas[0].c ? (
                              <div className="totes">
                                {x.linhas.map((l, k) => (
                                  <Fragment key={k}>
                                    <span className={cl('slot mono', { extra: l.manh })} title={l.manh ? `No banco: slot ${l.manh} (repetido ou fora do carrinho)` : ''}>
                                      {l.slot}
                                    </span>
                                    <span className={cl('tote mono', { coletado: l.col && l.col.coletado })} title={l.col && l.col.coletado ? 'Tote terminado' : ''}>
                                      {l.c}
                                    </span>
                                    {l.criado ? (
                                      <span className={cl('hora', l.criado.cor)} title={l.criado.titulo}>
                                        {l.criado.hora}
                                      </span>
                                    ) : (
                                      <span className="hint">—</span>
                                    )}
                                    <span
                                      className={cl('coleta', { feito: l.col && l.col.coletado, outro: l.outros.length })}
                                      title={l.outros.length ? 'Ainda coleta em outro andar: ' + l.outros.join(', ') : ''}
                                    >
                                      {!l.col ? '' : l.col.coletado ? 'terminado' : (l.col.andares || []).join(' · ') || '—'}
                                    </span>
                                  </Fragment>
                                ))}
                              </div>
                            ) : (
                              <span className="sem-tote">
                                <span className="hint">sem tote</span>
                                {x.linhas[0].criado && (
                                  <span className={cl('hora', x.linhas[0].criado.cor)} title={x.linhas[0].criado.titulo}>
                                    {x.linhas[0].criado.hora}
                                  </span>
                                )}
                              </span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="vazio-p">Nenhuma tarefa com esse filtro.</p>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}
