// Visão geral (página inicial). Tudo do banco: produção por divisão (Activity Tracking), disponível pra
// bipar (para montar + o que falta nos pick carts) contra o que falta pra meta, e o tempo sem tela com as
// peças perdidas. Versão local: sem o card da IA e sem o status do envio por WhatsApp.
import { Fragment, useEffect, useRef, useState } from 'react'
import { useEncaixe, abrirQuarto } from '../lib/encaixar.js'
import { HOURS, readMeta, metas } from '../lib/t3.js'
import { useReativo } from '../lib/reativo.js'
import { E, naFaixa, duracaoTurno } from '../lib/escala.js'
import { paraMontar, emProgressoDiv, alparDiv, b2bMultiNoAlpar, semTela, carrinhos, carrinhosEcom, duracao } from '../lib/manhattan.js'
import { metaAjustada } from '../lib/metaHora.js'
import { useAgora } from '../lib/tempo.js'
import Sparkline from './Sparkline.jsx'
import Icone from './Icone.jsx'
import DisponivelMontar from './DisponivelMontar.jsx'
import TarefasMontar from './TarefasMontar.jsx'
import { herda, cl } from '../lib/escopo.js'
import './VisaoGeral.escopo.css'

const JANELA_PICKERS_MIN = 15
// Ritmo de referência do picker do ECOM por andar (pç/picker/h) pra prever a limpeza da tela
const REF_ANDAR_ECOM = { MT: 70, M1: 70, M2: 140, M3: 140 }
const NOME = { FTW: 'Footwear', 'APP/HDW': 'Apparel', ECOM: 'E-commerce' }
const CORES = {
  claro: { FTW: '#2a78d6', 'APP/HDW': '#eb6834', ECOM: '#1baf7a' },
  escuro: { FTW: '#3987e5', 'APP/HDW': '#d95926', ECOM: '#199e70' },
}
const COR_BYORDER = '#c98500'
const COR_PERSONA = '#0f8b8d'
const ROTULOS = HOURS.map((h) => h + 'h')
const HORAS_T2 = ['19', '20', '21']
const fmt = (v) => Math.round(v || 0).toLocaleString('pt-BR')
const fmtPct = (p) => (p == null ? '—' : Math.round(p * 100) + '%')
const horaMinBR = (t) => t.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':').map(Number)
function previsaoLimpa(falta, porHoraBase) {
  if (!(porHoraBase > 0) || falta <= 0) return null
  let t = new Date()
  let resta = falta
  for (let i = 0; i < 12; i++) {
    const [h, m] = horaMinBR(t)
    if (h === 6) return null
    const porHora = porHoraBase * (h === 0 ? 0.5 : 1)
    const minResta = 60 - m
    if ((porHora * minResta) / 60 >= resta) return new Date(t.getTime() + (resta / porHora) * 3600000)
    resta -= (porHora * minResta) / 60
    t = new Date(t.getTime() + minResta * 60000)
  }
  return null
}

