// Abas "Pick cart" e "Multinível": tarefas de picking In Progress e Ready For Assignment com pick cart.
// Cards pequenos por andar e uma tabela com uma linha por tarefa (andar, tarefa, status, current user,
// pick cart, andares, tempo) e os totes dois por linha (slot | tote; no Multinível, também o andar da
// coleta). Multinível = só as tarefas com endereços em mais de um andar. Com byorder/persona: só os
// carrinhos desse tipo, com o aviso de carrinho montado abaixo do andar onde devia começar.
// Foto do coletor (chave pick_cart).
import { useState } from 'react'
import { termos, bateAlgum } from '../lib/termos.js'
import { usePainel, ANDARES, fmt, classeStatus } from '../lib/painel.js'
import { useAgora, tempoDesde } from '../lib/tempo.js'
import { avisoByorder } from '../lib/manhattan.js'
import { acompanhados, alternarTarefa } from '../lib/carrinhoAcompanhado.js'
import { useReativo } from '../lib/reativo.js'
import { herda, cl } from '../lib/escopo.js'
import './PickCart.escopo.css'

const STATUS = ['Ready For Assignment', 'In Progress']
const CURTO = { 'Ready For Assignment': 'Ready', 'In Progress': 'In Progress' }
const SLOTS_CARRINHO = 6
function tipoDe(t) {
  const l = t.totes || []
  const caixa = l.some((c) => c.olpn && c.olpn !== c.tote)
  const tote = l.some((c) => !c.olpn || c.olpn === c.tote)
  return caixa && tote ? 'Misto' : caixa ? 'B2B' : tote ? 'B2C' : ''
}
const ordem = (a) => (ANDARES.indexOf(a) < 0 ? 99 : ANDARES.indexOf(a))
const hhmm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
// Slots do carrinho em dois dígitos (01…06). Tote com slot repetido, sem slot ou fora de 1–60 entra
// depois do último: 07, 08… (manh = o slot que veio do banco), igual ao Resource batch.
function ordemSlots(totes) {
  const num = (s) => (/^\d+$/.test(String(s || '').trim()) ? Number(String(s).trim()) : 0)
  const usados = new Set()
  const certos = []
  const extras = []
  for (const c of totes) {
    const n = num(c.slot)
    if (n >= 1 && n <= 60 && !usados.has(n)) {
      usados.add(n)
      certos.push({ n, c })
    } else extras.push(c)
  }
  certos.sort((a, b) => a.n - b.n)
  let prox = Math.max(SLOTS_CARRINHO, ...certos.map((x) => x.n)) + 1
  const dois = (n) => String(n).padStart(2, '0')
  return [...certos.map(({ n, c }) => ({ slot: dois(n), c, manh: '' })), ...extras.map((c) => ({ slot: dois(prox++), c, manh: String(c.slot || '').trim() || 'sem slot' }))]
}
// Planned container fora do padrão: tote = T/P + 8 ou 9 dígitos; caixa = Cross Reference C + dígitos.
function foraDoPadrao(c) {
  const v = String(c.tote || '').trim().toUpperCase()
  if (/^[TP]\d{8,10}$/.test(v)) return ''
  if (/^TB/.test(v)) return ''
  if (c.olpn && c.olpn !== c.tote && /^[A-Z]\d{10,18}$/.test(v)) return ''
  if (/^\d{18,22}$/.test(v)) return 'oLPN sem Cross Reference'
  return 'Planned container fora do padrão (tote é T/P + 8 ou 9 dígitos ou TB*; caixa é o Cross Reference do oLPN)'
}
const coleta = (c) => (c.coletado ? 'coletado' : (c.andares || []).join(' · ') || '—')

