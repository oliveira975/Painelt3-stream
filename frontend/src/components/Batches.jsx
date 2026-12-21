// Tela Batches: um card por resource batch com os totes dele, as tarefas WRPICK* e, quando o carrinho
// já foi montado (PICK*), o pick cart number, o current user e o andar. A caixinha do card acompanha o
// batch (aviso a cada 5 min, AvisoBatch.jsx). Dados: fotos resource_batch e pick_cart do coletor.
// janela: a janela à parte (?janela=batches), com 2 batches por vez, os de mais horas primeiro.
import { useEffect, useRef, useState } from 'react'
import { termos, bateAlgum } from '../lib/termos.js'
import { useEncaixe, abrirQuarto } from '../lib/encaixar.js'
import { usePainel, ANDARES, classeStatus } from '../lib/painel.js'
import { useAgora, tempoDesde } from '../lib/tempo.js'
import { montarBatches, coletaDoPickCart, batchesAcompanhados, alternarBatch, registrarWrNovas, wrCiclo, PARADA_MIN } from '../lib/batches.js'
import { useReativo } from '../lib/reativo.js'
import Icone from './Icone.jsx'
import { herda, cl } from '../lib/escopo.js'
import './Batches.escopo.css'

const CURTO = { 'Ready For Assignment': 'Ready', Assigned: 'Assigned', 'In Progress': 'In Progress' }
const POR_PAG = 2
const contaTipo = (x, tp, an) => [...x.wr, ...x.outras].filter((w) => w.tipo === tp && (!an || w.andar === an)).length
const andaresWr = (x) => ANDARES.filter((an) => contaTipo(x, 'B2C', an) || contaTipo(x, 'PP', an))
const wrDoAndar = (x, an, tp) =>
  [...x.wr, ...x.outras]
    .filter((w) => w.andar === an && (!tp || w.tipo === tp))
    .map((w) => w.tarefa)
    .join('\n')
const hhmm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
const dia = (iso) => new Date(iso).toLocaleDateString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit' })