export default function VisaoGeral(props) {
  const {
    semMeta = false,
    fases = false,
    divs,
    hourly,
    tarefas = {},
    tarefasAtualizado = null,
    emProgresso = null,
    held = null,
    persona = null,
    metaByorder = 0,
    byorder = null,
    alpar = null,
    multiB2b = [],
    extras = null,
    containerSize = null,
    ultimoBip = {},
    laborHora = {},
    meiaHora = {},
    escuro = false,
    aoVivo = false,
    ultimaMudanca = '—',
    turnoTexto = '—',
    coletor = null,
    soDetalhes = false,
    verPrioridades = false,
    abrePrioridades = false,
    onIr,
  } = props
  useReativo(metas)
  const agora = useAgora()
  const cor = (d) => CORES[escuro ? 'escuro' : 'claro'][d]
  const COR_MONTAR = escuro ? '#9085e9' : '#6250d6'
  const COR_PROGRESSO = escuro ? '#d55181' : '#e87ba4'
  const COR_ALPAR = escuro ? '#4cc7a4' : '#16967a'
  const COR_PRONTAS = escuro ? '#3fa7d6' : '#2b8cc4'
  const COR_PRIO = escuro ? '#519ced' : '#2370cd'
  const TRILHO_PRIO = escuro ? '#0e3d7e' : '#cce3fd'

  const carrinhosRows = carrinhos(containerSize)
  // Pickers do Ecom em cada andar: último bip (de qualquer divisão) no Ecom daquele andar nos últimos 15 min
  const ultimo = new Map()
  for (const [div, ops] of Object.entries(ultimoBip || {}))
    for (const [op, x] of Object.entries(ops || {})) {
      const t = x && x.ultimo ? Date.parse(x.ultimo) : NaN
      if (isNaN(t)) continue
      const a = ultimo.get(op)
      if (!a || t > a.t) ultimo.set(op, { div, andar: x.andar || '', t })
    }
  const pickersEcom = {}
  for (const p of ultimo.values()) if (p.div === 'ECOM' && p.andar && Math.max(agora, Date.now()) - p.t <= JANELA_PICKERS_MIN * 60000) pickersEcom[p.andar] = (pickersEcom[p.andar] || 0) + 1
  const ordemA = ['MT', 'M1', 'M2', 'M3']
  const carrinhosEcomRows = carrinhosEcom(tarefas)
  for (const andar of ordemA) if (pickersEcom[andar] && !carrinhosEcomRows.some((r) => r.andar === andar)) carrinhosEcomRows.push({ andar, amarelo: 0, azul: 0, carrinhos: 0 })
  carrinhosEcomRows.sort((a, b) => ordemA.indexOf(a.andar) - ordemA.indexOf(b.andar))

  const pecasEcom = {}
  for (const a of ordemA) {
    const montar = ['B2C', 'PP'].reduce((s, tipo) => s + (Number(((tarefas[tipo] || {})[a] || {}).pecas) || 0), 0)
    pecasEcom[a] = { montar, progresso: 0 }
  }
  const b2cEp = emProgresso && emProgresso.lados && emProgresso.lados.B2C
  if (b2cEp) {
    for (const [a, v] of Object.entries(b2cEp.andares || {})) if (pecasEcom[a]) pecasEcom[a].progresso += Number(v && v.faltam) || 0
    for (const t of b2cEp.lista || []) {
      if (!/byorder|_per(_m)?$/i.test(t.transacao || '')) continue
      const ands = (Array.isArray(t.andares) ? t.andares : []).filter((a) => pecasEcom[a])
      for (const a of ands) pecasEcom[a].progresso -= (Number(t.faltam) || 0) / ands.length
    }
  }
  for (const a of Object.keys(pecasEcom)) {
    pecasEcom[a].progresso = Math.max(0, Math.round(pecasEcom[a].progresso))
    pecasEcom[a].total = pecasEcom[a].montar + pecasEcom[a].progresso
  }
  function tempoEcom(andar) {
    const p = pecasEcom[andar] || { montar: 0, progresso: 0, total: 0 }
    const n = pickersEcom[andar] || 0
    const ritmo = REF_ANDAR_ECOM[andar] || 120
    const conta = `${fmt(p.total)} pç (${fmt(p.montar)} para montar + ${fmt(p.progresso)} nos carrinhos em andamento) ÷ (${n} pickers × ${fmt(ritmo)} pç/picker/h, referência do andar); janta rende metade`
    if (!p.total) return { txt: 'nada na tela', conta }
    if (!n) return { txt: 'sem picker', conta }
    const fim = previsaoLimpa(p.total, n * ritmo)
    if (!fim) return { txt: 'não limpa até 06h', conta }
    const min = Math.max(1, Math.round((fim - Date.now()) / 60000))
    const hhmm = fim.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
    return { txt: `≈ ${duracao(min / 60)} (${hhmm})`, conta }
  }

  // Prioridades por andar (resumo da lista colada na tela Prioridades)
  const [prio, setPrio] = useState(null)
  const ligaPrio = verPrioridades && !semMeta && !soDetalhes
  useEffect(() => {
    if (!ligaPrio) return
    const ler = async () => {
      try {
        const r = await fetch('/api/prioridades/resumo')
        if (r.ok) setPrio(await r.json())
      } catch (e) {}
    }
    ler()
    const t = setInterval(ler, 60000)
    return () => clearInterval(t)
  }, [ligaPrio])
  const prioAndares = ((prio && prio.andares) || []).filter((a) => a.total > 0).map((a) => ({ ...a, pct: a.feitas / a.total }))
  const prioT = prioAndares.reduce((s, a) => s + a.total, 0)
  const prioF = prioAndares.reduce((s, a) => s + a.feitas, 0)
  const prioTotal = { total: prioT, feitas: prioF, pct: prioT ? prioF / prioT : null }
  const prioIso = prioAndares.length && prio && prio.verificado_em
  const prioHora = prioIso ? new Date(prioIso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''

  const containerHora = (() => {
    const iso = containerSize && containerSize.atualizado_em
    if (!iso) return ''
    const d = new Date(iso)
    return isNaN(d) ? '' : d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
  })()

  // Quanto do turno já passou
  const [hh, mm] = new Date(agora).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':').map(Number)
  const relogio = { h: String(hh).padStart(2, '0'), min: hh * 60 + mm }
  const fracTurno = (() => {
    const dur = duracaoTurno()
    return naFaixa(relogio.min, E.inicio * 60, E.fim * 60) ? ((relogio.min - E.inicio * 60 + 1440) % 1440) / dur : 1
  })()
  const fase = fases ? { id: relogio.min >= 19 * 60 && relogio.min < 22 * 60 ? 'T2' : 'T3' } : null
  const blocos = divs.map((d) => {
    const p = hourly[d] || {}
    let t2 = 0
    let t3 = 0
    for (const h of HOURS) {
      const v = Number(p[h]) || 0
      if (HORAS_T2.includes(h)) t2 += v
      else t3 += v
    }
    return { d, nome: NOME[d] || d, t2, t3 }
  })
  const resumo = divs.map((d) => {
    const porHora = HOURS.map((h) => {
      const v = (hourly[d] || {})[h]
      return v == null || v === '' ? null : Number(v)
    })
    const feito = porHora.reduce((a, v) => a + (v || 0), 0)
    const meta = semMeta ? 0 : readMeta(d)
    const pct = meta ? feito / meta : null
    const noRitmo = meta ? feito >= meta * fracTurno : null
    const hd = Object.fromEntries(HOURS.map((h, i) => [h, porHora[i] || 0]))
    const aj = meta ? metaAjustada(hd, meta, relogio.h) : {}
    const metaHora = HOURS.map((h) => (aj[h] == null ? null : Math.round(aj[h])))
    return { d, nome: NOME[d] || d, porHora, feito, meta, pct, noRitmo, cor: cor(d), metaHora }
  })

  // Disponível × falta pra meta
  const disponivel = (() => {
    const jb = b2bMultiNoAlpar(tarefas, alpar, multiB2b)
    const montar = paraMontar(jb.tarefas)
    const alp = alparDiv(jb.alpar)
    const byo = paraMontar({}, byorder)
    const prog = emProgressoDiv(emProgresso)
    const hold = paraMontar((held && held.tipos) || {})
    const ep = emProgresso || {}
    const fal = (x) => (x && Number(x.faltam)) || 0
    const gB2C = (ep.lados && ep.lados.B2C && ep.lados.B2C.grupos) || {}
    const tiraEcom = fal(gB2C.byorder) + fal(gB2C.persona)
    const gTodos = ep.grupos || {}
    const lados = ep.lados || {}
    const ladoDe = { FTW: 'FOOTWEAR', 'APP/HDW': 'APPAREL', ECOM: 'B2C' }
    const gmB2C = (lados.B2C && lados.B2C.grupos_montadas) || {}
    const gmTodos = ep.grupos_montadas || {}
    const linhas = resumo.map((r) => {
      const m = montar[r.d].total
      const p = prog[r.d].total - (r.d === 'ECOM' ? tiraEcom : 0)
      const h = hold[r.d].total
      const lado = lados[ladoDe[r.d]] || {}
      const pr = fal(lado.montadas) - (r.d === 'ECOM' ? fal(gmB2C.byorder) + fal(gmB2C.persona) : 0)
      const al = (alp[r.d] && alp[r.d].total) || 0
      const disp = m + al + p + pr + h
      const falta = r.meta && !semMeta ? Math.max(r.meta - r.feito, 0) : null
      return { d: r.d, nome: r.nome, montar: m, alpar: al, progresso: p, prontas: pr, held: h, byorder: 0, disp, falta, saldo: falta == null ? null : disp - falta }
    })
    const soma = (o) => Object.values(o).reduce((t, x) => t + (x.total || 0), 0)
    const b = soma(byo)
    const pe = persona ? soma(paraMontar({}, persona)) : 0
    const pb = fal(gTodos.byorder)
    const feitoBy = (extras && extras.byorder && Number(extras.byorder.pecas)) || 0
    const faltaBy = !semMeta && metaByorder > 0 ? Math.max(metaByorder - feitoBy, 0) : null
    const pp = fal(gTodos.persona)
    if (byorder) {
      const pr = fal(gmTodos.byorder)
      const disp = b + pb + pr
      linhas.push({ d: 'BYORDER', nome: 'BY ORDER', montar: b, progresso: pb, prontas: pr, held: 0, disp, falta: faltaBy, saldo: faltaBy == null ? null : disp - faltaBy, extra: true })
    }
    if (persona) {
      const pr = fal(gmTodos.persona)
      linhas.push({ d: 'PERSONA', nome: 'Persona', montar: pe, progresso: pp, prontas: pr, held: 0, disp: pe + pp + pr, falta: null, saldo: null, extra: true })
    }
    const max = Math.max(1, ...linhas.map((l) => Math.max(l.disp, l.falta || 0)))
    return { linhas, max }
  })()
  const feitoByorder = (extras && extras.byorder && Number(extras.byorder.pecas)) || 0
  const temDisponivel = Object.keys(tarefas || {}).length > 0 || !!emProgresso

  // Sem tela
  const horaAtual = HOURS.includes(relogio.h) ? relogio.h : null
  const perdasL = divs.map((d) => ({ ...semTela(d, { laborHora, meiaHora, producao: hourly[d] || {}, horaAtual }), nome: NOME[d] || d }))
  const perdas = {
    linhas: perdasL,
    maxMin: Math.max(1, ...perdasL.map((l) => l.minSem)),
    maxPecas: Math.max(1, ...perdasL.map((l) => l.perdidas)),
    registrado: perdasL.some((l) => l.registrado),
    totalMin: perdasL.reduce((s, l) => s + l.minSem, 0),
    totalPecas: perdasL.reduce((s, l) => s + l.perdidas, 0),
  }

  const jan = useRef(null)
  const [erroJanela, setErroJanela] = useState('')
  function abrirJanela() {
    if (jan.current && !jan.current.closed) return jan.current.focus()
    jan.current = abrirQuarto('/?janela=detalhes', 'detalhes-janela', 'cima-direita')
    setErroJanela(jan.current ? '' : 'O navegador bloqueou a janela nova: permita pop-ups deste site e clique de novo.')
    if (jan.current) jan.current.focus()
  }
  const raiz = useRef(null)
  useEncaixe(raiz, () => soDetalhes, 'detalhes')
  const ir = (x) => onIr && onIr(x)

  const extrasEcom = (titBulk, titBy, titPer) =>
    extras && (
      <div className="nota-ecom extras-ecom">
        <span title={titBulk}>
          BULK: <b>{fmt(extras.bulk && extras.bulk.pecas)}</b>
        </span>
        <span title={titBy}>
          BYOrder: <b>{fmt(extras.byorder && extras.byorder.pecas)}</b>
        </span>
        {extras.persona && (
          <span title={titPer}>
            Persona: <b>{fmt(extras.persona.pecas)}</b>
          </span>
        )}
      </div>
    )

  return (
    <div {...herda(props)} ref={raiz} className={cl('vg', { janela: soDetalhes })}>
      {!soDetalhes && (
        <>
          <h2 className="sec">Resumo do turno</h2>
          {fase && (
            <p className="aviso-fase">
              <span className={cl({ atual: fase.id === 'T2' })}>
                <b>19h às 22h</b> =
                {blocos.map((b, i) => (
                  <Fragment key={b.d}>
                    {i ? ' ·' : ''} {b.nome} <b>{fmt(b.t2)}</b>
                  </Fragment>
                ))}
              </span>
              <span className={cl({ atual: fase.id === 'T3' })}>
                <b>22h às 06h</b> =
                {blocos.map((b, i) => (
                  <Fragment key={b.d}>
                    {i ? ' ·' : ''} {b.nome} <b>{fmt(b.t3)}</b>
                  </Fragment>
                ))}
              </span>
            </p>
          )}
          <div className="grid-cards">
            {resumo.map((r) => (
              <div key={r.d} className="card stat">
                <div className="stat-top">
                  <span className="stat-tit">{r.nome}</span>
                  {semMeta ? (
                    <span></span>
                  ) : r.pct == null ? (
                    <span className="chip">sem meta</span>
                  ) : (
                    <span className={cl('chip', r.noRitmo ? 'ok' : 'bad')}>
                      <Icone nome={r.noRitmo ? 'sobe' : 'desce'} tam={14} />
                      {fmtPct(r.pct)}
                    </span>
                  )}
                </div>
                <div className="stat-val">{fmt(r.feito)}</div>
                <div className="stat-sub">
                  {semMeta ? 'peças no turno' : `peças · meta ${r.meta ? fmt(r.meta) : '—'}`}
                  {r.noRitmo != null && ` · ${r.noRitmo ? 'no ritmo' : 'abaixo do ritmo'}`}
                </div>
                {semMeta &&
                  r.d === 'ECOM' &&
                  extrasEcom(
                    'Transação Adidas_Pick_Cart_B2C_Bulk (22h às 06h): já somada no total do E-commerce',
                    'Peças bipadas nas PICK que vieram de WRPICK BY ORDER (22h às 06h): já fazem parte do picking do E-commerce',
                    'Peças bipadas no Pick to Cart em tote P... (Persona, 22h às 06h)',
                  )}
                <Sparkline
                  values={r.porHora}
                  meta={r.meta ? r.metaHora : null}
                  labels={ROTULOS}
                  color={r.cor}
                  height={52}
                  corte={fase ? HORAS_T2.length : 0}
                  trechos={['19h–22h', '22h–06h']}
                  eixo
                  className="sp-eixo"
                />
              </div>
            ))}
          </div>
        </>
      )}

      <div className="sec-linha">
        <h2 className="sec">
          Detalhes
          {soDetalhes && (
            <small className="sec-hora">
              {' '}
              · {turnoTexto} · atualizado {ultimaMudanca}
            </small>
          )}
        </h2>
        {!soDetalhes && (
          <button type="button" className="btn-janela" title="Abre uma janela à parte só com o Disponível × falta, a Meta por divisão e os Carrinhos para montar" onClick={abrirJanela}>
            <Icone nome="blocos" tam={14} />
            Abrir em janela
          </button>
        )}
      </div>
      {erroJanela && !soDetalhes && <p className="erro-jan">⚠ {erroJanela}</p>}
      <div className="grid-2">
        <div className="card">
          <div className="card-tit">{semMeta ? 'Disponível para bipar' : 'Disponível × falta para a meta'}</div>
          <div className="card-sub">
            Peças para montar + o que falta terminar nos pick carts (em progresso) + peças em carrinhos montados + tarefas em Held
            {!semMeta && ', contra o que falta bipar pra bater a meta'}. BY ORDER e Persona em barras próprias
          </div>
          <div className="legenda">
            <span>
              <i style={{ background: COR_MONTAR }}></i>Para montar
            </span>
            {alpar && (
              <span>
                <i style={{ background: COR_ALPAR }}></i>Alpar
              </span>
            )}
            <span>
              <i style={{ background: COR_PROGRESSO }}></i>Em progresso (pick carts)
            </span>
            <span>
              <i style={{ background: COR_PRONTAS }}></i>Peças em carrinhos montados
            </span>
            <span>
              <i className="held-leg"></i>Held
            </span>
            {!semMeta && (
              <span>
                <i className="tick-leg"></i>Falta para a meta
              </span>
            )}
          </div>
          {!temDisponivel ? (
            <p className="vazio-txt">Aguardando o coletor (banco).</p>
          ) : (
            <ul className="disp">
              {disponivel.linhas.map((l) => (
                <li key={l.d}>
                  <div className="disp-top">
                    <span className="disp-nome">
                      <i style={{ background: l.d === 'BYORDER' ? COR_BYORDER : l.d === 'PERSONA' ? COR_PERSONA : cor(l.d) }}></i>
                      {l.nome}
                    </span>
                    <span className="disp-txt">
                      <b>{fmt(l.disp)}</b> disponíveis
                      {l.falta != null ? (
                        <>
                          {' '}
                          · falta <b>{fmt(l.falta)}</b> pra meta · <span className={l.saldo >= 0 ? 'pos' : 'neg'}>{l.saldo >= 0 ? 'sobra ' + fmt(l.saldo) : 'faltam ' + fmt(-l.saldo) + ' de tela'}</span>
                        </>
                      ) : (
                        !l.extra && !semMeta && ' · sem meta'
                      )}
                    </span>
                  </div>
                  <div className="disp-trilho">
                    <div className="disp-barra">
                      <span className="seg-m" style={{ width: (l.montar / disponivel.max) * 100 + '%', background: COR_MONTAR }} title={`Para montar: ${fmt(l.montar)} peças`}></span>
                      {l.alpar > 0 && <span className="seg-p" style={{ width: (l.alpar / disponivel.max) * 100 + '%', background: COR_ALPAR }} title={'Alpar para montar: ' + fmt(l.alpar) + ' peças'}></span>}
                      <span className="seg-p" style={{ width: (l.progresso / disponivel.max) * 100 + '%', background: COR_PROGRESSO }} title={`Em progresso (falta terminar): ${fmt(l.progresso)} peças`}></span>
                      {l.prontas > 0 && (
                        <span className="seg-p" style={{ width: (l.prontas / disponivel.max) * 100 + '%', background: COR_PRONTAS }} title={`Peças em carrinhos montados: ${fmt(l.prontas)} peças`}></span>
                      )}
                      {l.held > 0 && <span className="seg-h" style={{ width: (l.held / disponivel.max) * 100 + '%' }} title={`Em Held: ${fmt(l.held)} peças`}></span>}
                    </div>
                    {l.falta != null && <span className="tick" style={{ left: `calc(${(l.falta / disponivel.max) * 100}% - 1px)` }} title={`Falta para a meta: ${fmt(l.falta)} peças`}></span>}
                  </div>
                  {!l.extra ? (
                    <div className="disp-num">
                      {fmt(l.montar)} para montar{l.d !== 'ECOM' && alpar && ` · ${fmt(l.alpar)} Alpar`} · {fmt(l.progresso)} em progresso · {fmt(l.prontas)} peças em carrinhos montados · {fmt(l.held)} em Held
                    </div>
                  ) : (
                    <div className="disp-num">
                      {fmt(l.montar)} para montar · {fmt(l.progresso)} em progresso · {fmt(l.prontas)} peças em carrinhos montados
                    </div>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>

        <div className="col-dir">
          {!semMeta && (
            <div className="card">
              <div className="card-tit">Meta por divisão</div>
              <div className="card-sub">Feito no turno em relação à meta</div>
              <ul className="metas">
                {resumo.map((r) => (
                  <li key={r.d}>
                    <div className="meta-lin">
                      <span className="meta-nome">
                        <i style={{ background: r.cor }}></i>
                        {r.nome}
                      </span>
                      <span className="meta-pct">{fmtPct(r.pct)}</span>
                    </div>
                    <div className="barra" role="progressbar" aria-valuenow={Math.round((r.pct || 0) * 100)} aria-valuemin="0" aria-valuemax="100">
                      <span style={{ width: Math.min(100, (r.pct || 0) * 100) + '%', background: r.cor }}></span>
                    </div>
                    <div className="meta-num">
                      {fmt(r.feito)} de {r.meta ? fmt(r.meta) : '—'}
                    </div>
                    {r.d === 'ECOM' &&
                      extrasEcom(
                        'Transação Adidas_Pick_Cart_B2C_Bulk: já somada no total do E-commerce',
                        'Peças bipadas nas PICK que vieram de WRPICK BY ORDER: já fazem parte do picking do E-commerce',
                        'Peças bipadas no Pick to Cart em tote P... (Persona): fora da meta',
                      )}
                  </li>
                ))}
                {metaByorder > 0 && (
                  <li>
                    <div className="meta-lin">
                      <span className="meta-nome">
                        <i style={{ background: COR_BYORDER }}></i>BY ORDER <small className="dim">(controle)</small>
                      </span>
                      <span className="meta-pct">{fmtPct(feitoByorder / metaByorder)}</span>
                    </div>
                    <div className="barra" role="progressbar" aria-valuenow={Math.round((feitoByorder / metaByorder) * 100)} aria-valuemin="0" aria-valuemax="100">
                      <span style={{ width: Math.min(100, (feitoByorder / metaByorder) * 100) + '%', background: COR_BYORDER }}></span>
                    </div>
                    <div className="meta-num">
                      {fmt(feitoByorder)} de {fmt(metaByorder)}
                    </div>
                  </li>
                )}
              </ul>
              {!soDetalhes && (
                <button type="button" className="btn-sec largo" onClick={() => ir('analise')}>
                  Abrir análise completa
                </button>
              )}
            </div>
          )}
          {ligaPrio && (
            <div className="card">
              <div className="card-tit">Prioridades por andar</div>
              <div className="card-sub">
                Tarefas da lista de prioridades já completadas (canceladas fora da conta)
                {prioHora && ` · verificado às ${prioHora}`}
              </div>
              {!prioAndares.length ? (
                <p className="vazio-txt">Nenhuma lista de prioridades colada.</p>
              ) : (
                <>
                  <div className="prio-total">
                    <span className="big">{fmtPct(prioTotal.pct)}</span>
                    <span className="meta-num">
                      {prioTotal.feitas} de {prioTotal.total} no andar todo
                    </span>
                  </div>
                  <ul className="metas">
                    {prioAndares.map((a) => (
                      <li key={a.andar} title={`${a.andar}: ${a.feitas} completadas · ${a.prog} em andamento · ${a.ready} em Ready · ${a.total - a.feitas - a.prog - a.ready} outras`}>
                        <div className="meta-lin">
                          <span className="meta-nome">{a.andar}</span>
                          <span className="meta-pct">{fmtPct(a.pct)}</span>
                        </div>
                        <div
                          className="barra"
                          style={{ background: TRILHO_PRIO }}
                          role="progressbar"
                          aria-label={`Prioridades completadas no ${a.andar}`}
                          aria-valuenow={Math.round(a.pct * 100)}
                          aria-valuemin="0"
                          aria-valuemax="100"
                        >
                          <span style={{ width: a.pct * 100 + '%', background: COR_PRIO }}></span>
                        </div>
                        <div className="meta-num">
                          {a.feitas} de {a.total} · {a.prog} em andamento · {a.ready} em Ready
                        </div>
                      </li>
                    ))}
                  </ul>
                </>
              )}
              {abrePrioridades && (
                <button type="button" className="btn-sec largo" onClick={() => ir('prioridades')}>
                  Abrir prioridades
                </button>
              )}
            </div>
          )}
          {!soDetalhes && (
            <div className="card">
              <div className="card-tit">Status</div>
              <div className="card-sub">Servidor local e coletor do banco</div>
              <ul className="status">
                <li>
                  <span className={cl('st-ic', aoVivo ? 'ok' : 'warn')}>
                    <Icone nome="atualizar" tam={18} />
                  </span>
                  <div>
                    <b>Servidor local {aoVivo ? 'respondendo' : 'conectando…'}</b>
                    <small>Última mudança às {ultimaMudanca}</small>
                  </div>
                </li>
                {coletor && (
                  <li>
                    <span className={cl('st-ic', coletor.ok ? 'ok' : 'bad')}>
                      <Icone nome="sistema" tam={18} />
                    </span>
                    <div>
                      <b>Coletor do banco</b>
                      <small>{coletor.texto}</small>
                    </div>
                  </li>
                )}
              </ul>
            </div>
          )}
        </div>
      </div>

      {semMeta && (
        <div className="card">
          <div className="card-tit">Disponível · para montar + pick carts</div>
          <div className="card-sub">Peças prontas para montar + o que falta terminar nas tarefas em andamento (pick carts), por divisão e andar</div>
          <DisponivelMontar divs={divs} tarefas={tarefas} byorder={byorder} emProgresso={emProgresso} alpar={alpar} multiB2b={multiB2b} temDados={!!(tarefasAtualizado || (emProgresso && emProgresso.atualizado_em))} />
        </div>
      )}
      {semMeta && <TarefasMontar tarefas={tarefas} alpar={alpar} byorder={byorder} multiB2b={multiB2b} tarefasAtualizado={tarefasAtualizado || ''} />}

      <div className="card card-carrinhos">
        <div className="card-tit">Carrinhos para montar · por andar</div>
        <div className="card-sub">
          B2B + ALPAR: caixas das tarefas para montar (Container size{containerHora && `, ${containerHora}`}); por carrinho, caixa 01 e 1.2 = 6, caixa 02 e 03 = 9, caixa 05 = 12, e a sobra vira
          mais um carrinho. E-commerce: cada tarefa é um tote (Regular = amarelo, PP = azul), 6 por carrinho.
        </div>
        <div className="carrinhos-grupo">
          <div className="carrinhos-tit">B2B + ALPAR</div>
          {!containerSize ? (
            <p className="vazio">⏳ Aguardando o Container size do coletor</p>
          ) : !carrinhosRows.length ? (
            <p className="vazio">Sem tarefas B2B/ALPAR para montar agora.</p>
          ) : (
            <div className="carrinhos">
              {carrinhosRows.map((r) => (
                <div key={r.andar} className="carrinho">
                  <span className="lbl">{r.andar}</span>
                  <span className="v">{fmt(r.carrinhos)}</span>
                </div>
              ))}
            </div>
          )}
        </div>
        <div className="carrinhos-grupo">
          <div className="carrinhos-tit">E-commerce</div>
          {!carrinhosEcomRows.length ? (
            <p className="vazio">Sem tarefas de E-commerce para montar agora.</p>
          ) : (
            <div className="carrinhos">
              {carrinhosEcomRows.map((r) => {
                const te = tempoEcom(r.andar)
                return (
                  <div key={r.andar} className="carrinho-col">
                    <div className="carrinho">
                      <span className="lbl">{r.andar}</span>
                      <span className="v">{fmt(r.carrinhos)}</span>
                      <span className="totes">
                        <span>
                          <i className="tote amarelo"></i>
                          {fmt(r.amarelo)} amarelo{r.amarelo === 1 ? '' : 's'}
                        </span>
                        <span>
                          <i className="tote azul"></i>
                          {fmt(r.azul)} azu{r.azul === 1 ? 'l' : 'is'}
                        </span>
                      </span>
                    </div>
                    <div className="carrinho pickers-ecom" title={`Pickers com o último bip no Ecom do ${r.andar} nos últimos ${JANELA_PICKERS_MIN} min`}>
                      <span className="lbl">Pickers Ecom</span>
                      <span className="v">{fmt(pickersEcom[r.andar] || 0)}</span>
                    </div>
                    <div className="carrinho pickers-ecom" title={`Limpar a tela do ECOM no ${r.andar}: ${te.conta}`}>
                      <span className="lbl">Para limpar</span>
                      <span className="v tempo">{te.txt}</span>
                    </div>
                  </div>
                )
              })}
            </div>
          )}
        </div>
      </div>

      {!semMeta && !soDetalhes && (
        <div className="card">
          <div className="card-tit">Sem tela · tempo perdido × peças perdidas</div>
          <div className="card-sub">
            Conta do minuto em que as tarefas para montar chegam a zero (nenhuma tarefa para montar). Peças perdidas = operadores do bloco de 30 min × peças/pessoa/h ÷ 60 × minutos sem tela
            (detalhe de 15 min na Análise).
            {perdas.registrado && (
              <>
                {' '}
                No turno: <b>{duracao(perdas.totalMin / 60)}</b> sem tela, ≈ <b>{fmt(perdas.totalPecas)}</b> peças.
              </>
            )}
          </div>
          {!perdas.registrado ? (
            <p className="vazio-txt">Sem registro de tela neste turno ainda.</p>
          ) : (
            <div className="perdas">
              <div>
                <div className="perdas-tit">Tempo sem tela</div>
                {perdas.linhas.map((l) => (
                  <div key={l.div} className="hbar">
                    <span className="hbar-nome">{l.nome}</span>
                    <span className="hbar-trilho">
                      <span style={{ width: (l.minSem / perdas.maxMin) * 100 + '%', background: cor(l.div) }} title={`${l.nome}: ${l.minSem} min sem tela`}></span>
                    </span>
                    <span className="hbar-v">{l.minSem ? duracao(l.minSem / 60) : '—'}</span>
                  </div>
                ))}
              </div>
              <div>
                <div className="perdas-tit">Peças perdidas (estimado)</div>
                {perdas.linhas.map((l) => (
                  <div key={l.div} className="hbar">
                    <span className="hbar-nome">{l.nome}</span>
                    <span className="hbar-trilho">
                      <span style={{ width: (l.perdidas / perdas.maxPecas) * 100 + '%', background: cor(l.div) }} title={`${l.nome}: ≈ ${fmt(l.perdidas)} peças`}></span>
                    </span>
                    <span className="hbar-v">{l.perdidas ? fmt(l.perdidas) : '—'}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