export default function PickCart(props) {
  const { multinivel = false, byorder = false, persona = false } = props
  const comColeta = multinivel || byorder || persona
  const comAviso = byorder || persona
  const comAcomp = !multinivel && !byorder && !persona
  useReativo(acompanhados)
  const { dados, erro, carregando, lido } = usePainel('pick_cart')
  const agora = useAgora()
  const [andar, setAndar] = useState('')
  const [status, setStatus] = useState('')
  const [tipo, setTipo] = useState(() => {
    try {
      return localStorage.getItem('t3_pickcart_tipo') || ''
    } catch {
      return ''
    }
  })
  const escolherTipo = (v) => {
    setTipo(v)
    try {
      localStorage.setItem('t3_pickcart_tipo', v)
    } catch {}
  }
  const [busca, setBusca] = useState('')
  const termo = termos(busca)
  const bate = (v) => bateAlgum(v, termo)
  const acha = (t) => !termo.length || bate(t.carrinho) || bate(t.tarefa) || (t.totes || []).some((c) => bate(c.tote) || bate(c.olpn))
  function tempo(t) {
    const desde = t.tempo && t.tempo.desde
    if (!desde) return null
    const i = tempoDesde(desde, agora)
    return { desde, texto: i ? i.texto : '—', cor: i ? i.cor : '', hora: hhmm(desde), titulo: [t.tempo.legenda, t.tempo.titulo].filter(Boolean).join(' · ') }
  }

  const base = ((dados && dados.lista) || [])
    .filter((t) => (!multinivel || t.multinivel) && (!byorder || t.byorder) && (!persona || t.persona))
    .sort((a, b) => ordem(a.andar) - ordem(b.andar))
  const andares = [...ANDARES]
  for (const t of base) if (t.andar && !andares.includes(t.andar)) andares.push(t.andar)
  const cards = andares
    .map((a) => {
      const doAndar = base.filter((t) => t.andar === a)
      const velho = doAndar
        .map((t) => ({ t, x: tempo(t) }))
        .filter((v) => v.x)
        .sort((p, q) => (p.x.desde < q.x.desde ? -1 : 1))[0]
      return {
        andar: a,
        tarefas: doAndar.length,
        totes: doAndar.reduce((s, t) => s + (t.totes || []).length, 0),
        status: STATUS.map((s) => [s, doAndar.filter((t) => t.status === s).length]),
        antigo: velho || null,
        errados: comAviso ? doAndar.filter((t) => avisoByorder(t)).length : 0,
      }
    })
    .filter((c) => c.tarefas)
  const tarefas = base
    .filter((t) => (!andar || t.andar === andar) && (!status || t.status === status) && (!comAcomp || !tipo || tipoDe(t) === tipo) && acha(t))
    .map((t) => ({ t, totes: ordemSlots(t.totes || []), tempo: tempo(t), aviso: comAviso ? avisoByorder(t) : null }))
  const nTarefas = tarefas.length
  const contaTipo = { B2B: 0, B2C: 0, Misto: 0 }
  for (const t of base) if (tipoDe(t) in contaTipo) contaTipo[tipoDe(t)]++
  const nTotes = tarefas.reduce((s, x) => s + x.totes.length, 0)
  const comEstranho = tarefas.filter((x) => x.totes.some((l) => foraDoPadrao(l.c)))
  const acomp = acompanhados.value

  return (
    <div {...herda(props)} className="pc">
      {erro ? <p className="erro">⚠ {erro}</p> : !dados && carregando ? <p className="vazio">Carregando…</p> : !dados && <p className="vazio">Ainda não chegou nada do coletor.</p>}
      {dados && (
        <>
          <div className="filtros">
            {comAcomp && (
              <div className="seg" role="group" aria-label="Tipo">
                <button type="button" className={cl({ on: !tipo })} onClick={() => escolherTipo('')}>
                  Todos
                </button>
                <button type="button" className={cl({ on: tipo === 'B2B' })} title="Carrinhos com caixas (Cross Reference do oLPN)" onClick={() => escolherTipo('B2B')}>
                  B2B <small>{contaTipo.B2B}</small>
                </button>
                <button type="button" className={cl({ on: tipo === 'B2C' })} title="Carrinhos com totes" onClick={() => escolherTipo('B2C')}>
                  B2C <small>{contaTipo.B2C}</small>
                </button>
                {(contaTipo.Misto > 0 || tipo === 'Misto') && (
                  <button type="button" className={cl({ on: tipo === 'Misto' })} title="Caixa e tote no mesmo carrinho" onClick={() => escolherTipo('Misto')}>
                    Misto <small>{contaTipo.Misto}</small>
                  </button>
                )}
              </div>
            )}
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
                      <span className="ca-pc">
                        {fmt(c.totes)} tote{c.totes === 1 ? '' : 's'}
                      </span>
                    </span>
                    {c.antigo && (
                      <span className="ca-antigo" title={`Mais antiga do ${c.andar}: ${c.antigo.t.tarefa}, há ${c.antigo.x.texto}`}>
                        mais antiga <span className={cl('hora', c.antigo.x.cor)}>{c.antigo.x.texto}</span>
                        {c.antigo.t.carrinho && ` · ${c.antigo.t.carrinho}`}
                      </span>
                    )}
                    {c.errados > 0 && (
                      <span className="ca-errado">
                        ⚠ {c.errados} montado{c.errados === 1 ? '' : 's'} abaixo do andar de início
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
              <p className="vazio">
                Nenhuma tarefa{multinivel ? ' multinível' : ''}
                {byorder ? ' de BY ORDER' : ''}
                {persona ? ' de Persona' : ''} com pick cart em aberto.
              </p>
            )}
            <input
              value={busca}
              onChange={(e) => setBusca(e.target.value)}
              type="search"
              className="busca"
              placeholder="Buscar pick cart, tote ou cross reference (vários: espaço ou vírgula)"
              aria-label="Buscar por pick cart number, planned tote ou cross reference"
            />
          </div>

          {cards.length > 0 && (
            <div className="panel">
              <div className="panel-head">
                <h3>
                  {nTarefas} tarefa{nTarefas === 1 ? '' : 's'} · {fmt(nTotes)} tote{nTotes === 1 ? '' : 's'}
                </h3>
                <span className="hint">
                  {andar || 'todos os andares'} · {status || 'todos os status'}
                </span>
                {comEstranho.length > 0 && (
                  <span className="aviso-estranho" title={comEstranho.map((x) => x.t.carrinho || x.t.tarefa).join(', ')}>
                    ⚠ {comEstranho.length} carrinho{comEstranho.length === 1 ? '' : 's'} com planned container fora do padrão:{' '}
                    {comEstranho
                      .slice(0, 5)
                      .map((x) => x.t.carrinho || x.t.tarefa)
                      .join(', ')}
                    {comEstranho.length > 5 ? '…' : ''}
                  </span>
                )}
              </div>
              {tarefas.length ? (
                <div className="scroll-x">
                  <table className="tbl cartoes">
                    <thead>
                      <tr>
                        {comAcomp && (
                          <th className="col-acomp" title="Marque para acompanhar o pick cart: aviso a cada 5 min com o que falta">
                            Acomp.
                          </th>
                        )}
                        <th>Andar</th>
                        <th>Tarefa</th>
                        <th>Status</th>
                        <th>Current user</th>
                        <th title="Quem criou a PICK* (montou o carrinho)">Montou</th>
                        <th>Pick cart</th>
                        <th>Andares</th>
                        <th title="Dois totes por linha, na ordem do slot">Slot · planned container{comColeta ? ' · coleta' : ''}</th>
                        <th title="PICK: desde a última atualização da tarefa; as outras: desde a criação da oLPN mais velha">Tempo</th>
                      </tr>
                    </thead>
                    <tbody>
                      {tarefas.map((x) => (
                        <tr key={x.t.tarefa} className={cl('tarefa', { errado: x.aviso, seguido: comAcomp && acomp.includes(x.t.tarefa) })}>
                          {comAcomp && (
                            <td className="col-acomp">
                              <input
                                type="checkbox"
                                checked={acomp.includes(x.t.tarefa)}
                                aria-label={'Acompanhar o pick cart ' + (x.t.carrinho || x.t.tarefa)}
                                title={acomp.includes(x.t.tarefa) ? 'Acompanhando: aviso a cada 5 min' : 'Acompanhar este pick cart'}
                                onChange={() => alternarTarefa(x.t.tarefa)}
                              />
                            </td>
                          )}
                          <td className="andar">
                            {x.t.andar || '—'}
                            {x.aviso && (
                              <small className="aviso-andar" title={`Montado no ${x.aviso.montado}, mas tem coleta no ${x.aviso.comeca}: começa de cima (M3, M2, M1, MT)`}>
                                ⚠ começar no {x.aviso.comeca}
                              </small>
                            )}
                          </td>
                          <td>
                            <span className="mono forte">{x.t.tarefa}</span>
                            {(x.t.transacao || x.t.origem) && <small className="sub">{[x.t.transacao, x.t.origem].filter(Boolean).join(' · ')}</small>}
                          </td>
                          <td>
                            <span className={cl('st', classeStatus(x.t.status))}>{CURTO[x.t.status] || x.t.status}</span>
                          </td>
                          <td>{x.t.usuario || '—'}</td>
                          <td>{x.t.montou || '—'}</td>
                          <td>{x.t.carrinho ? <span className="cart">{x.t.carrinho}</span> : <span className="hint">—</span>}</td>
                          <td>
                            {(x.t.andares || []).map((a) => (
                              <span key={a} className="chip">
                                {a}
                              </span>
                            ))}
                            {!(x.t.andares || []).length && <span className="hint">—</span>}
                          </td>
                          <td className="largo">
                            {x.totes.length ? (
                              <div className={cl('totes', { ml: comColeta })}>
                                {x.totes.map((l, k) => {
                                  const estranho = foraDoPadrao(l.c)
                                  return (
                                    <span key={k} className="par">
                                      <span className={cl('slot mono', { extra: l.manh })} title={l.manh ? `No banco: slot ${l.manh} (repetido ou fora do carrinho)` : ''}>
                                        {l.slot}
                                      </span>
                                      <span
                                        className={cl('tote mono', { xref: l.c.olpn, coletado: l.c.coletado, achado: bate(l.c.tote) || bate(l.c.olpn), estranho })}
                                        title={[estranho ? '⚠ ' + estranho : '', l.c.olpn && l.c.olpn !== l.c.tote ? 'Cross Reference do oLPN ' + l.c.olpn : '', l.c.coletado ? 'já coletado' : '']
                                          .filter(Boolean)
                                          .join(' · ')}
                                      >
                                        {estranho && '⚠ '}
                                        {l.c.tote}
                                      </span>
                                      {comColeta && <span className={cl('coleta', { feito: l.c.coletado })}>{coleta(l.c)}</span>}
                                    </span>
                                  )
                                })}
                              </div>
                            ) : (
                              <span className="hint">sem tote</span>
                            )}
                          </td>
                          <td>
                            {x.tempo ? (
                              <span className={cl('hora', x.tempo.cor)} title={x.tempo.titulo}>
                                {x.tempo.texto}
                              </span>
                            ) : (
                              <span className="hint">—</span>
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