export default function Batches(props) {
  const { janela = false, filtro = {} } = props
  const rb = usePainel('resource_batch')
  const pc = usePainel('pick_cart')
  useReativo(batchesAcompanhados, wrCiclo)
  // Registra as WRPICK de cada batch (o App também faz). A janela à parte só lê o registro.
  useEffect(() => {
    if (!janela) registrarWrNovas(rb.dados)
  }, [rb.dados, janela])
  const agora = useAgora()
  function parada(w) {
    const r = wrCiclo.value[w.tarefa]
    if (!r || r.status !== 'Ready' || CURTO[w.status] !== 'Ready') return 0
    const m = Math.floor((agora - Date.parse(r.desde)) / 60000)
    return m >= PARADA_MIN ? m : 0
  }
  const nParadas = (x) => [...x.wr, ...x.outras].filter((w) => parada(w)).length
  const [andar, setAndar] = useState(filtro.andar || '')
  const [situacao, setSituacao] = useState(filtro.situacao || '')
  const [busca, setBusca] = useState('')
  const termo = termos(busca)
  const bate = (v) => bateAlgum(v, termo)
  const seguidos = batchesAcompanhados.value

  const todos = montarBatches(rb.dados, coletaDoPickCart(pc.dados))
  const lista = todos.filter((x) => {
    if (andar && !x.andares.includes(andar)) return false
    if (situacao === 'montar' && x.montado) return false
    if (situacao === 'montado' && !x.montado) return false
    if (situacao === 'seguidos' && !seguidos.includes(x.batch)) return false
    if (situacao === 'paradas' && !nParadas(x)) return false
    if (!termo.length) return true
    return bate(x.batch) || x.totes.some((c) => bate(c.tote)) || [...x.wr, ...x.picks, ...x.outras].some((t) => bate(t.tarefa) || bate(t.carrinho) || bate(t.usuario))
  })
  const conta = {
    todos: todos.length,
    montar: todos.filter((x) => !x.montado).length,
    montado: todos.filter((x) => x.montado).length,
    seguidos: todos.filter((x) => seguidos.includes(x.batch)).length,
  }

  // Janela à parte: 2 por vez
  const [pag, setPag] = useState(0)
  const paginas = Math.max(1, Math.ceil(lista.length / POR_PAG))
  const pagOk = Math.min(pag, paginas - 1)
  const visiveis = janela ? lista.slice(pagOk * POR_PAG, pagOk * POR_PAG + POR_PAG) : lista
  const ini = pagOk * POR_PAG + 1
  const faixa = lista.length ? `${ini}${ini < lista.length ? '–' + Math.min(ini + POR_PAG - 1, lista.length) : ''} de ${lista.length}` : '0 de 0'
  const anterior = () => setPag((p) => Math.max(0, Math.min(p, paginas - 1) - 1))
  const proxima = () => setPag((p) => Math.min(paginas - 1, p + 1))
  useEffect(() => setPag(0), [andar, situacao, termo.join(' ')])
  const nav = useRef({})
  nav.current = { anterior, proxima }
  useEffect(() => {
    if (!janela) return
    function teclas(e) {
      if (e.target && e.target.closest && e.target.closest('input, textarea, select')) return
      if (e.key === 'ArrowLeft' || e.key === 'PageUp') nav.current.anterior()
      else if (e.key === 'ArrowRight' || e.key === 'PageDown' || e.key === ' ') nav.current.proxima()
      else if (e.key === 'Home') setPag(0)
      else return
      e.preventDefault()
    }
    window.addEventListener('keydown', teclas)
    return () => window.removeEventListener('keydown', teclas)
  }, [janela])

  const raiz = useRef(null)
  useEncaixe(raiz, () => janela, 'batches')
  const jan = useRef(null)
  const [erroJanela, setErroJanela] = useState('')
  function abrirJanela() {
    const q = new URLSearchParams({ janela: 'batches' })
    if (andar) q.set('andar', andar)
    if (situacao) q.set('situacao', situacao)
    if (jan.current && !jan.current.closed) jan.current.close()
    jan.current = abrirQuarto('/?' + q, 'batches-janela', 'baixo-direita')
    setErroJanela(jan.current ? '' : 'O navegador bloqueou a janela nova: permita pop-ups deste site e clique de novo.')
    if (jan.current) jan.current.focus()
  }
  function idade(desde) {
    if (!desde) return null
    const i = tempoDesde(desde, agora)
    const hoje = dia(new Date().toISOString()) === dia(desde)
    return { hora: (hoje ? '' : dia(desde) + ' ') + hhmm(desde), titulo: `Batch criado ${dia(desde)} ${hhmm(desde)}`, texto: i ? i.texto : '—', cor: i ? i.cor : '' }
  }

  const segAndar = (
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
  )
  const segSituacao = (
    <div className="seg" role="group" aria-label="Situação">
      <button type="button" className={cl({ on: !situacao })} onClick={() => setSituacao('')}>
        Todos {conta.todos}
      </button>
      <button type="button" className={cl({ on: situacao === 'montar' })} onClick={() => setSituacao('montar')}>
        Para montar {conta.montar}
      </button>
      <button type="button" className={cl({ on: situacao === 'montado' })} onClick={() => setSituacao('montado')}>
        Com carrinho {conta.montado}
      </button>
      <button type="button" className={cl({ on: situacao === 'seguidos' })} onClick={() => setSituacao('seguidos')}>
        Acompanhando {conta.seguidos}
      </button>
    </div>
  )
  const campoBusca = (
    <input value={busca} onChange={(e) => setBusca(e.target.value)} type="search" className="busca" placeholder="Buscar batch, tote, tarefa ou pick cart (vários: espaço ou vírgula)" aria-label="Buscar batch, tote, tarefa ou pick cart" />
  )

  return (
    <div {...herda(props)} ref={raiz} className={cl('bt', { janela })}>
      {rb.erro ? (
        <p className="erro">⚠ {rb.erro}</p>
      ) : !rb.dados ? (
        <p className="hint">{rb.carregando ? 'Carregando…' : 'Ainda não chegou nada do coletor.'}</p>
      ) : (
        <>
          {janela ? (
            <div className="jan-barra">
              <b className="jan-tit">
                Batches <small>· os de mais horas primeiro</small>
              </b>
              {segAndar}
              {segSituacao}
              {campoBusca}
              <span className="hint">Banco lido às {rb.lido || '—'} · atualiza a cada 1 min</span>
              <div className="jan-nav">
                <button type="button" className="btn sec" disabled={pagOk === 0} onClick={anterior}>
                  ◀ Anteriores
                </button>
                <span className="jan-pos mono">{faixa}</span>
                <button type="button" className="btn" disabled={pagOk >= paginas - 1} onClick={proxima}>
                  Próximas ▶
                </button>
              </div>
            </div>
          ) : (
            <div className="filtros">
              {segAndar}
              {segSituacao}
              {campoBusca}
              <div className="seg">
                <button type="button" className="btn-janela" title="Abre uma janela à parte com 2 batches por vez (os de mais horas primeiro) e botões pra passar de 2 em 2" onClick={abrirJanela}>
                  <Icone nome="blocos" tam={14} />
                  Abrir em janela
                </button>
              </div>
              <span className="hint">Banco lido às {rb.lido || '—'} · atualiza a cada 1 min · em ordem de criação do batch, o mais antigo em cima</span>
            </div>
          )}
          {erroJanela && !janela && <p className="erro">⚠ {erroJanela}</p>}

          {lista.length ? (
            <div className="cards">
              {visiveis.map((x) => {
                const id = idade(x.desde)
                const segue = seguidos.includes(x.batch)
                return (
                  <article key={x.batch} className={cl('card-b', { seguido: segue, montado: x.montado })}>
                    <header className="cb-topo">
                      <label className="cb-acomp" title={segue ? 'Acompanhando: aviso a cada 5 min' : 'Acompanhar este batch (aviso a cada 5 min)'}>
                        <input type="checkbox" checked={segue} disabled={janela} onChange={() => alternarBatch(x.batch)} />
                        <b className="mono">{x.batch}</b>
                      </label>
                      {id && (
                        <span className={cl('hora', id.cor)} title={id.titulo}>
                          {id.texto}
                        </span>
                      )}
                    </header>
                    <div className="cb-andares">
                      {x.andares.map((a) => (
                        <span key={a} className="chip">
                          {a}
                        </span>
                      ))}
                      <span className={cl('tag', x.montado ? 'ok' : 'montar')}>{x.montado ? 'Carrinho montado' : 'Para montar'}</span>
                      {x.depois > 0 && (
                        <span className="tag depois" title="WRPICK que entrou neste batch depois que ele já estava na tela">
                          ⚠ {x.depois} tarefa{x.depois === 1 ? '' : 's'} nova{x.depois === 1 ? '' : 's'}
                        </span>
                      )}
                    </div>
                    <div className="cb-corpo">
                      {x.picks.map((p) => (
                        <div key={p.tarefa} className="cb-pick">
                          <div className="cb-campo">
                            <small>Pick cart</small>
                            {p.carrinho ? <span className="cart">{p.carrinho}</span> : <b>—</b>}
                          </div>
                          <div className="cb-campo c-user">
                            <small>Current user</small>
                            <b>{p.usuario || '—'}</b>
                          </div>
                          <div className="cb-campo">
                            <small>Andar</small>
                            <b>{p.andar || '—'}</b>
                          </div>
                          <div className="cb-campo">
                            <small>Status</small>
                            <span className={cl('st', classeStatus(p.status))}>{CURTO[p.status] || p.status}</span>
                          </div>
                          <div className="cb-campo">
                            <small>Tarefa</small>
                            <span className="mono">{p.tarefa}</span>
                          </div>
                        </div>
                      ))}
                      {(contaTipo(x, 'B2C') > 0 || contaTipo(x, 'PP') > 0) && (
                        <div className="cb-tipos">
                          <small>Para montar</small>
                          <div className="tipos-andares">
                            {ANDARES.map((an) => {
                              const nb = contaTipo(x, 'B2C', an)
                              const np = contaTipo(x, 'PP', an)
                              return (
                                <div key={an} className={cl('tipo-andar', { vazio: !andaresWr(x).includes(an) })}>
                                  <b className="ta-andar">{an}</b>
                                  <div className="ta-cards">
                                    <span className={cl('tipo-n b2c', { zero: !nb })} title={nb ? `Regular no ${an}:\n${wrDoAndar(x, an, 'B2C')}` : ''}>
                                      <small>Regular</small>
                                      <b>{nb}</b>
                                    </span>
                                    <span className={cl('tipo-n pp', { zero: !np })} title={np ? `PP no ${an}:\n${wrDoAndar(x, an, 'PP')}` : ''}>
                                      <small>PP</small>
                                      <b>{np}</b>
                                    </span>
                                  </div>
                                </div>
                              )
                            })}
                          </div>
                        </div>
                      )}
                      <div className="cb-sec">
                        {/* Tote finalizado (nada mais a separar nele) sai da tela; só fica a contagem */}
                        <small>
                          Totes ({x.totes.filter((c) => !c.coletado).length}
                          {x.totes.some((c) => c.coletado) && ` · ${x.totes.filter((c) => c.coletado).length} finalizados fora da tela`})
                        </small>
                        {x.totes.some((c) => !c.coletado) ? (
                          <div className="cb-chips">
                            {x.totes.filter((c) => !c.coletado).map((c) => (
                              <span
                                key={c.tote}
                                className={cl('tote mono', { coletado: c.coletado })}
                                title={[c.carrinho ? 'Carrinho ' + c.carrinho : '', c.tarefa, c.slot ? 'Slot ' + c.slot : '', c.coletado ? 'terminado' : ''].filter(Boolean).join(' · ')}
                              >
                                {c.slot && <small className="slot">{String(c.slot).padStart(2, '0')}</small>}
                                {c.tote}
                                {c.carrinho && <small className="cart-t">{c.carrinho}</small>}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="hint">
                            {x.totes.length ? 'todos os totes já finalizados' : 'sem tote ainda (aparece quando o carrinho é montado)'}
                          </span>
                        )}
                      </div>
                    </div>
                  </article>
                )
              })}
            </div>
          ) : (
            <p className="hint">Nenhum batch com esse filtro.</p>
          )}
        </>
      )}
    </div>
  )
}
