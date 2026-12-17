// Aba "Produtividade": o cartaz "Produtividade hora a hora" por divisão (iframe produtividade.html),
// pronto pra baixar como imagem. Fonte: o hora a hora do banco (ao vivo no turno do App, ou o botão
// "Puxar do banco" pra qualquer turno). Também aceita colar (Ctrl+V) a tabela copiada do Power BI
// (texto): ela só confere com o banco quando o banco tem o turno. Ao colar (ou corrigir), o Top 10
// hora a hora é acertado (/api/produtividade/sincronizar). Versão local: sem leitura de foto por IA e
// sem envio por WhatsApp.
import { useEffect, useReducer, useRef } from 'react'
import { FAIXAS_PADRAO, CHAVE_FAIXAS } from '../lib/faixas.js'
import { E, ESCALA, turnoAtual } from '../lib/escala.js'
import { useUltimo } from '../lib/ganchos.js'
import { herda, cl } from '../lib/escopo.js'
import './Produtividade.escopo.css'

const DIVS = [
  { id: 'APP/HDW', nome: 'Apparel', cor: 'roxo' },
  { id: 'FTW', nome: 'Footwear', cor: 'azul' },
  { id: 'ECOM', nome: 'E-commerce', cor: 'rosa' },
]
// Horas em volta do turno, na ordem dele (T3: 18h … 07h; T1: 02h … 16h)
const ORDEM = Array.from({ length: E.horas.length + 6 }, (_, i) => String((E.inicio + 20 + i) % 24).padStart(2, '0'))
const ordenarHoras = (hs) =>
  [...new Set(hs)].sort((a, b) => ORDEM.indexOf(a) + 100 * (ORDEM.indexOf(a) < 0) - (ORDEM.indexOf(b) + 100 * (ORDEM.indexOf(b) < 0)) || a.localeCompare(b))
const CHAVE = 'painel-t3-produtividade' + (ESCALA === 'T3' ? '' : '-' + ESCALA)
let faixasConhecidas = { ...FAIXAS_PADRAO }
try {
  faixasConhecidas = { ...faixasConhecidas, ...JSON.parse(localStorage.getItem(CHAVE_FAIXAS) || '{}') }
} catch (e) {}
const ftwErrada = (f) => Array.isArray(f) && f.length && f[0].max === 129
if (ftwErrada(faixasConhecidas.FTW)) faixasConhecidas.FTW = FAIXAS_PADRAO.FTW

