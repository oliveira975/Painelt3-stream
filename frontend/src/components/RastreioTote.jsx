// Rastreio de tote, em duas partes:
//  - Totes de batch → putwall: os totes T* das tarefas com resource batch, acompanhados pelo coletor até
//    chegar no putwall (foto "totes_batch", a cada 1 min).
//  - Tote avulso: bipa ou cola os totes; a API busca no Activity Tracking (Container ID) e nas tarefas
//    OBPW* (target FLW*) se chegaram no putwall. A lista fica salva neste navegador.
import { Fragment, useEffect, useRef, useState } from 'react'
import { termos, bateAlgum } from '../lib/termos.js'
import { usePainel, fmt } from '../lib/painel.js'
import { pedirBusca } from '../lib/busca.js'
import { useUltimo } from '../lib/ganchos.js'
import { herda, cl } from '../lib/escopo.js'
import './RastreioTote.escopo.css'

const tz = { timeZone: 'America/Sao_Paulo' }
const dt = (iso) => new Date(iso + (iso.length === 19 ? '-03:00' : ''))
const hm = (iso) => (iso ? dt(iso).toLocaleTimeString('pt-BR', { ...tz, hour: '2-digit', minute: '2-digit' }) : '')
const dm = (iso) => (iso ? dt(iso).toLocaleDateString('pt-BR', { ...tz, day: '2-digit', month: '2-digit' }) : '')
const hojeDm = () => new Date().toLocaleDateString('pt-BR', { ...tz, day: '2-digit', month: '2-digit' })
const quando = (iso) => (!iso ? '—' : (dm(iso) !== hojeDm() ? dm(iso) + ' ' : '') + hm(iso))
function ha(iso) {
  if (!iso) return ''
  const min = Math.round((Date.now() - dt(iso).getTime()) / 60000)
  if (min < 1) return 'agora'
  if (min < 60) return `há ${min} min`
  return `há ${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`
}
const ESTADOS = {
  a_caminho: { rot: 'A caminho', cls: 'cam' },
  em_separacao: { rot: 'Em separação', cls: 'sep' },
  aguardando: { rot: 'Aguardando', cls: '' },
  putwall: { rot: 'No putwall', cls: 'ok' },
  sem_pick: { rot: 'Saiu sem pick', cls: 'aviso' },
}
const CHAVE_LIMPOS = 't3_rastreio_limpos'
const CHAVE = 't3_rastreio_totes'
const CHAVE_H = 't3_rastreio_horas'
const chaveTote = (e) => e.tote + '|' + e.tarefa
const ler = (k, d) => {
  try {
    return localStorage.getItem(k) ?? d
  } catch {
    return d
  }
}
const gravar = (k, v) => {
  try {
    localStorage.setItem(k, v)
  } catch {}
}
const ROT_AVULSO = { putwall: '✓ No putwall', a_caminho: 'A caminho', sem_registro: 'Sem registro' }
const FASE = { MakePickCart: 'carrinho montado', Pick: 'em separação' }
const mov = (r) => [r.tipo, r.transacao].filter(Boolean).join(' · ') + (r.destino ? ' → ' + r.destino : '')

