// Tela "Prioridades": cola a lista de tarefas prioritárias (a tabela Status / Task / Source location do
// Manhattan, ou só as WRPICK separadas por vírgula) e acompanha o status de cada uma no banco, com a mesma
// busca do Monitorar (de 100 em 100). Um card por andar com Ready / Assigned / In Progress / Completed;
// quando tarefas mudam de status, um aviso por andar vai pro sino. A lista fica salva (/api/prioridades).
// Fica montada (escondida) pra seguir verificando em outra tela.
import { useEffect, useReducer, useRef, useState } from 'react'
import { pedirBusca } from '../lib/busca.js'
import { E } from '../lib/escala.js'
import { useUltimo } from '../lib/ganchos.js'
import Icone from './Icone.jsx'
import { herda, cl } from '../lib/escopo.js'
import './Prioridades.escopo.css'

const PARADO_MIN = 10
const ESQUECIDA_MIN = 30
const REPETE_MIN = 30
const INTERVALO = 3 * 60 * 1000
const RECENTE = 150 * 1000
const LOTE = 100
const ANDARES = ['MT', 'M1', 'M2', 'M3']
const ST = {
  ready: { rot: 'Ready', longo: 'Ready For Assignment', cls: 'ready' },
  assigned: { rot: 'Assigned', longo: 'Assigned', cls: 'assigned' },
  prog: { rot: 'In Progress', longo: 'In Progress', cls: 'progress' },
  feita: { rot: 'Completed', longo: 'Completed', cls: 'feita' },
  cancelada: { rot: 'Cancelada', longo: 'Cancelada', cls: 'cancelada' },
  nao: { rot: 'Não achada', longo: 'Não achada no banco', cls: 'nao' },
  '': { rot: 'Aguardando', longo: 'Aguardando a 1ª verificação', cls: 'nao' },
}
const ORDEM = ['prog', 'assigned', 'ready', '', 'nao', 'cancelada', 'feita']
const FINAL = (s) => s === 'feita' || s === 'cancelada'
function normStatus(txt) {
  const s = String(txt || '')
  if (/ready/i.test(s)) return 'ready'
  if (/progress/i.test(s)) return 'prog'
  if (/assign/i.test(s)) return 'assigned'
  if (/complet|closed|finish/i.test(s)) return 'feita'
  if (/cancel/i.test(s)) return 'cancelada'
  return s ? 'nao' : ''
}
const andarDe = (local) => {
  const m = /(?:^|-)(M[T123])-/i.exec(String(local || ''))
  return m ? m[1].toUpperCase() : null
}
const hora = (iso) => (iso ? new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : '—')
async function carregar() {
  const r = await fetch('/api/prioridades')
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
  return j
}
function lerColado(txt) {
  const out = new Map()
  for (const linha of String(txt || '').toUpperCase().split(/\r?\n/)) {
    const ts = linha.match(/\b[A-Z]*PICK\d{5,}\b/g) || []
    const local = (linha.match(/\b(?:[A-Z]{2}-)?M[T123]-[0-9A-Z]+(?:-[0-9A-Z]+)*/) || [])[0] || null
    const cart = (linha.match(/\bCART[A-Z]*\d+\b/) || [])[0] || null
    const um = ts.length === 1
    for (const t of ts) if (!out.has(t)) out.set(t, { local: um ? local : null, carrinho: um ? cart : null, bruto: um ? normStatus(linha) : '' })
  }
  return out
}
function picksDe(t) {
  const self = /^PICK/i.test(t.tarefa) ? String(t.tarefa).toUpperCase() : null
  const m = new Map()
  for (const o of t.olpns || [])
    for (const p of o.picks || []) {
      const id = String(p.tarefa || '').toUpperCase()
      if (!id || (self && id !== self)) continue
      const x = m.get(id) || { tarefa: id, carrinho: p.carrinho || null, status: normStatus(p.status), usuario: p.usuario || null, totes: [] }
      for (const c of p.containers || []) if (!x.totes.includes(c) && x.totes.length < 12) x.totes.push(c)
      m.set(id, x)
    }
  if (self && !m.has(self) && t.carrinho) m.set(self, { tarefa: self, carrinho: t.carrinho, status: normStatus(t.status), usuario: t.usuario || null, totes: [] })
  return [...m.values()].slice(0, 4)
}
function ruasDaTarefa(t, andar, antes) {
  const l = Array.isArray(t.enderecos) ? t.enderecos : []
  const ruas = []
  for (const e of l) {
    const m = String(e || '').toUpperCase().match(/(?:^|-)(M[T123])-(\d+)/)
    if (!m || (andar && m[1] !== andar)) continue
    const r = Number(m[2])
    if (!ruas.includes(r)) ruas.push(r)
  }
  return ruas.length ? ruas.slice(0, 40) : antes || []
}
const crossDe = (t) => [...new Set((t.olpns || []).map((o) => o.cross_ref).filter(Boolean))].slice(0, 12)
const horaMin = (d) => d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false, hour: '2-digit', minute: '2-digit' })
const duracao = (min) => (min < 60 ? Math.round(min) + ' min' : Math.floor(min / 60) + 'h' + String(Math.round(min % 60)).padStart(2, '0'))
// Minutos sem bipar SEM contar a janta (1 h a partir de jantaH, Brasília)
function minSemBip(ultimo, agora, jantaH = 0) {
  const u = typeof ultimo === 'number' ? ultimo : Date.parse(ultimo instanceof Date ? ultimo.toISOString() : ultimo)
  const a = agora instanceof Date ? agora.getTime() : Number(agora)
  if (!(u > 0) || !(a > 0)) return null
  let min = (a - u) / 60000
  const d = new Date(a)
  const hoje = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), d.getUTCDate(), 3 + jantaH)
  for (const ini of [hoje - 86400000, hoje]) {
    const sobra = Math.min(a, ini + 3600000) - Math.max(u, ini)
    if (sobra > 0) min -= sobra / 60000
  }
  return Math.max(0, min)
}
const vazio = () => ({ total: 0, ready: 0, assigned: 0, prog: 0, feita: 0, cancelada: 0, nao: 0, '': 0 })
function blocos(lista) {
  const m = new Map()
  const usadas = new Set()
  for (const x of lista)
    for (const p of x.picks || []) {
      if (FINAL(p.status)) continue
      const b = m.get(p.tarefa) || { ...p, chave: p.tarefa, tarefas: [], cross: [] }
      if (!b.tarefas.includes(x.t)) b.tarefas.push(x.t)
      for (const c of x.cross || []) if (!b.cross.includes(c)) b.cross.push(c)
      if (!b.local && p.tarefa === x.t) b.local = x.local
      m.set(p.tarefa, b)
      usadas.add(x.t)
    }
  for (const x of lista)
    if ((x.status === 'prog' || x.status === 'assigned') && !usadas.has(x.t))
      m.set(x.t, { chave: x.t, tarefa: x.t, carrinho: x.carrinho, status: x.status, usuario: x.usuario, totes: [], tarefas: [], cross: x.cross || [], local: x.local, sozinha: true })
  const ord = { prog: 0, assigned: 1 }
  return { andamento: [...m.values()].sort((p, q) => (ord[p.status] ?? 2) - (ord[q.status] ?? 2)) }
}
const semAndar = (l) => String(l || '').replace(/^(?:[A-Z]{2}-)?M[T123]-/i, '') || '—'
const corPct = (p) => (p >= 100 ? 'verde' : p >= 50 ? 'amarelo' : 'vermelho')
const MAX_GRUPOS = 8
const ruaDe = (l) => {
  const m = String(l || '').toUpperCase().match(/(?:^|-)M[T123]-(\d+)/)
  return m ? Number(m[1]) : null
}
const RUA_PERTO = 1
const JUNTA = 0.5
const ruasDe = (x) => (Array.isArray(x.ruas) && x.ruas.length ? x.ruas : ruaDe(x.local) != null ? [ruaDe(x.local)] : [])
const bate = (a, b) => a.filter((r) => b.some((q) => Math.abs(q - r) <= RUA_PERTO)).length
function faixas(ruas) {
  const l = [...new Set(ruas)].sort((a, b) => a - b)
  const out = []
  for (const r of l) {
    const u = out[out.length - 1]
    if (u && r - u[1] <= 1) u[1] = r
    else out.push([r, r])
  }
  const txt = out.map(([a, b]) => (a === b ? String(a) : a + '–' + b))
  return txt.length > 6 ? txt.slice(0, 6).join(', ') + '…' : txt.join(', ')
}
function gruposRua(lista) {
  const grupos = lista.filter((x) => ruasDe(x).length).map((x) => ({ lista: [x], ruas: [...ruasDe(x)] }))
  const sem = lista.filter((x) => !ruasDe(x).length)
  for (;;) {
    let melhor = null
    for (let i = 0; i < grupos.length; i++)
      for (let j = i + 1; j < grupos.length; j++) {
        const [a, b] = grupos[i].ruas.length <= grupos[j].ruas.length ? [grupos[i].ruas, grupos[j].ruas] : [grupos[j].ruas, grupos[i].ruas]
        const nota = bate(a, b) / a.length
        if (nota >= JUNTA && (!melhor || nota > melhor.nota || (nota === melhor.nota && bate(a, b) > melhor.n))) melhor = { i, j, nota, n: bate(a, b) }
      }
    if (!melhor) break
    const g = grupos[melhor.i]
    const h = grupos[melhor.j]
    g.lista.push(...h.lista)
    for (const r of h.ruas) if (!g.ruas.includes(r)) g.ruas.push(r)
    grupos.splice(melhor.j, 1)
  }
  grupos.sort((a, b) => b.lista.length - a.lista.length || Math.min(...a.ruas) - Math.min(...b.ruas))
  for (const g of grupos) g.lista.sort((a, b) => Math.min(...ruasDe(a)) - Math.min(...ruasDe(b)) || String(a.local).localeCompare(String(b.local)))
  const comuns = (g) => g.ruas.filter((r) => g.lista.every((x) => ruasDe(x).some((q) => Math.abs(q - r) <= RUA_PERTO)))
  const out = grupos.map((g) => {
    const c = g.lista.length > 1 ? comuns(g) : []
    return { lista: g.lista, chave: g.lista[0].t, rot: (g.ruas.length > 1 ? 'Ruas ' : 'Rua ') + faixas(g.ruas), comuns: c.length ? faixas(c) : '' }
  })
  if (sem.length) out.push({ lista: sem, chave: 'sem', rot: 'Sem endereço', comuns: '' })
  return out.map((g) => ({
    ...g,
    copia: g.lista
      .filter((x) => /^WRPICK/.test(x.t))
      .map((x) => x.t)
      .join(','),
  }))
}
const dica = (x) =>
  [x.t, x.local, x.ruas && x.ruas.length > 1 && 'ruas ' + faixas(x.ruas), ST[x.status].longo, x.carrinho && 'pick cart ' + x.carrinho, x.usuario, x.mudou && 'mudou às ' + hora(x.mudou)]
    .filter(Boolean)
    .join(' · ')