// Tabela copiada do Power BI (Ctrl+C na matriz): colunas separadas por TAB (ou 4 espaços)
function lerTexto(txt) {
  const linhas = String(txt || '')
    .split(/\r?\n/)
    .filter((l) => l.trim())
  if (linhas.length < 2) return null
  const sep = linhas.some((l) => l.includes('\t')) ? /\t/ : / {4}/
  const cel = (l) => l.split(sep).map((c) => c.trim())
  const cab = cel(linhas[0])
  const iHoras = cab.map((c, i) => (/^\d{1,2}$/.test(c) ? i : -1)).filter((i) => i > 0)
  const iTotal = cab.findIndex((c) => /^total$/i.test(c))
  if (!iHoras.length || iTotal < 0) return null
  const horas = iHoras.map((i) => cab[i].padStart(2, '0'))
  const n = (c) => (c == null || c === '' ? null : Number(c.replace(/[.,\s]/g, '')))
  const out = { horas, usuarios: [], faixas: [], totais_hora: [], total_geral: null, qtde_users: null, media_hh: null, atualizado: '' }
  for (const l of linhas.slice(1)) {
    const c = cel(l)
    const nome = c[0] || ''
    if (!nome || /^user$/i.test(nome)) continue
    if (/^total$/i.test(nome)) {
      out.totais_hora = iHoras.map((i) => n(c[i]))
      out.total_geral = n(c[iTotal])
      continue
    }
    const celulas = []
    iHoras.forEach((i, k) => {
      const v = n(c[i])
      if (v != null && !isNaN(v)) celulas.push({ hora: horas[k], valor: v })
    })
    out.usuarios.push({ user: nome, celulas, total: n(c[iTotal]) })
  }
  if (!out.usuarios.length) return null
  out.qtde_users = out.usuarios.length
  return out
}
function juntar(antes, lido, div) {
  const horasFoto = lido.horas.map((h) => String(h).replace(/\D/g, '').padStart(2, '0'))
  const d = antes ? JSON.parse(JSON.stringify(antes)) : { atualizado: '', horas: [], linhas: [], faixas: [], totaisHora: null, totalGeral: null, qtde: null, mediaHh: null }
  d.horas = ordenarHoras([...d.horas, ...horasFoto])
  for (const u of lido.usuarios) {
    const user = u.user.trim().toLowerCase()
    if (!user) continue
    let l = d.linhas.find((x) => x.user === user)
    if (!l) d.linhas.push((l = { user, valores: {}, total: null }))
    l.duvida = !!u.duvida
    for (const c of u.celulas || []) {
      const h = String(c.hora).replace(/\D/g, '').padStart(2, '0')
      if (c.valor != null && horasFoto.includes(h)) l.valores[h] = c.valor
    }
    if (u.total != null) l.total = u.total
  }
  d.linhas.sort((a, b) => (b.total || 0) - (a.total || 0))
  if (lido.faixas && lido.faixas.length) d.faixas = lido.faixas
  else if (!d.faixas.length && faixasConhecidas[div]) d.faixas = faixasConhecidas[div]
  if (lido.totais_hora && lido.totais_hora.length) {
    d.totaisHora = d.totaisHora || {}
    horasFoto.forEach((h, i) => {
      if (lido.totais_hora[i] != null) d.totaisHora[h] = lido.totais_hora[i]
    })
  }
  if (lido.total_geral != null) d.totalGeral = lido.total_geral
  if (lido.qtde_users != null) d.qtde = lido.qtde_users
  if (lido.media_hh != null) d.mediaHh = lido.media_hh
  if (lido.atualizado) d.atualizado = lido.atualizado
  return d
}
const soma = (l, horas) => horas.reduce((s, h) => s + (Number(l.valores[h]) || 0), 0)
// Soma das horas ≠ Total: a diferença vai pra última hora em que o picker bipou
function acertarTotais(d) {
  for (const l of d.linhas) {
    l.duvida = false
    if (l.total == null) continue
    const dif = l.total - soma(l, d.horas)
    if (!dif) continue
    l.ajuste = (l.ajuste || 0) + dif
    const comPeca = d.horas.filter((h) => Number(l.valores[h]) > 0)
    if (dif > 0) {
      const h = comPeca.length ? comPeca[comPeca.length - 1] : d.horas[d.horas.length - 1]
      l.valores[h] = (Number(l.valores[h]) || 0) + dif
    } else {
      let falta = -dif
      for (const h of comPeca.reverse()) {
        const tira = Math.min(Number(l.valores[h]), falta)
        l.valores[h] = Number(l.valores[h]) - tira
        if (!l.valores[h]) delete l.valores[h]
        falta -= tira
        if (!falta) break
      }
    }
  }
}
const problemas = (d) => (d ? d.linhas.filter((l) => l.duvida || (l.total != null && soma(l, d.horas) !== l.total)) : [])
const TOLERANCIA = (v) => Math.max(5, Math.round(v * 0.02))
const ENVIO_AO_VIVO = 3 * 60 * 1000
const ATUALIZA_SEG = 60
const quandoTxt = (d) => new Date(d).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
const horaTxt = (ms) => (ms ? new Date(ms).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', second: '2-digit' }) : '')
const fmt = (n) => (n == null ? '—' : Number(n).toLocaleString('pt-BR'))
const totalDiv = (d) => (d.fonte === 'manhattan' && d.totalGeral != null ? d.totalGeral : (d.linhas || []).reduce((t, l) => t + (l.total != null ? Number(l.total) || 0 : soma(l, d.horas)), 0))

export default function Produtividade(props) {
  const { manhattanHora = {}, turno = '', producao = null, janela = false, divInicial = '', children } = props
  const [ver, redesenhar] = useReducer((x) => x + 1, 0)
  const vivo = useUltimo({ manhattanHora, turno, producao, janela })
  const raiz = useRef(null)
  const s = useRef(null)
  if (!s.current) {
    const dataTurno = turnoAtual()
    const estado = Object.fromEntries(DIVS.map((d) => [d.id, { erro: '', dados: null, conferir: false, sinc: null }]))
    try {
      const salvo = JSON.parse(localStorage.getItem(CHAVE) || 'null')
      if (salvo && salvo.dataTurno === dataTurno) {
        for (const d of DIVS) if (salvo.dados && salvo.dados[d.id]) estado[d.id].dados = salvo.dados[d.id]
        if (estado.FTW.dados && ftwErrada(estado.FTW.dados.faixas)) estado.FTW.dados.faixas = FAIXAS_PADRAO.FTW
      }
    } catch (e) {}
    s.current = {
      estado,
      dataTurno,
      dataAuto: dataTurno,
      ativa: 'APP/HDW',
      puxando: false,
      puxarMsg: '',
      alturas: {},
      baixando: {},
      quadros: {},
      prontos: {},
      janelas: {},
      timersSinc: {},
      timersAoVivo: {},
      divJanela: DIVS.some((d) => d.id === divInicial) ? divInicial : DIVS[0].id,
      ultimaLeitura: 0,
      faltam: ATUALIZA_SEG,
    }
  }
  const e = s.current
  const est = e.estado
  const dataTexto = (() => {
    if (!e.dataTurno) return ''
    const [a, m, d] = e.dataTurno.split('-')
    return `${d}/${m}/${a}`
  })()

  // ---------- Top 10 hora a hora ----------
  function mexeu(div) {
    if (vivo.current.janela) return
    clearTimeout(e.timersSinc[div])
    e.timersSinc[div] = setTimeout(() => sincronizar(div), 1200)
  }
  async function sincronizar(div) {
    const x = est[div]
    const d = x.dados
    if (!d || !d.linhas.length) return
    if (!e.dataTurno) {
      x.sinc = { estado: 'conferir', msg: 'Preencha a data do turno pra ajustar o Top 10.' }
      return redesenhar()
    }
    x.sinc = { estado: 'enviando', msg: 'Ajustando o Top 10 hora a hora…' }
    redesenhar()
    try {
      const r = await fetch('/api/produtividade/sincronizar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ divisao: div, data_turno: e.dataTurno, horas: d.horas, linhas: d.linhas.map((l) => ({ user: l.user, valores: l.valores })) }),
      })
      const j = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      let msg = j.ajustados ? `✔ Top 10 hora a hora = Top 10 da tabela (${j.ajustados} operador${j.ajustados > 1 ? 'es' : ''})` : '✔ Nenhum operador na tabela'
      if (j.naoAchados && j.naoAchados.length) msg += ` · saíram da grade: ${j.naoAchados.join(', ')}`
      x.sinc = { estado: 'ok', msg }
      window.dispatchEvent(new Event('t3-recarregar'))
    } catch (err) {
      x.sinc = { estado: 'erro', msg: 'Não ajustei o Top 10: ' + (err.message || err) }
    }
    redesenhar()
  }

  // ---------- Banco: hora a hora (manhattan_hora) ----------
  function totalDaDivisao(div, viaBanco) {
    const v = vivo.current
    const p = e.dataTurno === v.turno && v.producao ? v.producao[div] : viaBanco
    if (!p) return null
    const r = {}
    for (const h of E.horas) if (Number(p[h]) > 0) r[h] = Number(p[h])
    return Object.keys(r).length ? r : null
  }
  function montarManhattan(div, ops, atualizado, viaBanco = null) {
    const conferencia = est[div].dados && est[div].dados.fonte === 'manhattan' ? est[div].dados.conferencia : null
    const usuarios = []
    const totHora = {}
    for (const [user, horasOp] of Object.entries(ops || {})) {
      const celulas = Object.entries(horasOp)
        .filter(([, v]) => v > 0)
        .map(([hora, valor]) => ({ hora, valor }))
      if (!celulas.length) continue
      for (const c of celulas) totHora[c.hora] = (totHora[c.hora] || 0) + c.valor
      usuarios.push({ user, celulas, total: celulas.reduce((t, c) => t + c.valor, 0) })
    }
    if (!usuarios.length) return false
    const daDiv = totalDaDivisao(div, viaBanco)
    const horas = ordenarHoras([...Object.keys(totHora), ...Object.keys(daDiv || {})])
    const lido = {
      horas,
      usuarios,
      faixas: [],
      totais_hora: horas.map((h) => (daDiv ? daDiv[h] || 0 : totHora[h])),
      total_geral: daDiv ? Object.values(daDiv).reduce((t, v) => t + v, 0) : usuarios.reduce((t, u) => t + u.total, 0),
      qtde_users: usuarios.length,
      media_hh: null,
      atualizado,
    }
    const x = est[div]
    x.erro = ''
    x.dados = juntar(null, lido, div)
    x.dados.fonte = 'manhattan'
    if (conferencia) x.dados.conferencia = conferencia
    acertarTotais(x.dados)
    return true
  }
  function horaEmAndamento() {
    if (e.dataTurno !== turnoAtual()) return null
    const h = new Date().toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', hour12: false }).slice(0, 2)
    return ORDEM.includes(h) ? h : null
  }
  function conferirManhattan(div, lido) {
    const v = vivo.current
    if (!v.turno || e.dataTurno !== v.turno) return null
    const ops = v.manhattanHora[div] || {}
    if (!Object.keys(ops).length) return null
    const porNome = Object.fromEntries(Object.entries(ops).map(([k, x]) => [k.trim().toLowerCase(), x]))
    const aberta = horaEmAndamento()
    const horas = lido.horas.map((h) => String(h).replace(/\D/g, '').padStart(2, '0')).filter((h) => h !== aberta)
    const difs = []
    let celulas = 0
    for (const u of lido.usuarios) {
      const user = u.user.trim().toLowerCase()
      if (!user) continue
      const m = porNome[user]
      const pbi = {}
      for (const c of u.celulas || []) pbi[String(c.hora).replace(/\D/g, '').padStart(2, '0')] = Number(c.valor) || 0
      for (const h of horas) {
        const a = pbi[h] || 0
        const b = m ? Number(m[h]) || 0 : 0
        if (!a && !b) continue
        celulas++
        if (Math.abs(a - b) > TOLERANCIA(Math.max(a, b))) difs.push(`${user} ${h}h: Power BI ${a} × banco ${b}`)
      }
    }
    if (!celulas) return null
    return difs.length
      ? { ok: false, msg: `Power BI ≠ banco em ${difs.length} de ${celulas} células: ficou o banco ao vivo. ${difs.slice(0, 4).join(' · ')}${difs.length > 4 ? ' …' : ''}` }
      : { ok: true, msg: `✔ Power BI confere com o banco (${celulas} células): ficou o banco ao vivo, e é ele que vai pro Top 10.` }
  }
  function aplicarPowerBi(div, lido) {
    const x = est[div]
    const conf = conferirManhattan(div, lido)
    if (conf) {
      montarManhattan(div, vivo.current.manhattanHora[div], 'banco, ao vivo (' + quandoTxt(Date.now()) + ')')
      x.dados.conferencia = conf
    } else {
      x.dados = juntar(x.dados && x.dados.fonte === 'manhattan' ? null : x.dados, lido, div)
      delete x.dados.conferencia
      acertarTotais(x.dados)
    }
    redesenhar()
    mexeu(div)
  }
  const noTurnoAgora = () => e.dataTurno === turnoAtual() && [...E.horas, String(E.fim).padStart(2, '0')].includes(horaEmAndamento())
  function agendarAoVivo(div) {
    if (e.timersAoVivo[div]) return
    e.timersAoVivo[div] = setTimeout(() => {
      e.timersAoVivo[div] = null
      const d = est[div].dados
      if (d && d.fonte === 'manhattan' && noTurnoAgora()) mexeu(div)
    }, ENVIO_AO_VIVO)
  }
  async function puxarManhattan() {
    if (!e.dataTurno) return
    e.puxando = true
    e.puxarMsg = ''
    redesenhar()
    try {
      const q = `escala=${ESCALA}&data_turno=${e.dataTurno}`
      const r = await fetch('/api/manhattan-hora?' + q)
      const j = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      const prod = {}
      {
        const r2 = await fetch('/api/producao-hora?' + q)
        const j2 = await r2.json().catch(() => ({}))
        for (const x of j2.linhas || []) (prod[x.divisao] ||= {})[x.hora] = x.pecas
      }
      let achou = 0
      for (const d of DIVS) {
        const ops = {}
        for (const x of (j.linhas || []).filter((x) => x.divisao === d.id)) (ops[x.operador] ||= {})[x.hora] = x.pecas
        if (!montarManhattan(d.id, ops, 'banco, ' + quandoTxt(Date.now()), prod[d.id])) continue
        achou++
        mexeu(d.id)
      }
      e.puxarMsg = achou ? '' : `O banco ainda não tem dados do turno de ${dataTexto} (o coletor está rodando?).`
    } catch (err) {
      e.puxarMsg = 'Não puxei do banco: ' + (err.message || err)
    } finally {
      e.puxando = false
      redesenhar()
    }
  }
  function limpar(div) {
    est[div] = { erro: '', dados: null, conferir: false, sinc: null }
  }
  function setData(v) {
    const mudou = v !== e.dataTurno
    e.dataTurno = v
    if (mudou) {
      if (janela) DIVS.forEach((d) => limpar(d.id))
      else DIVS.forEach((d) => est[d.id].sinc && mexeu(d.id))
    }
    redesenhar()
  }

  // ---------- Cartaz (um iframe por divisão) ----------
  function enviar(div) {
    const f = e.quadros[div]
    const d = est[div].dados
    if (!d) return
    const info = DIVS.find((x) => x.id === div)
    const prod = JSON.parse(JSON.stringify({ ...d, nome: info.nome, cor: info.cor, dataTurno: dataTexto, turno: E.nome }))
    if (janela) {
      const i = DIVS.findIndex((x) => x.id === div)
      prod.anterior = DIVS[(i + DIVS.length - 1) % DIVS.length].nome
      prod.proxima = DIVS[(i + 1) % DIVS.length].nome
    }
    if (f && e.prontos[div]) f.contentWindow.postMessage({ prod }, '*')
    const w = e.janelas[div]
    if (w && !w.closed) {
      const com = DIVS.filter((x) => est[x.id].dados)
      const i = com.findIndex((x) => x.id === div)
      const viz = (p) => (com.length > 1 && i >= 0 ? com[(i + p + com.length) % com.length].nome : '')
      w.postMessage({ prod: { ...prod, anterior: viz(-1), proxima: viz(1) } }, '*')
    }
  }
  function navegarJanela(w, div, passo) {
    const com = DIVS.filter((x) => est[x.id].dados)
    const i = com.findIndex((x) => x.id === div)
    if (com.length < 2 || i < 0) return
    const nova = com[(i + passo + com.length) % com.length].id
    if (e.janelas[div] === w) delete e.janelas[div]
    e.janelas[nova] = w
    enviar(nova)
  }
  function janelaMeio() {
    const w = Math.round(screen.availWidth * 0.85)
    const h = Math.round(screen.availHeight * 0.85)
    const x = (screen.availLeft || 0) + Math.round((screen.availWidth - w) / 2)
    const y = (screen.availTop || 0) + Math.round((screen.availHeight - h) / 2)
    return `popup,width=${w},height=${h},left=${x},top=${y}`
  }
  function abrirJanela(div) {
    if (!est[div].dados) return
    const w = e.janelas[div]
    if (w && !w.closed) {
      w.focus()
      return enviar(div)
    }
    const nova = window.open('/?' + new URLSearchParams({ janela: 'produtividade', div }), 'produtividade-' + div, janelaMeio())
    if (!nova) {
      est[div].erro = 'O navegador bloqueou a janela nova: permita pop-ups deste site e clique de novo.'
      return redesenhar()
    }
    for (const k of Object.keys(e.janelas)) if (e.janelas[k] === nova) delete e.janelas[k]
    e.janelas[div] = nova
  }
  function baixar(div) {
    const info = DIVS.find((x) => x.id === div)
    e.baixando[div] = true
    redesenhar()
    e.quadros[div].contentWindow.postMessage({ baixar: `produtividade-${info.nome.toLowerCase()}-${e.dataTurno || 'turno'}.png` }, '*')
  }
  function registrar(div, el) {
    if (!el) return
    if (e.quadros[div] !== el) e.prontos[div] = false
    e.quadros[div] = el
  }
  function passarDiv(passo) {
    const i = DIVS.findIndex((d) => d.id === e.divJanela)
    e.divJanela = DIVS[(i + passo + DIVS.length) % DIVS.length].id
    try {
      history.replaceState(null, '', '/?' + new URLSearchParams({ janela: 'produtividade', div: e.divJanela }))
    } catch (x) {}
    redesenhar()
  }
  async function atualizarJanela() {
    if (e.puxando) return
    await puxarManhattan()
    e.ultimaLeitura = Date.now()
    e.faltam = ATUALIZA_SEG
    redesenhar()
  }

  // Funções novas a cada render: os ouvintes chamam a mais nova
  const fn = useUltimo({ enviar, navegarJanela, passarDiv, aplicarPowerBi, atualizarJanela, redesenhar })

  // Guarda as tabelas no navegador (só a aba, não a janela à parte)
  useEffect(() => {
    if (janela) return
    try {
      localStorage.setItem(CHAVE, JSON.stringify({ dataTurno: e.dataTurno, dados: Object.fromEntries(DIVS.map((d) => [d.id, est[d.id].dados])) }))
    } catch (x) {}
  })
  // Cartaz atualizado a cada mudança
  useEffect(() => {
    DIVS.forEach((d) => enviar(d.id))
  })
  // Banco ao vivo: só no turno que o App está mostrando
  const chaveVivo = JSON.stringify([manhattanHora, producao, turno, e.dataTurno])
  useEffect(() => {
    if (!turno || e.dataTurno !== turno) return
    let mudou = false
    for (const d of DIVS) {
      const x = est[d.id]
      if (x.dados && x.dados.fonte !== 'manhattan') continue
      const antes = x.dados && JSON.stringify([x.dados.linhas, x.dados.totalGeral])
      if (!montarManhattan(d.id, manhattanHora[d.id] || {}, 'banco, ao vivo (' + quandoTxt(Date.now()) + ')')) continue
      if (JSON.stringify([x.dados.linhas, x.dados.totalGeral]) !== antes) {
        mudou = true
        if (noTurnoAgora()) agendarAoVivo(d.id)
      }
    }
    if (mudou) redesenhar()
  }, [chaveVivo]) // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    // Virada do turno: acompanha, a não ser que tenha trocado a data a mão
    const tVirada = setInterval(() => {
      const t = turnoAtual()
      if (t !== e.dataAuto) {
        if (e.dataTurno === e.dataAuto) setData(t)
        e.dataAuto = t
      }
    }, 60 * 1000)
    function aoColar(ev) {
      if (!raiz.current || raiz.current.offsetParent === null) return
      if (/^(INPUT|TEXTAREA)$/.test(ev.target && ev.target.tagName)) return
      const lido = lerTexto(ev.clipboardData && ev.clipboardData.getData('text/plain'))
      if (!lido) return
      ev.preventDefault()
      est[e.ativa].erro = ''
      if (!e.dataTurno) e.dataTurno = turnoAtual()
      fn.current.aplicarPowerBi(e.ativa, lido)
    }
    function aoMensagem(ev) {
      const daJanela = Object.keys(e.janelas).find((k) => e.janelas[k] && e.janelas[k] === ev.source)
      if (daJanela) {
        if (ev.data && ev.data.prodPronto) fn.current.enviar(daJanela)
        if (ev.data && ev.data.prodNavegar) fn.current.navegarJanela(e.janelas[daJanela], daJanela, ev.data.prodNavegar > 0 ? 1 : -1)
        return
      }
      const div = Object.keys(e.quadros).find((k) => e.quadros[k] && e.quadros[k].contentWindow === ev.source)
      if (!div || !ev.data) return
      if (janela && ev.data.prodNavegar) return fn.current.passarDiv(ev.data.prodNavegar > 0 ? 1 : -1)
      if (ev.data.prodPronto) {
        e.prontos[div] = true
        fn.current.enviar(div)
      }
      if (ev.data.prodAltura) {
        e.alturas[div] = ev.data.prodAltura
        fn.current.redesenhar()
      }
      if ('prodBaixado' in ev.data) {
        e.baixando[div] = false
        if (!ev.data.prodBaixado) est[div].erro = 'Não gerei a imagem: ' + ev.data.erro
        fn.current.redesenhar()
      }
    }
    function teclasJanela(ev) {
      if (ev.key === 'ArrowLeft') fn.current.passarDiv(-1)
      if (ev.key === 'ArrowRight') fn.current.passarDiv(1)
    }
    let tJanela = null
    if (!janela) addEventListener('paste', aoColar)
    addEventListener('message', aoMensagem)
    if (janela) {
      addEventListener('keydown', teclasJanela)
      fn.current.atualizarJanela()
      tJanela = setInterval(() => {
        if (--e.faltam <= 0) fn.current.atualizarJanela()
        else fn.current.redesenhar()
      }, 1000)
    }
    return () => {
      clearInterval(tVirada)
      clearInterval(tJanela)
      removeEventListener('paste', aoColar)
      removeEventListener('message', aoMensagem)
      removeEventListener('keydown', teclasJanela)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const infoJanela = DIVS.find((d) => d.id === e.divJanela)
  useEffect(() => {
    if (janela) document.title = 'Produtividade · ' + infoJanela.nome
  }, [janela, infoJanela.nome])

  if (janela)
    return (
      <div {...herda(props)} className="prod-janela">
        {est[e.divJanela].dados ? (
          <iframe key={e.divJanela} ref={(el) => registrar(e.divJanela, el)} src="produtividade.html?janela=1" allow="fullscreen" allowFullScreen title={'Produtividade ' + infoJanela.nome}></iframe>
        ) : (
          <div className="pj-vazio">
            <b>{infoJanela.nome}</b>
            <p>{e.puxarMsg || (e.ultimaLeitura ? `O banco ainda não tem ${infoJanela.nome} neste turno.` : 'Carregando…')}</p>
            <p className="hint">Tento de novo em {e.faltam}s · ◀ ▶ trocam a divisão</p>
            <div>
              <button type="button" className="btn sec" onClick={() => passarDiv(-1)}>
                ◀
              </button>
              <button type="button" className="btn sec" onClick={() => passarDiv(1)}>
                ▶
              </button>
            </div>
          </div>
        )}
        <button type="button" className="pj-status" disabled={e.puxando} title="Atualiza sozinha a cada minuto. Clique para atualizar agora." onClick={atualizarJanela}>
          {e.puxando ? '⟳ Atualizando…' : e.ultimaLeitura ? `⟳ ${horaTxt(e.ultimaLeitura).slice(0, 5)} · ${e.faltam}s` : '⟳ Carregando…'}
        </button>
      </div>
    )

  return (
    <div {...herda(props)} ref={raiz} className="prod-aba" style={props.style} data-ver={ver}>
      <div className="panel barra">
        {children}
        <div className="barra-dir">
          <label className="data">
            Turno {E.nome} de
            <input value={e.dataTurno} onChange={(ev) => setData(ev.target.value)} type="date" />
          </label>
          <button type="button" className="btn" disabled={e.puxando || !e.dataTurno} onClick={puxarManhattan} title="Preenche as 3 divisões com o hora a hora do banco (Activity Tracking)">
            {e.puxando ? 'Puxando…' : '⟳ Puxar do banco'}
          </button>
        </div>
      </div>
      {e.puxarMsg && <p className="erro puxar-msg">{e.puxarMsg}</p>}
      <p className="hint">Para conferir com o Power BI: escolha a divisão (clique no card) e cole (Ctrl+V) a tabela copiada da matriz.</p>

      <div className="cards-div">
        {DIVS.map((d) => {
          const x = est[d.id]
          return (
            <button
              key={d.id}
              type="button"
              className={cl('card-div', d.cor, { on: e.ativa === d.id })}
              title={x.dados ? 'Abrir o cartaz de ' + d.nome + ' numa janela à parte (atualiza sozinha a cada minuto)' : 'Sem dados: use Puxar do banco ou cole a tabela'}
              onClick={() => {
                e.ativa = d.id
                if (x.dados) abrirJanela(d.id)
                else redesenhar()
              }}
            >
              <span className="cd-topo">
                <b>{d.nome}</b>
                {x.dados && (
                  <span className="cd-n">
                    {x.dados.linhas.length}
                    <small> pickers</small>
                  </span>
                )}
                <span className="cd-abrir">⤢</span>
              </span>
              {x.dados ? (
                <span className="cd-info">
                  {fmt(totalDiv(x.dados))} peças · {x.dados.fonte === 'manhattan' ? 'banco' : 'Power BI'}
                  {x.dados.atualizado ? ' ' + x.dados.atualizado : ''}
                </span>
              ) : (
                <span className="cd-info">Sem dados ainda</span>
              )}
              {x.erro && <span className="cd-erro">{x.erro}</span>}
            </button>
          )
        })}
      </div>

      {DIVS.map((d) => {
        const x = est[d.id]
        if (!x.dados) return null
        const dd = x.dados
        const nProb = problemas(dd).length
        return (
          <section key={d.id} className="panel resultado">
            <div className="res-cab">
              <h3>
                <span className={cl('key', d.cor)}></span>
                {d.nome}
              </h3>
              <span className="hint">{dd.atualizado ? (dd.fonte === 'manhattan' ? '' : 'Power BI ') + dd.atualizado : ''}</span>
              <div className="spacer"></div>
              <button
                type="button"
                className="btn sec"
                onClick={() => {
                  x.conferir = !x.conferir
                  redesenhar()
                }}
              >
                {x.conferir ? 'Fechar números' : 'Conferir números'}
                {nProb > 0 && <span className="bolinha">{nProb}</span>}
              </button>
              <button type="button" className="btn sec" disabled={e.baixando[d.id]} onClick={() => baixar(d.id)}>
                {e.baixando[d.id] ? 'Gerando…' : '⬇ Baixar imagem'}
              </button>
              <button
                type="button"
                className="btn sec"
                title="Tira a tabela desta divisão"
                onClick={() => {
                  limpar(d.id)
                  redesenhar()
                }}
              >
                Limpar
              </button>
            </div>
            {x.sinc && <p className={cl('envio', { erro: x.sinc.estado === 'erro' })}>{x.sinc.msg}</p>}
            {dd.conferencia && <p className={cl('envio', { erro: !dd.conferencia.ok })}>{dd.conferencia.msg}</p>}

            {x.conferir && (
              <div className="conferir">
                <p className="ajuda">
                  Quando a soma das horas não batia com o Total, a diferença foi pra última hora em que o picker bipou (linhas em amarelo). Se quiser, corrija aqui: o cartaz e o Top 10
                  atualizam sozinhos.
                </p>
                <div className="scroll-x">
                  <table className="edit">
                    <thead>
                      <tr>
                        <th>Picker</th>
                        {dd.horas.map((h) => (
                          <th key={h}>{h}h</th>
                        ))}
                        <th>Total</th>
                        <th>Soma</th>
                        <th></th>
                      </tr>
                    </thead>
                    <tbody>
                      {dd.linhas.map((l) => (
                        <tr
                          key={l.user}
                          className={cl({ ruim: l.duvida || (l.total != null && soma(l, dd.horas) !== l.total), acertada: l.ajuste })}
                          title={l.ajuste ? `Acertado na última hora: ${l.ajuste > 0 ? '+' : ''}${l.ajuste}` : ''}
                        >
                          <td className="u">{l.user}</td>
                          {dd.horas.map((h) => (
                            <td key={h}>
                              <input
                                defaultValue={l.valores[h] ?? ''}
                                key={h + ':' + (l.valores[h] ?? '')}
                                inputMode="numeric"
                                onBlur={(ev) => {
                                  const txt = ev.target.value
                                  l.duvida = false
                                  delete l.ajuste
                                  const n = String(txt).trim() === '' ? null : Math.max(0, Math.round(Number(String(txt).replace(/\D/g, ''))))
                                  if (n == null) delete l.valores[h]
                                  else l.valores[h] = n
                                  redesenhar()
                                  mexeu(d.id)
                                }}
                              />
                            </td>
                          ))}
                          <td>
                            <input
                              className="tot"
                              defaultValue={l.total ?? ''}
                              key={'t:' + (l.total ?? '')}
                              inputMode="numeric"
                              onBlur={(ev) => {
                                const txt = ev.target.value
                                l.duvida = false
                                l.total = String(txt).trim() === '' ? null : Math.max(0, Math.round(Number(String(txt).replace(/\D/g, ''))))
                                dd.linhas.sort((a, b) => (b.total || 0) - (a.total || 0))
                                redesenhar()
                                mexeu(d.id)
                              }}
                            />
                          </td>
                          <td className="num">{fmt(soma(l, dd.horas))}</td>
                          <td>
                            <button
                              type="button"
                              className="x"
                              title="Tirar esta linha"
                              onClick={() => {
                                dd.linhas.splice(dd.linhas.indexOf(l), 1)
                                redesenhar()
                                mexeu(d.id)
                              }}
                            >
                              ×
                            </button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            <div className="cartaz-prod">
              <iframe ref={(el) => registrar(d.id, el)} src="produtividade.html" title={'Produtividade ' + d.nome} style={{ height: (e.alturas[d.id] || 600) + 'px' }}></iframe>
            </div>
          </section>
        )
      })}
    </div>
  )
}