function DeBatch() {
  const tb = usePainel('totes_batch')
  const [filtroEstado, setFiltroEstado] = useState('')
  const [buscaBatch, setBuscaBatch] = useState('')
  const [limpos, setLimpos] = useState(() => {
    try {
      return new Set(JSON.parse(localStorage.getItem(CHAVE_LIMPOS) || '[]'))
    } catch {
      return new Set()
    }
  })
  const [ultimaLimpeza, setUltimaLimpeza] = useState([])
  const salvarLimpos = (s) => gravar(CHAVE_LIMPOS, JSON.stringify([...s].slice(-5000)))
  const todos = (tb.dados && tb.dados.totes) || []
  const todosBatch = todos.filter((e) => !limpos.has(chaveTote(e)))
  const noPutwall = todosBatch.filter((e) => e.estado === 'putwall')
  function limparPutwall() {
    const novos = noPutwall.map(chaveTote)
    if (!novos.length) return
    setUltimaLimpeza(novos)
    const atuais = new Set(todos.map(chaveTote))
    const s = new Set([...limpos, ...novos].filter((k) => atuais.has(k)))
    setLimpos(s)
    if (filtroEstado === 'putwall') setFiltroEstado('')
    salvarLimpos(s)
  }
  function desfazerLimpeza() {
    const tirar = new Set(ultimaLimpeza)
    const s = new Set([...limpos].filter((k) => !tirar.has(k)))
    setLimpos(s)
    setUltimaLimpeza([])
    salvarLimpos(s)
  }
  const termo = termos(buscaBatch)
  const totesBatch = todosBatch.filter((e) => {
    if (filtroEstado && e.estado !== filtroEstado) return false
    if (!termo.length) return true
    return [e.tote, e.tarefa, e.carrinho, e.separador, e.target, ...(e.batches || [])].some((v) => bateAlgum(v, termo))
  })
  const contagem = {}
  for (const e of todosBatch) contagem[e.estado] = (contagem[e.estado] || 0) + 1

  return (
    <>
      <p className="hint">Totes T* das tarefas com resource batch, acompanhados pelo coletor até chegar no putwall · lido às {tb.lido || '—'} · atualiza a cada 1 min</p>
      {tb.erro ? (
        <p className="erro">⚠ {tb.erro}</p>
      ) : !tb.dados ? (
        <p className="hint">{tb.carregando ? 'Carregando…' : 'Ainda não chegou nada do coletor.'}</p>
      ) : (
        <>
          {tb.dados.erro && <p className="erro">⚠ Última leitura do banco: {tb.dados.erro}</p>}
          <div className="tiles">
            <button type="button" className={cl('tile', { on: !filtroEstado })} onClick={() => setFiltroEstado('')}>
              <b>{fmt(todosBatch.length)}</b>
              <span>todos</span>
            </button>
            {Object.entries(ESTADOS).map(([k, e]) => (
              <button key={k} type="button" className={cl('tile', e.cls, { on: filtroEstado === k })} onClick={() => setFiltroEstado(filtroEstado === k ? '' : k)}>
                <b>{fmt(contagem[k] || 0)}</b>
                <span>{e.rot}</span>
              </button>
            ))}
            <input value={buscaBatch} onChange={(e) => setBuscaBatch(e.target.value)} type="search" className="busca" placeholder="Buscar tote, tarefa, batch, carrinho… (vários: espaço ou vírgula)" aria-label="Buscar nos totes de batch" />
          </div>
          <div className="limpar">
            <button type="button" className="btn-limpar" disabled={!noPutwall.length} onClick={limparPutwall}>
              Limpar totes no putwall ({noPutwall.length})
            </button>
            {ultimaLimpeza.length > 0 && (
              <button type="button" className="link" onClick={desfazerLimpeza}>
                Desfazer ({ultimaLimpeza.length})
              </button>
            )}
            {limpos.size > 0 && (
              <span className="hint">
                {limpos.size} tote{limpos.size === 1 ? '' : 's'} limpo{limpos.size === 1 ? '' : 's'} da lista (só neste navegador)
              </span>
            )}
          </div>
          {totesBatch.length ? (
            <div className="panel">
              <div className="panel-head">
                <h3>
                  {totesBatch.length} tote{totesBatch.length === 1 ? '' : 's'}
                </h3>
                <span className="hint">{filtroEstado ? (ESTADOS[filtroEstado] || {}).rot : 'todas as situações'}</span>
              </div>
              <div className="scroll-x">
                <table className="tbl cartoes">
                  <thead>
                    <tr>
                      <th>Tote</th>
                      <th>Situação</th>
                      <th>Putwall (target · usuário)</th>
                      <th>Tarefa · andar · carrinho</th>
                      <th>Batch</th>
                      <th>Separador</th>
                      <th>Picks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {totesBatch.map((e) => (
                      <tr key={e.tote + '|' + e.tarefa} className="tarefa">
                        <td>
                          <span className="tote mono">{e.tote}</span>
                        </td>
                        <td>
                          <span className={cl('badge', (ESTADOS[e.estado] || {}).cls)}>{(ESTADOS[e.estado] || {}).rot || e.estado}</span>
                          {e.estado === 'putwall' && e.chegada ? (
                            <small className="d">
                              chegou
                              {e.local_chegada && (
                                <>
                                  {' '}
                                  em <b>{e.local_chegada}</b>
                                </>
                              )}{' '}
                              às {quando(e.chegada)} · {ha(e.chegada)}
                            </small>
                          ) : (
                            e.estado === 'a_caminho' &&
                            e.ultimo_pick && (
                              <small className="d">
                                último pick {quando(e.ultimo_pick)} · {ha(e.ultimo_pick)}
                              </small>
                            )
                          )}
                        </td>
                        <td>
                          {e.target ? (
                            <>
                              <span className="target">{e.target}</span> <b>{e.usuario_putwall}</b>
                              <small className="d">
                                {e.tarefa_putwall} · {quando(e.hora_putwall)}
                              </small>
                            </>
                          ) : e.estado === 'putwall' ? (
                            <span className="hint">chegou, sem tarefa OBPW ainda</span>
                          ) : (
                            <span className="hint">—</span>
                          )}
                        </td>
                        <td>
                          <span className="mono">{e.tarefa}</span>
                          <small className="d">
                            {e.andar || '—'}
                            {e.carrinho && ` · ${e.carrinho}`} · {e.aberta ? e.status_tarefa : 'tarefa fechada'}
                          </small>
                        </td>
                        <td className="mono">
                          {(e.batches || []).map((b) => (
                            <span key={b} className="batch">
                              {b}
                            </span>
                          ))}
                        </td>
                        <td>{e.separador || '—'}</td>
                        <td className="n">{e.picks || 0}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          ) : (
            <p className="hint">Nenhum tote nesse filtro.</p>
          )}
        </>
      )}
    </>
  )
}

function Avulso() {
  const [lista, setLista] = useState(() => {
    try {
      const l = JSON.parse(ler(CHAVE, '[]'))
      return Array.isArray(l) ? l : []
    } catch {
      return []
    }
  })
  const [horas, setHoras] = useState(() => Number(ler(CHAVE_H, '12')) || 12)
  const [campo, setCampo] = useState('')
  const [resultado, setResultado] = useState({})
  const [lidoEm, setLidoEm] = useState('')
  const [buscando, setBuscando] = useState(false)
  const [erroAvulso, setErroAvulso] = useState('')
  const [abertos, setAbertos] = useState(new Set())
  const [ultimaAvulso, setUltimaAvulso] = useState([])
  const vivo = useUltimo({ lista, horas, resultado, buscando })
  const ocupado = useRef(false)

  const mudarLista = (l) => {
    setLista(l)
    vivo.current.lista = l
    gravar(CHAVE, JSON.stringify(l))
  }
  async function rastrear() {
    const { lista, horas } = vivo.current
    if (!lista.length || ocupado.current) return
    ocupado.current = true
    setBuscando(true)
    setErroAvulso('')
    try {
      const r = await pedirBusca({ tipo: 'tote', totes: lista.join(','), horas })
      const m = {}
      for (const d of (r.resposta && r.resposta.totes) || []) m[d.tote] = d
      setResultado(m)
      setLidoEm(r.quando)
    } catch (e) {
      setErroAvulso(e.message || String(e))
    } finally {
      ocupado.current = false
      setBuscando(false)
    }
  }
  function adicionar(ev) {
    ev.preventDefault()
    const novos = campo.toUpperCase().split(/[\s,;]+/).filter((x) => /^[A-Z0-9_-]{3,40}$/.test(x))
    setCampo('')
    const l = [...lista]
    let mudou = false
    for (const t of novos.reverse())
      if (!l.includes(t)) {
        l.unshift(t)
        mudou = true
      }
    mudarLista(l.slice(0, 100))
    if (mudou) rastrear()
  }
  function tirar(t) {
    mudarLista(lista.filter((x) => x !== t))
    setResultado((r) => {
      const n = { ...r }
      delete n[t]
      return n
    })
  }
  const chegaramAvulso = lista.filter((t) => resultado[t] && resultado[t].status === 'putwall')
  function tirarChegaram() {
    if (!chegaramAvulso.length) return
    setUltimaAvulso(chegaramAvulso.map((t) => ({ t, d: resultado[t] })))
    mudarLista(lista.filter((t) => !chegaramAvulso.includes(t)))
  }
  function desfazerAvulso() {
    const l = [...lista]
    const r = { ...resultado }
    for (const { t, d } of ultimaAvulso) {
      if (!l.includes(t)) l.push(t)
      if (d && !r[t]) r[t] = d
    }
    setResultado(r)
    setUltimaAvulso([])
    mudarLista(l)
  }
  function limpar() {
    mudarLista([])
    setResultado({})
  }
  function mudarHoras(h) {
    setHoras(h)
    vivo.current.horas = h
    gravar(CHAVE_H, String(h))
    rastrear()
  }
  const alternar = (t) => {
    const s = new Set(abertos)
    s.has(t) ? s.delete(t) : s.add(t)
    setAbertos(s)
  }
  useEffect(() => {
    if (vivo.current.lista.length) rastrear()
    const timer = setInterval(() => {
      const { lista, resultado } = vivo.current
      if (document.visibilityState === 'visible' && lista.some((t) => !resultado[t] || resultado[t].status !== 'putwall')) rastrear()
    }, 2 * 60 * 1000)
    return () => clearInterval(timer)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const ordem = { a_caminho: 0, undefined: 1, sem_registro: 2, putwall: 3 }
  const avulsos = lista.map((t, i) => ({ t, i, d: resultado[t] })).sort((a, b) => (ordem[a.d && a.d.status] ?? 1) - (ordem[b.d && b.d.status] ?? 1) || a.i - b.i)
  const contaAvulso = { putwall: 0, a_caminho: 0, sem_registro: 0 }
  for (const t of lista) {
    const st = resultado[t] && resultado[t].status
    if (st in contaAvulso) contaAvulso[st]++
  }

  return (
    <>
      <form className="linha" onSubmit={adicionar}>
        <input value={campo} onChange={(e) => setCampo(e.target.value)} className="campo" placeholder="Bipe o tote (ou cole vários)" aria-label="Tote" autoFocus />
        <button type="submit" className="btn-pri">
          Adicionar
        </button>
        <button type="button" className="btn-sec" disabled={buscando || !lista.length} onClick={rastrear}>
          {buscando ? 'Buscando…' : '↻ Atualizar'}
        </button>
        <span className="seg" role="group" aria-label="Período">
          {[6, 12, 24, 48].map((h) => (
            <button key={h} type="button" className={cl({ on: horas === h })} onClick={() => mudarHoras(h)}>
              {h} h
            </button>
          ))}
        </span>
      </form>
      <p className="hint">
        Activity Tracking pelo Container ID nas últimas {horas} h e tarefas OBPW* (target FLW*) · {lidoEm ? 'lido às ' + lidoEm : 'ainda não buscou'} · atualiza a cada 2 min com esta tela aberta
      </p>
      {erroAvulso && <p className="erro">⚠ {erroAvulso}</p>}
      {lista.length > 0 && (
        <div className="tiles">
          <span className="tile on">
            <b>{lista.length}</b>
            <span>na lista</span>
          </span>
          <span className="tile ok">
            <b>{contaAvulso.putwall}</b>
            <span>no putwall</span>
          </span>
          <span className="tile cam">
            <b>{contaAvulso.a_caminho}</b>
            <span>a caminho</span>
          </span>
          <span className="tile">
            <b>{contaAvulso.sem_registro}</b>
            <span>sem registro</span>
          </span>
          <button type="button" className="btn-sec" onClick={limpar}>
            Esvaziar lista
          </button>
        </div>
      )}
      {(lista.length > 0 || ultimaAvulso.length > 0) && (
        <div className="limpar">
          <button type="button" className="btn-limpar" disabled={!chegaramAvulso.length} onClick={tirarChegaram}>
            Limpar totes no putwall ({chegaramAvulso.length})
          </button>
          {ultimaAvulso.length > 0 && (
            <button type="button" className="link" onClick={desfazerAvulso}>
              Desfazer ({ultimaAvulso.length})
            </button>
          )}
        </div>
      )}
      {lista.length ? (
        <div className="panel">
          <div className="panel-head">
            <h3>
              {lista.length} tote{lista.length === 1 ? '' : 's'} na lista
            </h3>
            <span className="hint">últimas {horas} h</span>
          </div>
          <div className="scroll-x">
            <table className="tbl cartoes">
              <thead>
                <tr>
                  <th>Tote</th>
                  <th>Status</th>
                  <th>Putwall (target · usuário)</th>
                  <th>Último movimento</th>
                  <th className="n">Registros</th>
                  <th></th>
                </tr>
              </thead>
              <tbody>
                {avulsos.map(({ t, d }) => (
                  <Fragment key={t}>
                    <tr className="tarefa">
                      <td>
                        <span className="tote mono">{t}</span>
                      </td>
                      <td>
                        <span className={cl('badge', d && d.status === 'putwall' ? 'ok' : d && d.status === 'a_caminho' ? 'cam' : '')}>
                          {d ? ROT_AVULSO[d.status] || d.status : buscando ? 'buscando…' : '—'}
                        </span>
                        {d && d.status === 'putwall' && d.chegada ? (
                          <small className="d">
                            chegou
                            {d.local_chegada && (
                              <>
                                {' '}
                                em <b>{d.local_chegada}</b>
                              </>
                            )}{' '}
                            às {quando(d.chegada)} · {ha(d.chegada)}
                          </small>
                        ) : (
                          d && d.status === 'a_caminho' && d.ultimo && FASE[d.ultimo.tipo] && <small className="d">{FASE[d.ultimo.tipo]}</small>
                        )}
                      </td>
                      <td>
                        {d && d.putwall ? (
                          <>
                            <span className="target">{d.putwall.target}</span> <b>{d.putwall.usuario}</b>
                            <small className="d">
                              {d.putwall.tarefa} · {quando(d.putwall.hora)}
                            </small>
                          </>
                        ) : (
                          d && d.status === 'putwall' && <span className="hint">chegou, sem tarefa OBPW ainda</span>
                        )}
                      </td>
                      <td>
                        {d && d.ultimo ? (
                          <>
                            {quando(d.ultimo.hora)} <small className="hint">{ha(d.ultimo.hora)}</small>
                            <small className="d">
                              {d.ultimo.usuario} · {mov(d.ultimo)}
                            </small>
                          </>
                        ) : (
                          d && d.status === 'sem_registro' && <span className="hint">nada nas últimas {horas} h</span>
                        )}
                      </td>
                      <td className="n">{d ? d.registros : ''}</td>
                      <td className="acoes">
                        {d && d.historico && d.historico.length > 0 && (
                          <button type="button" className="btn-sec" onClick={() => alternar(t)}>
                            {abertos.has(t) ? '▾' : '▸'} histórico
                          </button>
                        )}
                        <button type="button" className="btn-sec" aria-label={'Tirar ' + t} onClick={() => tirar(t)}>
                          ✕
                        </button>
                      </td>
                    </tr>
                    {abertos.has(t) && d && d.historico && (
                      <tr className="hist">
                        <td colSpan="6">
                          <table className="tbl mini">
                            <thead>
                              <tr>
                                <th>Hora</th>
                                <th>Usuário</th>
                                <th>Tipo</th>
                                <th>Transação</th>
                                <th>Origem</th>
                                <th>Destino</th>
                                <th>Item</th>
                                <th className="n">Qtd</th>
                                <th>Tarefa</th>
                              </tr>
                            </thead>
                            <tbody>
                              {d.historico.map((r, k) => (
                                <tr key={k} className={cl({ pw: r.putwall })}>
                                  <td>{quando(r.hora)}</td>
                                  <td>{r.usuario}</td>
                                  <td>{r.tipo}</td>
                                  <td>{r.transacao}</td>
                                  <td>{r.origem}</td>
                                  <td>{r.destino}</td>
                                  <td>{r.item}</td>
                                  <td className="n">{r.qtd || ''}</td>
                                  <td className="mono">{r.tarefa}</td>
                                </tr>
                              ))}
                            </tbody>
                          </table>
                          {d.registros > d.historico.length && (
                            <small className="hint">
                              mostrando os {d.historico.length} mais recentes de {d.registros}
                            </small>
                          )}
                        </td>
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      ) : (
        <p className="hint">Nenhum tote na lista. Bipe um tote no campo acima.</p>
      )}
    </>
  )
}

export default function RastreioTote(props) {
  const [parte, setParte] = useState('batch')
  return (
    <div {...herda(props)} className="rt">
      <div className="seg" role="tablist" aria-label="Rastreio de tote">
        <button type="button" role="tab" aria-selected={parte === 'batch'} className={cl({ on: parte === 'batch' })} onClick={() => setParte('batch')}>
          Totes de batch → putwall
        </button>
        <button type="button" role="tab" aria-selected={parte === 'avulso'} className={cl({ on: parte === 'avulso' })} onClick={() => setParte('avulso')}>
          Tote avulso
        </button>
      </div>
      {parte === 'batch' ? <DeBatch /> : <Avulso />}
    </div>
  )
}