export default function Prioridades(props) {
  const { ultimoBip = {}, soAvisos = false, onAviso, onAlerta, style } = props
  const [, redesenhar] = useReducer((x) => x + 1, 0)
  const s = useRef(null)
  if (!s.current) {
    let avisados = {}
    try {
      avisados = JSON.parse(localStorage.getItem('painel-prio-avisos') || '{}') || {}
    } catch (e) {}
    s.current = { tarefas: [], coladoEm: null, verificadoEm: null, buscando: false, progresso: '', avisados }
  }
  const e = s.current
  const vivo = useUltimo({ ultimoBip, soAvisos, onAviso, onAlerta })
  const [campo, setCampo] = useState('')
  const [erro, setErro] = useState('')
  const [filtro, setFiltro] = useState('')
  const [busca, setBusca] = useState('')
  const [copiado, setCopiado] = useState('')
  const [abertos, setAbertos] = useState({})

  async function salvar() {
    try {
      const r = await fetch('/api/prioridades', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tarefas: e.tarefas, colado_em: e.coladoEm, verificado_em: e.verificadoEm, so_status: vivo.current.soAvisos }),
      })
      if (!r.ok) throw new Error((await r.json().catch(() => ({}))).erro || 'erro ' + r.status)
    } catch (x) {
      setErro('Não salvei a lista: ' + (x.message || x))
    }
  }
  function aplicar(novas, avisar) {
    const antes = new Map(e.tarefas.map((x) => [x.t, x.status]))
    if (avisar) {
      const porAndar = {}
      for (const x of novas) {
        const de = antes.get(x.t)
        if (de == null || de === '' || de === x.status || !x.status) continue
        ;(porAndar[x.andar || '?'] = porAndar[x.andar || '?'] || []).push({ ...x, de })
      }
      for (const [andar, lista] of Object.entries(porAndar)) {
        const restam = novas.filter((x) => (x.andar || '?') === andar && !FINAL(x.status)).length
        vivo.current.onAviso && vivo.current.onAviso({ andar, mudancas: lista, restam })
      }
    }
    e.tarefas = novas
    redesenhar()
  }
  function adicionar(substituir) {
    const lidas = lerColado(campo)
    if (!lidas.size) return setErro('Não achei nenhuma tarefa (WRPICK… / PICK…) no que foi colado.')
    setErro('')
    const atuais = substituir ? new Map() : new Map(e.tarefas.map((x) => [x.t, x]))
    for (const [t, l] of lidas) {
      const x = atuais.get(t)
      if (x) {
        if (!x.local && l.local) atuais.set(t, { ...x, local: l.local, andar: x.andar || andarDe(l.local) })
      } else atuais.set(t, { t, local: l.local, andar: andarDe(l.local), status: '', bruto: l.bruto, usuario: null, carrinho: l.carrinho, mudou: null })
    }
    e.tarefas = [...atuais.values()].slice(0, 1000)
    if (substituir || !e.coladoEm) e.coladoEm = new Date().toISOString()
    setCampo('')
    redesenhar()
    salvar()
    verificar(true)
  }
  function limpar() {
    e.tarefas = []
    e.coladoEm = null
    e.verificadoEm = null
    redesenhar()
    salvar()
  }
  function remover(t) {
    e.tarefas = e.tarefas.filter((x) => x.t !== t)
    redesenhar()
    salvar()
  }
  async function verificar(forcar = false) {
    const so = vivo.current.soAvisos
    if (e.buscando || (!e.tarefas.length && !so) || document.visibilityState !== 'visible') return
    e.buscando = true
    redesenhar()
    try {
      if (!forcar || so) {
        const c = await carregar().catch(() => null)
        if (!forcar && c && c.verificado_em && Date.now() - Date.parse(c.verificado_em) < RECENTE && Array.isArray(c.tarefas)) {
          e.coladoEm = c.colado_em || e.coladoEm
          e.verificadoEm = c.verificado_em
          aplicar(c.tarefas, true)
          setErro('')
          return
        }
        if (so && c && Array.isArray(c.tarefas)) {
          e.coladoEm = c.colado_em || null
          aplicar(c.tarefas, true)
        }
      }
      if (!e.tarefas.length) return
      const abertas = e.tarefas.filter((x) => !FINAL(x.status)).map((x) => x.t)
      const achou = new Map()
      for (let i = 0; i < abertas.length; i += LOTE) {
        e.progresso = abertas.length > LOTE ? `${Math.min(i + LOTE, abertas.length)} de ${abertas.length}` : ''
        redesenhar()
        const r = await pedirBusca({ tipo: 'monitor', tarefas: abertas.slice(i, i + LOTE).join(',') })
        for (const t of (r.resposta && r.resposta.tarefas) || []) achou.set(String(t.tarefa).toUpperCase(), t)
      }
      const agora = new Date().toISOString()
      const novas = e.tarefas.map((x) => {
        const t = achou.get(x.t)
        if (!t) return x
        const status = t.achada && t.status ? normStatus(t.status) : 'nao'
        const local = x.local || t.origem || null
        return {
          ...x,
          local,
          andar: x.andar || andarDe(local),
          status,
          usuario: t.usuario || null,
          carrinho: t.carrinho || x.carrinho || null,
          picks: picksDe(t),
          cross: crossDe(t),
          ruas: ruasDaTarefa(t, x.andar || andarDe(local), x.ruas),
          mudou: status !== x.status ? agora : x.mudou,
        }
      })
      e.verificadoEm = agora
      aplicar(novas, true)
      setErro('')
      salvar()
      checarAvisos()
    } catch (x) {
      setErro(x.message || String(x))
    } finally {
      e.buscando = false
      e.progresso = ''
      redesenhar()
    }
  }
  function marcar(chave) {
    const lim = Date.now() - 12 * 3600000
    for (const [k, t] of Object.entries(e.avisados)) if (t < lim) delete e.avisados[k]
    e.avisados[chave] = Date.now()
    try {
      localStorage.setItem('painel-prio-avisos', JSON.stringify(e.avisados))
    } catch (x) {}
  }
  function ultimoDe(usuario) {
    const login = String(usuario || '').toLowerCase().split('@')[0].trim()
    if (!login) return null
    let ult = null
    for (const ops of Object.values(vivo.current.ultimoBip || {})) {
      const x = ops && ops[login]
      if (x && x.ultimo && (!ult || new Date(x.ultimo) > ult)) ult = new Date(x.ultimo)
    }
    return ult
  }
  function checarAvisos() {
    if (!e.tarefas.length) return
    const alerta = (a) => vivo.current.onAlerta && vivo.current.onAlerta(a)
    const agora = new Date()
    const hm = horaMin(agora)
    const hj = String(E.janta || 0).padStart(2, '0')
    const hv = String((E.janta || 0) + 1).padStart(2, '0')
    const janta = hm.startsWith(hj + ':') || (hm.startsWith(hv + ':') && Number(hm.slice(3)) < 20)
    if (!janta) {
      const vistos = new Set()
      for (const x of e.tarefas)
        for (const p of x.picks || []) {
          if (p.status !== 'prog' || !p.usuario || vistos.has(p.tarefa)) continue
          vistos.add(p.tarefa)
          const ult = ultimoDe(p.usuario)
          if (!ult) continue
          const min = minSemBip(ult, agora, E.janta || 0)
          if (min == null || min < PARADO_MIN || min > 120) continue
          const chave = 'prio-parado-' + p.tarefa + '-' + ult.toISOString()
          if (e.avisados[chave]) continue
          marcar(chave)
          const prios = e.tarefas.filter((y) => y.t !== p.tarefa && (y.picks || []).some((q) => q.tarefa === p.tarefa)).map((y) => y.t)
          alerta({
            chave,
            titulo: `Carrinho de prioridade parado: ${p.carrinho || p.tarefa} (${x.andar || '?'})`,
            texto: `${p.usuario} está sem bipar há ${duracao(min)} (último bip às ${horaMin(ult)}). Tarefa ${p.tarefa}${prios.length ? '; prioridades nele: ' + prios.join(', ') : ''}.`,
          })
        }
    }
    const porAndar = {}
    for (const x of e.tarefas) {
      if (x.status !== 'ready') continue
      const desde = Date.parse(x.mudou || e.coladoEm || '')
      if (!desde) continue
      const min = (agora - desde) / 60000
      if (min >= ESQUECIDA_MIN) (porAndar[x.andar || 'Sem andar'] ||= []).push({ x, min })
    }
    for (const [andar, l] of Object.entries(porAndar)) {
      const chave = 'prio-esquecida-' + andar
      if (e.avisados[chave] && Date.now() - e.avisados[chave] < REPETE_MIN * 60000) continue
      marcar(chave)
      l.sort((a, b) => b.min - a.min)
      alerta({
        chave: chave + '-' + Date.now(),
        titulo: `${andar}: ${l.length} prioridade${l.length === 1 ? '' : 's'} em Ready há mais de ${ESQUECIDA_MIN} min`,
        texto:
          `A mais antiga está há ${duracao(l[0].min)} sem montar. ` +
          l
            .slice(0, 6)
            .map((a) => a.x.t + (a.x.local ? ' (' + a.x.local + ')' : ''))
            .join(', ') +
          (l.length > 6 ? ' e mais ' + (l.length - 6) : '') +
          '.',
      })
    }
  }
  async function copiar(chave, texto) {
    try {
      await navigator.clipboard.writeText(texto)
    } catch (x) {
      const t = document.createElement('textarea')
      t.value = texto
      t.style.cssText = 'position:fixed;opacity:0'
      document.body.appendChild(t)
      t.select()
      try {
        document.execCommand('copy')
      } catch (x2) {}
      t.remove()
    }
    setCopiado(chave)
    setTimeout(() => setCopiado((c) => (c === chave ? '' : c)), 2000)
  }

  useEffect(() => {
    let timer = null
    let timerAvisos = null
    let vivoEf = true
    const aoVoltar = () => {
      if (document.visibilityState === 'visible' && (!e.verificadoEm || Date.now() - Date.parse(e.verificadoEm) > INTERVALO)) verificar()
    }
    ;(async () => {
      try {
        const c = await carregar()
        e.tarefas = Array.isArray(c.tarefas) ? c.tarefas : []
        e.coladoEm = c.colado_em || null
        e.verificadoEm = c.verificado_em || null
        redesenhar()
      } catch (x) {
        setErro('Não carreguei a lista: ' + (x.message || x))
      }
      if (!vivoEf) return
      verificar()
      timer = setInterval(() => verificar(), INTERVALO)
      timerAvisos = setInterval(checarAvisos, 60 * 1000)
    })()
    document.addEventListener('visibilitychange', aoVoltar)
    return () => {
      vivoEf = false
      clearInterval(timer)
      clearInterval(timerAvisos)
      document.removeEventListener('visibilitychange', aoVoltar)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  const { tarefas, coladoEm, verificadoEm, buscando, progresso } = e
  const q = busca.trim().toUpperCase()
  const por = {}
  for (const x of tarefas) {
    const a = x.andar || 'Sem andar'
    const c = (por[a] = por[a] || { andar: a, n: vazio(), lista: [] })
    c.n.total++
    c.n[x.status]++
    if (x.status === 'feita') continue
    if (filtro && x.status !== filtro) continue
    if (q && !x.t.includes(q) && !String(x.local || '').includes(q) && !String(x.carrinho || '').toUpperCase().includes(q) && !String(x.usuario || '').toUpperCase().includes(q)) continue
    c.lista.push(x)
  }
  const ordemA = [...ANDARES, 'Sem andar']
  const cards = Object.values(por)
    .sort((p, q2) => ordemA.indexOf(p.andar) - ordemA.indexOf(q2.andar))
    .map((c) => {
      const montar = c.lista.filter((x) => x.status === 'ready' || x.status === '' || x.status === 'nao')
      return {
        ...c,
        lista: c.lista.sort((p, q2) => ORDEM.indexOf(p.status) - ORDEM.indexOf(q2.status) || String(p.local || '').localeCompare(String(q2.local || ''))),
        ...blocos(c.lista),
        copia: tarefas
          .filter((x) => (x.andar || 'Sem andar') === c.andar && /^WRPICK/.test(x.t) && !FINAL(x.status))
          .map((x) => x.t)
          .join(','),
        montar,
        grupos: gruposRua(montar),
        feitas: c.lista.filter((x) => x.status === 'cancelada'),
        pct: c.n.total ? Math.round((100 * (c.n.feita + c.n.cancelada)) / c.n.total) : 0,
      }
    })
  const tot = vazio()
  for (const x of tarefas) {
    tot.total++
    tot[x.status]++
  }

  return (
    <div {...herda(props)} className="pri" style={style}>
      {soAvisos ? (
        <p className="hint">
          Lista de prioridades. O status é conferido no banco a cada 3 min; quando muda, o aviso vai pro sino. Também avisa carrinho de prioridade com o picker 10 min sem bipar e prioridade em
          Ready há mais de 30 min.
        </p>
      ) : (
        <p className="hint">
          Cole a lista de prioridades do jeito que vier: a tabela da tela Tasks do Manhattan (qualquer ordem de colunas, com ou sem Priority, Units, Transaction, Carrinho, Current user, linhas de
          andar no meio) ou só as tarefas separadas por vírgula. O status é conferido no banco a cada 3 min; quando muda, o aviso vai pro sino. Também avisa carrinho de prioridade com o picker 10
          min sem bipar e prioridade em Ready há mais de 30 min.
        </p>
      )}
      <form
        className="colar"
        onSubmit={(ev) => {
          ev.preventDefault()
          if (!soAvisos) adicionar(false)
        }}
      >
        {!soAvisos && (
          <textarea value={campo} onChange={(ev) => setCampo(ev.target.value)} rows="3" placeholder="Ex.: WRPICK0003895235, WRPICK0003895177, WRPICK0003894945  (ou cole a tabela inteira do Manhattan)"></textarea>
        )}
        <div className="botoes">
          {!soAvisos && (
            <button type="submit" className="b pri-b">
              Adicionar à lista
            </button>
          )}
          {!soAvisos && (
            <button type="button" className="b" disabled={!campo.trim()} title="Troca a lista inteira pela que você colou" onClick={() => adicionar(true)}>
              Substituir lista
            </button>
          )}
          <button type="button" className="b" disabled={buscando || !tarefas.length} onClick={() => verificar(true)}>
            ↻ Verificar agora
          </button>
          {!soAvisos && (
            <button type="button" className="b" disabled={!tarefas.length} onClick={limpar}>
              Limpar
            </button>
          )}
          {buscando ? (
            <span className="hint">consultando o banco{progresso ? ' (' + progresso + ')' : ''}…</span>
          ) : (
            verificadoEm && (
              <span className="hint">
                Banco lido às {hora(verificadoEm)}
                {coladoEm ? ' · lista colada às ' + hora(coladoEm) : ''}
              </span>
            )
          )}
        </div>
      </form>
      {erro && <p className="erro">⚠ {erro}</p>}

      {tarefas.length ? (
        <>
          <div className="filtros">
            <div className="seg" role="group" aria-label="Status">
              <button type="button" className={cl({ on: !filtro })} onClick={() => setFiltro('')}>
                Todas {tot.total - tot.feita}
              </button>
              {['ready', 'assigned', 'prog'].map((st) => (
                <button key={st} type="button" className={cl({ on: filtro === st })} onClick={() => setFiltro(st)}>
                  <i className={cl('dot', ST[st].cls)}></i>
                  {ST[st].rot} {tot[st]}
                </button>
              ))}
              {tot.nao > 0 && (
                <button type="button" className={cl({ on: filtro === 'nao' })} onClick={() => setFiltro('nao')}>
                  Não achadas {tot.nao}
                </button>
              )}
            </div>
            {tot.feita > 0 && (
              <span className="hint">
                <i className="dot feita"></i> {tot.feita} Completed (saíram da lista)
              </span>
            )}
            <input value={busca} onChange={(ev) => setBusca(ev.target.value)} type="search" className="busca" placeholder="Buscar tarefa, endereço, pick cart ou picker" aria-label="Buscar tarefa, endereço, pick cart ou picker" />
          </div>

          <div className="cards">
            {cards.map((c) => (
              <article key={c.andar} className={cl('card-b', { montado: c.pct === 100 })}>
                <header className="cb-topo">
                  <span className="cb-esq">
                    <b className="cb-tit">
                      {c.andar}{' '}
                      <small>
                        · {c.n.total} prioridade{c.n.total === 1 ? '' : 's'}
                      </small>
                    </b>
                    {c.copia && (
                      <button
                        type="button"
                        className={cl('b-copiar', { ok: copiado === c.andar })}
                        title={copiado === c.andar ? 'Copiado!' : 'Copiar as ' + c.copia.split(',').length + ' WRPICK abertas do ' + c.andar + ' (separadas por vírgula)'}
                        aria-label={'Copiar as WRPICK abertas do ' + c.andar}
                        onClick={() => copiar(c.andar, c.copia)}
                      >
                        {copiado === c.andar ? <span className="ok-txt">✓</span> : <Icone nome="copiar" tam={15} />}
                      </button>
                    )}
                  </span>
                  <span className={cl('hora', corPct(c.pct))} title="Concluídas (Completed) do total do andar">
                    {c.pct}% concluído
                  </span>
                </header>
                <div className="cb-andares">
                  <span className="st ready">Ready {c.n.ready}</span>
                  <span className="st assigned">Assigned {c.n.assigned}</span>
                  <span className="st progress">In Progress {c.n.prog}</span>
                  <span className="st feita">Completed {c.n.feita}</span>
                  {c.n[''] > 0 && <span className="st">Aguardando {c.n['']}</span>}
                  {c.n.nao > 0 && <span className="st">Não achadas {c.n.nao}</span>}
                  {c.n.cancelada > 0 && <span className="st">Canceladas {c.n.cancelada}</span>}
                  <span className={cl('tag', c.pct === 100 ? 'ok' : 'montar')}>{c.pct === 100 ? 'Tudo saiu' : c.n.ready ? c.n.ready + ' para montar' : 'Em andamento'}</span>
                </div>
                <div className="cb-corpo">
                  {c.andamento.map((b) => (
                    <div key={b.chave} className="cb-pick">
                      <div className="cb-campo">
                        <small>Pick cart</small>
                        {b.carrinho ? <span className="cart">{b.carrinho}</span> : <b>—</b>}
                      </div>
                      <div className="cb-campo c-user">
                        <small>Current user</small>
                        <b>{b.usuario || '—'}</b>
                      </div>
                      <div className="cb-campo">
                        <small>Status</small>
                        <span className={cl('st', (ST[b.status] || ST['']).cls)}>{(ST[b.status] || ST['']).rot}</span>
                      </div>
                      <div className="cb-campo">
                        <small>Tarefa</small>
                        <span className="mono">{b.tarefa}</span>
                      </div>
                      {b.local && (
                        <div className="cb-campo">
                          <small>Endereço</small>
                          <b className="mono">{b.local}</b>
                        </div>
                      )}
                      {b.sozinha && !soAvisos && (
                        <button type="button" className="x" title="Tirar da lista" aria-label="Tirar da lista" onClick={() => remover(b.tarefa)}>
                          ×
                        </button>
                      )}
                      {b.tarefas.length > 0 && !(b.tarefas.length === 1 && b.tarefas[0] === b.tarefa) && (
                        <div className="cb-sec cb-linha">
                          <small>Prioridades neste carrinho ({b.tarefas.length})</small>
                          <div className="cb-chips">
                            {b.tarefas.map((t) => (
                              <span key={t} className="wr mono mini">
                                {t}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {b.cross.length > 0 && (
                        <div className="cb-sec cb-linha">
                          <small>Cross reference ({b.cross.length})</small>
                          <div className="cb-chips">
                            {b.cross.map((x) => (
                              <span key={x} className="chip-x mono">
                                {x}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                      {b.totes.length > 0 && (
                        <div className="cb-sec cb-linha">
                          <small>Totes ({b.totes.length})</small>
                          <div className="cb-chips">
                            {b.totes.map((x) => (
                              <span key={x} className="tote mono">
                                {x}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                  {c.montar.length > 0 && (
                    <div className="cb-sec">
                      <small>Para montar ({c.montar.length}) · agrupado pelas ruas em comum, os grupos maiores primeiro</small>
                      {(abertos[c.andar] ? c.grupos : c.grupos.slice(0, MAX_GRUPOS)).map((g) => {
                        const k = c.andar + '|' + g.chave
                        return (
                          <div key={g.chave} className="grupo-rua">
                            <div className="gr-topo">
                              <b>{g.rot}</b>
                              <span className="gr-n">
                                {g.lista.length} tarefa{g.lista.length === 1 ? '' : 's'}
                                {g.comuns && ` · em comum: ${g.comuns}`}
                              </span>
                              {g.copia && g.lista.length > 1 && (
                                <button
                                  type="button"
                                  className={cl('b-copiar', { ok: copiado === k })}
                                  title={copiado === k ? 'Copiado!' : 'Copiar as WRPICK de ' + g.rot.toLowerCase() + ' (separadas por vírgula)'}
                                  aria-label={'Copiar as WRPICK de ' + g.rot}
                                  onClick={() => copiar(k, g.copia)}
                                >
                                  {copiado === k ? <span className="ok-txt">✓</span> : <Icone nome="copiar" tam={14} />}
                                </button>
                              )}
                            </div>
                            <div className="cb-chips wrs">
                              {g.lista.map((x) => (
                                <span key={x.t} className={cl('wr mono', { nao: x.status !== 'ready' })} title={dica(x)}>
                                  <b className="wr-andar">{semAndar(x.local)}</b>
                                  {x.t} <i className={cl('st-dot', ST[x.status].cls)}></i>
                                  {!soAvisos && (
                                    <button type="button" className="x" title="Tirar da lista" aria-label="Tirar da lista" onClick={() => remover(x.t)}>
                                      ×
                                    </button>
                                  )}
                                </span>
                              ))}
                            </div>
                          </div>
                        )
                      })}
                      {c.grupos.length > MAX_GRUPOS && !abertos[c.andar] && (
                        <button type="button" className="mais" onClick={() => setAbertos({ ...abertos, [c.andar]: true })}>
                          mostrar mais {c.grupos.length - MAX_GRUPOS} grupos
                        </button>
                      )}
                    </div>
                  )}
                  {c.feitas.length > 0 && (
                    <div className="cb-sec">
                      <small>Canceladas ({c.feitas.length})</small>
                      <div className="cb-chips">
                        {c.feitas.map((x) => (
                          <span key={x.t} className="tote mono coletado" title={dica(x)}>
                            {x.t}
                            {x.carrinho && <small className="cart-t">{x.carrinho}</small>}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {!c.lista.length && <span className="hint">{c.n.feita === c.n.total ? 'Todas Completed.' : 'Nada neste filtro.'}</span>}
                </div>
              </article>
            ))}
          </div>
        </>
      ) : (
        <p className="hint">Nenhuma tarefa na lista ainda.</p>
      )}
    </div>
  )
}
