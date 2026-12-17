// Aba "Análise": análise do turno em andamento só com o banco: peças por hora e Top 10 (Activity
// Tracking), operadores em blocos de 30 min, disponível (para montar + o que falta nos pick carts) e sem tela.
import { Fragment, useState } from 'react'
import LineChart from './LineChart.jsx'
import { PESO, META_HOURS, metaBase, metaAjustada as metaAjustadaHora, resumoPcts, configPcts, pctsFixas } from '../lib/metaHora.js'
import ConfigMetaHoras from './ConfigMetaHoras.jsx'
import Icone from './Icone.jsx'
import { E } from '../lib/escala.js'
import DisponivelMontar from './DisponivelMontar.jsx'
import TarefasMontar from './TarefasMontar.jsx'
import { HOURS, JANTA_HOUR, WORK_HOURS, readMeta, horasDaOcorrencia, metas as metasT3 } from '../lib/t3.js'
import { TAXA_PADRAO, disponivelLinhas, operadoresAgora, semTela, tarefasMontar, duracao, CAIXAS_CARRINHO, carrinhos, nomeCaixa } from '../lib/manhattan.js'
import { useReativo } from '../lib/reativo.js'
import { useAgora } from '../lib/tempo.js'
import { herda, cl } from '../lib/escopo.js'
import './Analysis.escopo.css'

const DIV_COLOR = { FTW: '#d40511', 'APP/HDW': '#2a78d6', ECOM: '#c98500' }
const ANDARES = ['MT', 'M1', 'M2', 'M3']
const STATUS_ICON = { ok: '✓', miss: '✗', current: '●', janta: '🍽' }
const fmt = (n) => (n == null ? '—' : Math.round(n).toLocaleString('pt-BR'))
const fmtPct = (n) => (n == null ? '—' : `${Math.round(n)}%`)
const quandoCurto = (iso) => {
  if (!iso) return ''
  const d = new Date(iso)
  return isNaN(d) ? '' : d.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}

export default function Analysis(props) {
  const {
    turno = '',
    containerSize = null,
    divs,
    hourly = {},
    top10 = {},
    meiaHora = {},
    extras = null,
    emProgresso = null,
    laborHora = {},
    byorder = null,
    alpar = null,
    multiB2b = [],
    tarefas = {},
    tarefasAtualizado = null,
    ocorrencias = [],
  } = props
  useReativo(configPcts, PESO, pctsFixas, metasT3)
  const agora = useAgora(15000)
  const [cfgPcts, setCfgPcts] = useState(false)
  const [divFilter, setDivFilter] = useState('ALL')
  const [quartosAbertos, setQuartosAbertos] = useState(() => new Set())
  const shownDivs = divFilter === 'ALL' ? divs : [divFilter]

  const demandaRows = disponivelLinhas(divs, { tarefas, byorder, emProgresso, alpar, multiB2b })
  const emProgressoHora = quandoCurto(emProgresso && emProgresso.atualizado_em)
  const tarefasHora = quandoCurto(tarefasAtualizado)

  // Container size
  const containerHora = (() => {
    const iso = containerSize && containerSize.atualizado_em
    const d = iso ? new Date(iso) : null
    return d && !isNaN(d) ? d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''
  })()
  const containerTabelas = (() => {
    const cs = containerSize
    if (!cs || !Array.isArray(cs.andares)) return []
    const tamanhos = (cs.tamanhos && cs.tamanhos.length ? cs.tamanhos : Object.keys(CAIXAS_CARRINHO)).slice()
    const tipos = [...new Set(cs.andares.map((a) => a.tipo || 'B2B'))]
    const num = (o, k) => Number((o || {})[k]) || 0
    return tipos.map((tipo) => {
      const linhas = ANDARES.map((andar) => {
        const xs = cs.andares.filter((a) => (a.tipo || 'B2B') === tipo && a.andar === andar)
        const cel = tamanhos.map((t) => ({
          t,
          caixas: xs.reduce((s, a) => s + num(a.olpns, t), 0),
          tarefas: xs.reduce((s, a) => s + num(a.tarefas, t), 0),
          pecas: xs.reduce((s, a) => s + num(a.pecas, t), 0),
        }))
        return { andar, cel, total: cel.reduce((s, c) => s + c.caixas, 0), pecas: cel.reduce((s, c) => s + c.pecas, 0) }
      }).filter((l) => l.total > 0)
      const totais = tamanhos.map((t, k) => linhas.reduce((s, l) => s + l.cel[k].caixas, 0))
      return { tipo, tamanhos, linhas, totais, total: totais.reduce((s, v) => s + v, 0), pecas: linhas.reduce((s, l) => s + l.pecas, 0) }
    })
  })()
  const containerCarrinhos = carrinhos(containerSize)

  const dt = new Date(agora)
  const nowHour = dt.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', hour12: false }).slice(0, 2)
  const nowMin = Number(dt.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', minute: '2-digit' }))
  const isClosed = (h) => {
    const idxNow = HOURS.indexOf(nowHour)
    return idxNow === -1 || HOURS.indexOf(h) < idxNow
  }
  const metas = Object.fromEntries(divs.map((d) => [d, readMeta(d)]))
  const metaAjustada = (hd, meta) => metaAjustadaHora(hd, meta, nowHour)

  const live = shownDivs.map((div) => {
    const hd = hourly[div] || {}
    const meta = metas[div]
    const metaHora = meta / WORK_HOURS.length
    const produced = HOURS.reduce((s, h) => s + (hd[h] || 0), 0)
    const closedWork = WORK_HOURS.filter(isClosed)
    const openWork = WORK_HOURS.filter((h) => !isClosed(h))
    const ritmo = closedWork.length ? closedWork.reduce((s, h) => s + (hd[h] || 0), 0) / closedWork.length : null
    let projection = null
    if (ritmo != null) {
      projection = HOURS.reduce((s, h) => {
        const v = hd[h] || 0
        if (isClosed(h) || h === JANTA_HOUR) return s + v
        return s + Math.max(v, ritmo)
      }, 0)
    }
    const falta = Math.max(meta - produced, 0)
    const metaAjust = metaAjustada(hd, meta)
    const base = metaBase(meta)
    const atual = openWork.length ? metaAjust[openWork[0]] : null
    const baseAtual = openWork.length ? base[openWork[0]] : null
    const hit = metaHora > 0 ? closedWork.filter((h) => (hd[h] || 0) >= metaAjust[h]).length : null
    const opAgora = operadoresAgora(meiaHora, div)
    const pessoasAgora = opAgora.n
    return {
      div,
      meta,
      metaHora,
      produced,
      falta,
      ritmo,
      projection,
      projPct: meta > 0 && projection != null ? (projection / meta) * 100 : null,
      metaAjust,
      atual,
      baseAtual,
      hit,
      closed: closedWork.length,
      pessoasAgora,
      slotPessoas: opAgora.slot,
    }
  })
  const liveByDiv = Object.fromEntries(live.map((l) => [l.div, l]))

  const cumChart = (() => {
    const idxNow = HOURS.indexOf(nowHour)
    const lastIdx = idxNow === -1 ? HOURS.length - 1 : idxNow
    const series = shownDivs
      .filter((d) => metas[d] > 0)
      .map((div) => {
        const hd = hourly[div] || {}
        let acc = 0
        return {
          name: div,
          color: DIV_COLOR[div],
          values: HOURS.map((h, i) => {
            acc += hd[h] || 0
            return i <= lastIdx ? (acc / metas[div]) * 100 : null
          }),
        }
      })
    let ideal = 0
    const refValues = HOURS.map((h) => {
      ideal += (100 / META_HOURS.length) * PESO[h]
      return ideal
    })
    return { categories: HOURS.map((h) => `${h}h`), series, refSeries: { name: 'Ritmo da meta', values: refValues } }
  })()

  const hourGrid = live.map((l) => {
    const hd = hourly[l.div] || {}
    return {
      div: l.div,
      cells: HOURS.map((h) => {
        const v = hd[h] || 0
        const alvo = l.metaAjust[h]
        let status = 'pending'
        if (h === nowHour) status = 'current'
        else if (isClosed(h)) status = alvo == null ? 'nometa' : v >= alvo ? 'ok' : 'miss'
        const ocorr = ocorrencias.filter((o) => (!o.divisao || o.divisao === l.div) && horasDaOcorrencia(o).includes(h))
        return { h, v, status, alvo, pct: alvo > 0 ? (v / alvo) * 100 : null, ocorr }
      }),
    }
  })
  function cellTitle(div, c) {
    if (c.status === 'janta') return `${div} · ${c.h}h: Janta (fora da meta) — ${fmt(c.v)} peças`
    if (c.status === 'pending') return `${div} · ${c.h}h: ainda não começou` + (c.alvo != null ? ` · precisa de ${fmt(c.alvo)} peças` : '')
    let t = `${div} · ${c.h}h: ${fmt(c.v)} peças`
    if (c.alvo != null) t += ` · meta ajustada ${fmt(c.alvo)}`
    if (c.pct != null) t += ` (${fmtPct(c.pct)})`
    if (c.status === 'current') t += ' · hora em andamento'
    for (const o of c.ocorr || []) t += `\n⚠ ${o.inicio}${o.fim ? '–' + o.fim : ''} ${o.tipo}${o.descricao ? ': ' + o.descricao : ''}`
    return t
  }
  const horasColeta = WORK_HOURS.reduce((s, h) => s + (isClosed(h) ? 1 : h === nowHour ? nowMin / 60 : 0), 0)
  const topCards = live.map((l) => {
    const rows = (top10[l.div] || [])
      .slice()
      .sort((a, b) => b.total - a.total)
      .map((r) => ({
        user: r.user,
        total: r.total,
        share: l.produced > 0 ? (r.total / l.produced) * 100 : null,
        porHora: horasColeta >= 0.25 ? r.total / horasColeta : null,
      }))
    const sum = rows.reduce((s, r) => s + r.total, 0)
    return { div: l.div, rows, pct: l.produced > 0 ? (sum / l.produced) * 100 : null }
  })

  const noTurno = HOURS.includes(nowHour)
  const tmAgora = tarefasMontar(tarefas)
  const telaRows = shownDivs.map((div) => {
    const st = semTela(div, { laborHora, meiaHora, producao: hourly[div] || {}, horaAtual: noTurno ? nowHour : null })
    const disp = (demandaRows.find((r) => r.div === div) || {}).total || 0
    const pessoas = (liveByDiv[div] || {}).pessoasAgora || 0
    const ritmo = pessoas * (TAXA_PADRAO[div] || 0)
    const horas = ritmo > 0 ? disp / ritmo : null
    const zeraAs = horas != null ? new Date(Date.now() + horas * 3600 * 1000).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''
    const tarefasAgora = tmAgora[div]
    return { ...st, disp, pessoas, ritmo, horas, zeraAs, tarefasAgora, semTarefaAgora: !!tarefasAtualizado && tarefasAgora <= st.limite }
  })
  function alternarQuartos(div, hora) {
    const k = div + '-' + hora
    setQuartosAbertos((v) => {
      const s = new Set(v)
      s.has(k) ? s.delete(k) : s.add(k)
      return s
    })
  }
  const pctsTxt = resumoPcts()

  return (
    <div {...herda(props)} className="analysis">
      <div className="filters">
        <div className="seg">
          <span className="seg-lbl">Divisão</span>
          <button className={cl({ on: divFilter === 'ALL' })} onClick={() => setDivFilter('ALL')}>
            Todas
          </button>
          {divs.map((d) => (
            <button key={d} className={cl({ on: divFilter === d })} onClick={() => setDivFilter(d)}>
              <span className="key" style={{ background: DIV_COLOR[d] }}></span>
              {d}
            </button>
          ))}
        </div>
        <span className="hint">
          Turno atual · {E.nome} ({E.faixa})
        </span>
      </div>

      <div className="tiles">
        {live.map((l) => (
          <div key={l.div} className="tile">
            <div className="tile-head">
              <span className="key" style={{ background: DIV_COLOR[l.div] }}></span>
              <span className="tile-div">{l.div}</span>
              {l.projPct != null && <span className={cl('status', l.projPct >= 100 ? 'ok' : 'bad')}>{l.projPct >= 100 ? '✓ Deve bater a meta' : '✗ Abaixo da meta'}</span>}
            </div>
            <span className="lbl">Projeção de fechamento</span>
            <span className="big">{fmt(l.projection)}</span>
            <span className="sub">{l.meta > 0 ? `${fmtPct(l.projPct)} da meta (${fmt(l.meta)})` : 'meta não definida no Painel'}</span>
            {l.div === 'ECOM' && extras && (
              <span className="nota-ecom extras-ecom">
                <span title="Transação Adidas_Pick_Cart_B2C_Bulk: já somada no total do E-commerce">
                  BULK: <b>{fmt(extras.bulk && extras.bulk.pecas)}</b>
                </span>
                <span title="Peças bipadas nas PICK que vieram de WRPICK BY ORDER: já fazem parte do picking do E-commerce">
                  BYOrder: <b>{fmt(extras.byorder && extras.byorder.pecas)}</b>
                </span>
                {extras.persona && (
                  <span title="Peças bipadas no Pick to Cart em tote P... (Persona): fora da meta">
                    Persona: <b>{fmt(extras.persona.pecas)}</b>
                  </span>
                )}
              </span>
            )}
            <div className="tile-grid">
              <div>
                <span className="lbl">Produzido</span>
                <span className="v">{fmt(l.produced)}</span>
              </div>
              <div>
                <span className="lbl">Falta</span>
                <span className="v">{l.meta > 0 ? fmt(l.falta) : '—'}</span>
              </div>
              <div>
                <span className="lbl">Ritmo/hora</span>
                <span className="v">{fmt(l.ritmo)}</span>
              </div>
              <div>
                <span className="lbl">Meta ajustada/h</span>
                <span className={cl('v', { bad: l.atual != null && l.atual > l.baseAtual + 0.5, ok: l.atual != null && l.atual < l.baseAtual - 0.5 })}>{fmt(l.atual)}</span>
              </div>
              <div>
                <span className="lbl">Horas batidas</span>
                <span className="v">{l.hit == null ? '—' : `${l.hit}/${l.closed}`}</span>
              </div>
              <div>
                <span className="lbl">Meta/hora</span>
                <span className="v">{l.meta > 0 ? fmt(l.metaHora) : '—'}</span>
              </div>
              <div>
                <span className="lbl">Operadores agora</span>
                <span className="v" title={l.pessoasAgora > 0 ? 'bloco das ' + l.slotPessoas : ''}>
                  {l.pessoasAgora > 0 ? l.pessoasAgora : '—'}
                </span>
              </div>
            </div>
          </div>
        ))}
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>Disponível · para montar + pick carts</h3>
          <span className="hint">
            Peças prontas para montar + o que falta terminar nas tarefas em andamento (pick carts), por divisão e andar
            {emProgressoHora && ` · em progresso atualizado ${emProgressoHora}`}
          </span>
        </div>
        <DisponivelMontar divs={divs} tarefas={tarefas} byorder={byorder} emProgresso={emProgresso} alpar={alpar} multiB2b={multiB2b} temDados={!!(tarefasHora || emProgressoHora)} />
      </div>

      <TarefasMontar tarefas={tarefas} alpar={alpar} multiB2b={multiB2b} byorder={byorder} tarefasAtualizado={tarefasAtualizado} />

      <div className="panel">
        <div className="panel-head">
          <h3>Container size · caixas para montar</h3>
          <span className="hint">
            oLPNs das tarefas prontas para atribuir, por tamanho de caixa e andar{containerHora && ` · atualizado ${containerHora}`}. Carrinho: caixa 01 e 1.2 = 6, caixa 02 e 03 = 9, caixa 05 =
            12 (B2B + ALPAR juntos).
          </span>
        </div>
        {!containerSize ? (
          <p className="demanda-vazio">⏳ Aguardando o coletor (Container size)</p>
        ) : (
          <>
            {containerCarrinhos.length > 0 && (
              <div className="cs-carrinhos">
                {containerCarrinhos.map((r) => (
                  <div key={r.andar} className="cs-carrinho">
                    <span className="lbl">{r.andar}</span>
                    <strong>{fmt(r.carrinhos)}</strong>
                    <small>carrinho{r.carrinhos === 1 ? '' : 's'}</small>
                  </div>
                ))}
              </div>
            )}
            {!containerTabelas.some((x) => x.linhas.length) && <p className="empty">Sem caixas B2B/ALPAR para montar agora.</p>}
            {containerTabelas
              .filter((x) => x.linhas.length)
              .map((x) => (
                <div key={x.tipo} className="cs-bloco">
                  <div className="cs-tit">
                    {x.tipo} · {fmt(x.total)} caixas · {fmt(x.pecas)} peças
                  </div>
                  <div>
                    <table className="grid cs-grid cartoes">
                      <thead>
                        <tr>
                          <th className="rowh">Andar</th>
                          {x.tamanhos.map((t) => (
                            <th key={t}>
                              <span className="cs-cx">Caixa </span>
                              {nomeCaixa(t)}
                            </th>
                          ))}
                          <th className="tot">Total</th>
                        </tr>
                      </thead>
                      <tbody>
                        {x.linhas.map((l) => (
                          <tr key={l.andar}>
                            <th className="rowh">{l.andar}</th>
                            {l.cel.map((c) => (
                              <td key={c.t} title={c.caixas ? `${fmt(c.caixas)} caixas · ${fmt(c.tarefas)} tarefas · ${fmt(c.pecas)} peças` : ''}>
                                {c.caixas ? fmt(c.caixas) : '·'}
                              </td>
                            ))}
                            <td className="tot strong">{fmt(l.total)}</td>
                          </tr>
                        ))}
                        <tr className="cs-total">
                          <th className="rowh">Total</th>
                          {x.totais.map((v, k) => (
                            <td key={k}>{v ? fmt(v) : '·'}</td>
                          ))}
                          <td className="tot strong">{fmt(x.total)}</td>
                        </tr>
                      </tbody>
                    </table>
                  </div>
                </div>
              ))}
          </>
        )}
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>Sem tela · de 15 em 15 min</h3>
          <span className="hint">
            Sem tela conta do minuto em que as tarefas para montar chegam a zero (nenhuma tarefa para montar). Operadores: quem bipou na divisão em cada bloco de 30 min (quem foi pra outra
            divisão sai da conta). Peças perdidas = operadores do bloco × peças/pessoa/h (Apparel 220, Footwear 160, E-commerce 120) ÷ 60 × minutos sem tela. Clique na hora pra ver os 15 min.
          </span>
        </div>
        <div className="tela-grid">
          {telaRows.map((t) => (
            <div key={t.div} className="tela-card">
              <div className="tela-tit">
                <span className="key" style={{ background: DIV_COLOR[t.div] }}></span>
                {t.div}
                <small>{t.taxa} pç/pessoa/h · sem tela = 0 tarefas</small>
              </div>
              {noTurno && (
                <div className="tela-zera">
                  {t.semTarefaAgora ? (
                    <>
                      <b className="ruim">Sem tela agora</b> <span className="dim">(nenhuma tarefa de {t.div} pra montar)</span>
                    </>
                  ) : t.horas == null ? (
                    `Disponível ${fmt(t.disp)} · sem operadores bipando`
                  ) : (
                    <>
                      Acaba o disponível em <b>{duracao(t.horas)}</b> <span className="dim">(~{t.zeraAs})</span>
                    </>
                  )}
                </div>
              )}
              {noTurno && !t.semTarefaAgora && t.pessoas > 0 && (
                <div className="tela-conta">
                  {fmt(t.disp)} peças ÷ ({t.pessoas} operadores × {t.taxa}) = {fmt(t.ritmo)} pç/h
                </div>
              )}
              <div className={cl('tela-perda', { ruim: t.perdidas > 0 })}>
                {t.minSem ? (
                  <>
                    Sem tela por <b>{duracao(t.minSem / 60)}</b>: ≈ <b>{fmt(t.perdidas)}</b> peças deixadas de bipar
                  </>
                ) : t.registrado ? (
                  '✔ Não faltou tela no turno'
                ) : (
                  'Sem registro da tela neste turno'
                )}
              </div>
              <div className="scroll-x">
                <table className="data tela-tbl cartoes">
                  <thead>
                    <tr>
                      <th>Hora</th>
                      <th>Op. :00</th>
                      <th>Op. :30</th>
                      <th>Padrão</th>
                      <th>Bipado</th>
                      <th>Sem tela</th>
                      <th>Perdidas</th>
                    </tr>
                  </thead>
                  <tbody>
                    {t.linhas.map((l) => {
                      const aberto = quartosAbertos.has(t.div + '-' + l.hora)
                      return (
                        <Fragment key={l.hora}>
                          <tr className={cl({ 'sem-tela': l.minSem > 0, 'tem-quartos': l.quartos.length })} onClick={() => l.quartos.length && alternarQuartos(t.div, l.hora)}>
                            <th className="rowh">
                              {l.quartos.length > 0 && (
                                <button
                                  type="button"
                                  className="seta-quartos"
                                  aria-expanded={aberto}
                                  aria-label={'Ver ' + l.hora + 'h de 15 em 15 min'}
                                  onClick={(ev) => {
                                    ev.stopPropagation()
                                    alternarQuartos(t.div, l.hora)
                                  }}
                                >
                                  {aberto ? '▾' : '▸'}
                                </button>
                              )}
                              {l.hora}h{l.aberta && <span className="dim"> ·</span>}
                            </th>
                            <td className="num">{l.pessoasA ?? '—'}</td>
                            <td className="num">{l.pessoasB ?? '—'}</td>
                            <td className="num">{fmt(l.padrao)}</td>
                            <td className="num">{fmt(l.real)}</td>
                            <td className="num">{l.minSem ? l.minSem + ' min' : '—'}</td>
                            <td className="num">{l.perdidas ? fmt(l.perdidas) : '—'}</td>
                          </tr>
                          {aberto &&
                            l.quartos.map((q) => (
                              <tr key={q.hora} className={cl('quarto', { 'sem-tela': q.minSem > 0 })}>
                                <th className="rowh">{q.hora}</th>
                                <td className="num">{q.bloco === 'a' ? q.operadores ?? '—' : ''}</td>
                                <td className="num">{q.bloco === 'b' ? q.operadores ?? '—' : ''}</td>
                                <td className="num" title="padrão de 15 min">
                                  {fmt(q.padrao)}
                                </td>
                                <td className="num dim">—</td>
                                <td className="num">{q.minSem ? q.minSem + ' min' : '—'}</td>
                                <td className="num">{q.perdidas ? fmt(q.perdidas) : '—'}</td>
                              </tr>
                            ))}
                        </Fragment>
                      )
                    })}
                    {!t.linhas.length && (
                      <tr>
                        <td colSpan="7" className="dim">
                          Sem dados neste turno.
                        </td>
                      </tr>
                    )}
                  </tbody>
                </table>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3 className="h-cfg">
            Hora a hora · peças x meta ajustada
            <button
              type="button"
              className="cfg-btn"
              title={configPcts.value.pode ? 'Configurar a % da meta de cada hora' : 'Ver a % da meta de cada hora'}
              aria-label="Configurar a porcentagem da meta de cada hora"
              onClick={() => setCfgPcts(true)}
            >
              <Icone nome="config" tam={15} />
            </button>
          </h3>
          <span className="hint">O que falta (ou sobra) numa hora é redividido entre as horas que restam</span>
          <div className="legend">
            <span>
              <span className="key sq st-ok"></span>✓ bateu
            </span>
            <span>
              <span className="key sq st-miss"></span>✗ não bateu
            </span>
            <span>
              <span className="key sq st-current"></span>● em andamento
            </span>
            {ocorrencias.length > 0 && <span>⚠ ocorrência (passe o mouse)</span>}
          </div>
        </div>
        <div className="scroll-x">
          <table className="grid cartoes">
            <thead>
              <tr>
                <th></th>
                {HOURS.map((h) => (
                  <th key={h}>{h}h</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {hourGrid.map((row) => (
                <tr key={row.div}>
                  <th className="rowh">
                    <span className="key" style={{ background: DIV_COLOR[row.div] }}></span>
                    {row.div}
                  </th>
                  {row.cells.map((c) => (
                    <td key={c.h} className={`st-${c.status}`} title={cellTitle(row.div, c)}>
                      {c.ocorr.length > 0 && <span className="ocorr-mark">⚠</span>}
                      {c.status !== 'pending' ? (
                        <>
                          <span className="hv">{fmt(c.v)}</span>
                          <span className="hp">
                            {STATUS_ICON[c.status] || ''} {c.status === 'janta' ? 'Janta' : fmtPct(c.pct)}
                          </span>
                          {c.alvo != null && <span className="ha">meta {fmt(c.alvo)}</span>}
                        </>
                      ) : (
                        <>
                          <span className="hv faint">—</span>
                          {c.alvo != null && <span className="ha">meta {fmt(c.alvo)}</span>}
                        </>
                      )}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>Produção acumulada · % da meta</h3>
          <div className="legend">
            {cumChart.series.map((s) => (
              <span key={s.name}>
                <span className="key line" style={{ background: s.color }}></span>
                {s.name}
              </span>
            ))}
            <span>
              <span className="key dashed"></span>Ritmo da meta{pctsTxt ? ' (' + pctsTxt + ')' : ''}
            </span>
          </div>
        </div>
        {cumChart.series.length ? (
          <LineChart categories={cumChart.categories} series={cumChart.series} refSeries={cumChart.refSeries} refLines={[{ value: 100, label: 'Meta' }]} format={fmtPct} />
        ) : (
          <p className="empty">Defina a meta das divisões no Painel pra ver a curva.</p>
        )}
      </div>

      <div className="tiles">
        {topCards.map((c) => (
          <div key={c.div} className="panel top-card">
            <div className="panel-head">
              <h3>
                <span className="key" style={{ background: DIV_COLOR[c.div] }}></span>Top 10 · {c.div}
              </h3>
              <span className="hint">{fmtPct(c.pct)} do produzido</span>
            </div>
            {c.rows.length ? (
              <table className="data top">
                <colgroup>
                  <col />
                  <col className="c-pecas" />
                  <col className="c-share" />
                  <col className="c-hora" />
                </colgroup>
                <thead>
                  <tr>
                    <th>Operador</th>
                    <th>Peças</th>
                    <th>% da divisão</th>
                    <th title="Peças do operador ÷ horas de coleta já passadas no turno (sem a Janta)">Peças/h (média)</th>
                  </tr>
                </thead>
                <tbody>
                  {c.rows.map((o, i) => (
                    <tr key={o.user}>
                      <td className="op" title={o.user}>
                        <span className="rank">{i + 1}</span>
                        {o.user}
                      </td>
                      <td className="num">{fmt(o.total)}</td>
                      <td className="num">
                        <span className="share">
                          <span style={{ width: Math.min(o.share || 0, 100) + '%', background: DIV_COLOR[c.div] }}></span>
                        </span>
                        <span className="pct-txt">{fmtPct(o.share)}</span>
                      </td>
                      <td className="num">{fmt(o.porHora)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : (
              <p className="empty">Sem dados de Top 10 no turno.</p>
            )}
          </div>
        ))}
      </div>

      {cfgPcts && <ConfigMetaHoras metas={metas} onFechar={() => setCfgPcts(false)} />}
    </div>
  )
}
