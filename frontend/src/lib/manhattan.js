// Site v2: tudo da Análise e da Visão geral vem do Manhattan (o Agente T3 grava no Supabase),
// nada do Dashboard Produção.
//   manhattanHora: { div: { operador: { hora: peças } } }  — Activity Tracking (t3_manhattan_hora)
//   meiaHora:      { div: { "22:00": { operadores, pecas } } } — blocos de 30 min (t3_meia_hora)
//   tarefas:       { B2B|B2C|PP: { andar: { pecas, ... } } }  — para montar (t3_tarefas)
//   emProgresso:   foto "em_progresso" do t3_painel (tarefas In Progress nos pick carts)
//   laborHora:     { "MONTAR_<div>": { hora: { seg } } }      — segundos sem tarefa pra montar
import { HOURS } from './t3.js'

export const ANDARES = ['MT', 'M1', 'M2', 'M3']
// Peças por pessoa por hora (o ritmo que bate a meta), por divisão
export const TAXA_PADRAO = { 'APP/HDW': 220, FTW: 160, ECOM: 120 }

// Peças por hora de cada divisão (soma dos operadores)
export function producaoManh(manhattanHora, divs) {
  return Object.fromEntries(
    divs.map((d) => {
      const r = {}
      for (const horas of Object.values(manhattanHora[d] || {})) for (const [h, v] of Object.entries(horas)) r[h] = (r[h] || 0) + (Number(v) || 0)
      return [d, r]
    }),
  )
}

// Top 10 de cada divisão: [{ user, total }]
export function top10Manh(manhattanHora, divs) {
  return Object.fromEntries(
    divs.map((d) => {
      const lista = Object.entries(manhattanHora[d] || {}).map(([user, horas]) => ({
        user,
        total: HOURS.reduce((s, h) => s + (Number(horas[h]) || 0), 0),
      }))
      return [d, lista.filter((r) => r.total > 0).sort((a, b) => b.total - a.total).slice(0, 10)]
    }),
  )
}

// Operadores da divisão por hora: os dois blocos de 30 min (a = HH:00, b = HH:30)
export function pessoasHora(meiaHora, div) {
  const m = meiaHora[div] || {}
  return Object.fromEntries(
    HOURS.map((h) => {
      const a = m[h + ':00'] ? m[h + ':00'].operadores : null
      const b = m[h + ':30'] ? m[h + ':30'].operadores : null
      return [h, { a, b, max: Math.max(a || 0, b || 0) }]
    }),
  )
}

// Bloco de 30 min de agora ("01:30") e o anterior, pelo relógio de Brasília
export function slotAgora(d = new Date()) {
  const [h, m] = d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':')
  return `${h}:${Number(m) < 30 ? '00' : '30'}`
}
// Operadores agora: o bloco atual se já tem 10 min, senão o anterior (a contagem ainda está subindo)
export function operadoresAgora(meiaHora, div, d = new Date()) {
  const m = meiaHora[div] || {}
  const slot = slotAgora(d)
  const min = Number(d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':')[1]) % 30
  const anterior = slotAnterior(slot)
  const atual = m[slot] ? m[slot].operadores : 0
  const ant = m[anterior] ? m[anterior].operadores : 0
  if (min >= 10 && atual > 0) return { n: atual, slot }
  return ant > 0 ? { n: ant, slot: anterior } : { n: atual, slot }
}
function slotAnterior(slot) {
  let [h, m] = slot.split(':').map(Number)
  if (m === 30) m = 0
  else {
    m = 30
    h = (h + 23) % 24
  }
  return `${String(h).padStart(2, '0')}:${m ? '30' : '00'}`
}

// Para montar (Manhattan) por divisão e andar: B2B no M2/M3 = APP/HDW, no M1/MT = FTW; B2C e PP = ECOM
// byorder = foto "para_montar_byorder" (tipos BYORDER e BYORDER Multinível por andar): entra no ECOM
export function paraMontar(tarefas, byorder = null) {
  const p = (tipo, andar) => ((tarefas[tipo] || {})[andar] || {}).pecas || 0
  const tiposBy = (byorder && byorder.tipos) || {}
  const by = (andar) => Object.values(tiposBy).reduce((s, x) => s + (Number(((x || {})[andar] || {}).pecas) || 0), 0)
  const r = {
    'APP/HDW': { total: 0, andares: { M2: p('B2B', 'M2'), M3: p('B2B', 'M3') } },
    FTW: { total: 0, andares: { MT: p('B2B', 'MT'), M1: p('B2B', 'M1') } },
    ECOM: { total: 0, andares: Object.fromEntries(ANDARES.map((a) => [a, p('B2C', a) + p('PP', a) + by(a)])) },
  }
  for (const d of Object.values(r)) d.total = Object.values(d.andares).reduce((s, v) => s + v, 0)
  return r
}

// ALPAR para montar (foto para_montar_alpar), por divisão: MT/M1 = FTW, M2/M3 = APP/HDW.
// andares = peças no andar do endereço (onde o item é pego).
const DIV_ANDAR = { MT: 'FTW', M1: 'FTW', M2: 'APP/HDW', M3: 'APP/HDW' }
export function alparDiv(alpar) {
  const r = { FTW: { total: 0, andares: {} }, 'APP/HDW': { total: 0, andares: {} } }
  const tipos = (alpar && alpar.tipos) || {}
  for (const a of ANDARES) {
    const p = Object.values(tipos).reduce((s, x) => s + (Number(((x || {})[a] || {}).pecas) || 0), 0)
    const d = r[DIV_ANDAR[a]]
    d.andares[a] = p
    d.total += p
  }
  return r
}

// Cards por andar de uma foto de para montar (ALPAR no painel B2B, BY ORDER no E-commerce): peças no
// andar onde o item é pego, tarefas no andar onde começam. Linhas do card: "Só no MT" (tarefas de um
// andar só) e cada rota multinível que passa pelo andar ("M3 → M2 → MT": todos os andares da tarefa,
// de cima pra baixo), com as peças pegas naquele andar; as tarefas contam no andar de origem.
const DE_CIMA = ['M3', 'M2', 'M1', 'MT']
// tipo: só esse tipo da foto (ex. 'B2B' do para_montar, que também tem B2C e PP)
export function andaresMontar(alpar, tipo = null) {
  const tipos = Object.fromEntries(Object.entries((alpar && alpar.tipos) || {}).filter(([k]) => !tipo || k === tipo))
  const somaT = (a, k) => Object.values(tipos).reduce((s, x) => s + (Number(((x || {})[a] || {})[k]) || 0), 0)
  const cards = Object.fromEntries(
    ANDARES.map((a) => [a, { andar: a, pecas: somaT(a, 'pecas'), tarefas: somaT(a, 'tarefas'), simples: { pecas: somaT(a, 'pecas'), tarefas: somaT(a, 'tarefas') }, rotas: {} }]),
  )
  const totalRota = {} // peças da rota em todos os andares (igual à tabela Disponível)
  for (const m of (alpar && alpar.multinivel) || []) {
    if (tipo && m.tipo !== tipo) continue
    const ands = ANDARES.filter((a) => m.andares && m.andares[a] && Number(m.andares[a].pecas) > 0)
    if (ands.length < 2) continue
    const ori = ands.includes(m.andar_origem) ? m.andar_origem : ands[0]
    const rota = DE_CIMA.filter((a) => ands.includes(a))
    const k = rota.join(' → ')
    totalRota[k] = (totalRota[k] || 0) + ands.reduce((s, a) => s + (Number(m.andares[a].pecas) || 0), 0)
    for (const a of ands) {
      const c = cards[a]
      const p = Number(m.andares[a].pecas) || 0
      if (!c.rotas[k]) c.rotas[k] = { rota, ori, pecas: 0, tarefas: 0, origem: false }
      if (a === ori) c.rotas[k].origem = true
      c.rotas[k].pecas += p
      c.simples.pecas -= p
      if (a === ori) {
        c.rotas[k].tarefas++
        c.simples.tarefas--
      }
    }
  }
  return ANDARES.map((a) => {
    const c = cards[a]
    const linhas = []
    if (c.simples.pecas > 0) linhas.push({ k: 'so', rota: [a], multi: false, pecas: c.simples.pecas, tarefas: Math.max(0, c.simples.tarefas) })
    for (const [k, r] of Object.entries(c.rotas).sort((x, y) => y[1].pecas - x[1].pecas)) linhas.push({ k, ...r, multi: true, total: totalRota[k] || 0 })
    return { andar: a, pecas: c.pecas, tarefas: c.tarefas, linhas }
  })
}

export const alparAndares = andaresMontar

// WRPICK B2B multinível (para_montar → multinivel, tela Multinível): quase sempre são Alpar, então saem
// do B2B e entram no ALPAR (cards, tabela e barras). A que já está na foto do Alpar fica só lá.
// -> { tarefas: B2B sem elas, alpar: foto do Alpar com elas (tipo "B2B multinível" + multinivel), movidas }
export function b2bMultiNoAlpar(tarefas, alpar, multiB2b) {
  const ja = new Set(((alpar && alpar.multinivel) || []).map((m) => m.tarefa))
  const movidas = (multiB2b || []).filter((m) => m && !ja.has(m.tarefa))
  if (!movidas.length) return { tarefas: tarefas || {}, alpar, movidas }
  const b2b = Object.fromEntries(Object.entries((tarefas || {}).B2B || {}).map(([a, x]) => [a, { ...x }]))
  const noAlpar = {}
  for (const m of movidas)
    for (const [a, x] of Object.entries(m.andares || {})) {
      const p = Number(x && x.pecas) || 0
      const e = Number(x && x.enderecos) || 0
      const c = (noAlpar[a] = noAlpar[a] || { pecas: 0, tarefas: 0, enderecos: 0 })
      c.pecas += p
      c.enderecos += e
      if (b2b[a]) {
        b2b[a].pecas = Math.max(0, (Number(b2b[a].pecas) || 0) - p)
        b2b[a].enderecos = Math.max(0, (Number(b2b[a].enderecos) || 0) - e)
      }
      if (a === m.andar_origem) {
        c.tarefas++
        if (b2b[a]) b2b[a].tarefas = Math.max(0, (Number(b2b[a].tarefas) || 0) - 1)
      }
    }
  const al = alpar || {}
  return {
    tarefas: { ...(tarefas || {}), B2B: b2b },
    alpar: { ...al, tipos: { ...(al.tipos || {}), 'B2B multinível': noAlpar }, multinivel: [...(al.multinivel || []), ...movidas] },
    movidas,
  }
}

// Tabela "Disponível · para montar + pick carts": por divisão, para montar + ALPAR + em progresso
const ANDARES_DIV = { FTW: ['MT', 'M1'], 'APP/HDW': ['M2', 'M3'], ECOM: ANDARES }
export function disponivelLinhas(divs, { tarefas = {}, byorder = null, emProgresso = null, alpar = null, multiB2b = [] } = {}) {
  ;({ tarefas, alpar } = b2bMultiNoAlpar(tarefas, alpar, multiB2b))
  const montar = paraMontar(tarefas || {}, byorder)
  const prog = emProgressoDiv(emProgresso)
  const alp = alparDiv(alpar)
  return divs.map((div) => {
    const m = montar[div]
    const p = prog[div]
    const al = alp[div] || { total: 0, andares: {} }
    return {
      div,
      montar: m.total,
      alpar: al.total,
      progresso: p.total,
      tarefasProg: p.tarefas,
      total: m.total + al.total + p.total,
      andares: Object.fromEntries(ANDARES_DIV[div].map((a) => [a, (m.andares[a] || 0) + (al.andares[a] || 0) + (p.andares[a] || 0)])),
    }
  })
}

// O que falta terminar nas tarefas em andamento (pick carts), por divisão e andar
export const LADO_DIV ={ APPAREL: 'APP/HDW', FOOTWEAR: 'FTW', B2C: 'ECOM' }
export function emProgressoDiv(emProgresso) {
  const r = Object.fromEntries(Object.values(LADO_DIV).map((d) => [d, { total: 0, tarefas: 0, andares: {} }]))
  const lados = (emProgresso && emProgresso.lados) || {}
  for (const [lado, x] of Object.entries(lados)) {
    const d = LADO_DIV[lado]
    if (!d || !x) continue
    r[d].total += Number(x.faltam) || 0
    r[d].tarefas += Number(x.tarefas) || 0
    for (const [a, v] of Object.entries(x.andares || {})) r[d].andares[a] = (r[d].andares[a] || 0) + (Number(v.faltam) || 0)
  }
  return r
}

// Sem tela: a divisão conta como sem tela com poucas tarefas para montar no Manhattan
// (nenhuma tarefa para montar; até 20/11/2026 era FTW e B2C ≤ 60, APP/HDW ≤ 90). O agente grava TAREFAS_<div> a cada minuto
// e o Supabase soma os segundos por hora e por quarto de hora (t3_sem_tela).
export const LIMITE_TELA = { FTW: 0, 'APP/HDW': 0, ECOM: 0 }
export const QUARTOS = ['00', '15', '30', '45']

// Tarefas para montar agora por divisão (as mesmas regras do agente): B2B no MT/M1 = FTW,
// no M2/M3 = APP/HDW; ECOM só B2C
export function tarefasMontar(tarefas) {
  const t = (tipo, andar) => ((tarefas[tipo] || {})[andar] || {}).tarefas || 0
  return {
    FTW: t('B2B', 'MT') + t('B2B', 'M1'),
    'APP/HDW': t('B2B', 'M2') + t('B2B', 'M3'),
    ECOM: ANDARES.reduce((s, a) => s + t('B2C', a), 0),
  }
}

// Sem tela por hora e por quarto de hora. Perdidas = operadores do bloco de 30 min ×
// peças/pessoa/h ÷ 3600 × segundos sem tela, somado nos quartos (sem o detalhe dos quartos,
// turnos antigos: maior nº de operadores da hora × minutos da hora).
export function semTela(div, { laborHora = {}, meiaHora = {}, producao = {}, horaAtual = null }) {
  const taxa = TAXA_PADRAO[div] || 0
  const seg = laborHora['TAREFAS_' + div] || laborHora['MONTAR_' + div] || {}
  const pessoas = pessoasHora(meiaHora, div)
  const fim = horaAtual && HOURS.includes(horaAtual) ? HOURS.indexOf(horaAtual) : HOURS.length - 1
  const linhas = []
  HOURS.forEach((h, i) => {
    if (i > fim) return
    const p = pessoas[h]
    const real = producao[h] || 0
    const t = seg[h]
    if (!p.max && !real && !t) return
    const padrao = p.max * taxa
    const segHora = t ? t.seg || 0 : 0
    const q = (t && t.quartos) || {}
    const temQuartos = Object.keys(q).length > 0
    const quartos = QUARTOS.map((m) => {
      const ops = Number(m) < 30 ? p.a : p.b
      const s = Number(q[m]) || 0
      return {
        hora: `${h}:${m}`,
        bloco: Number(m) < 30 ? 'a' : 'b',
        operadores: ops,
        padrao: Math.round(((ops || 0) * taxa) / 4),
        minSem: Math.round(s / 60),
        perdidasExatas: ((ops || 0) * taxa * s) / 3600,
      }
    })
    for (const x of quartos) x.perdidas = Math.round(x.perdidasExatas)
    const minSem = Math.round(segHora / 60)
    linhas.push({
      hora: h,
      pessoasA: p.a,
      pessoasB: p.b,
      padrao,
      real,
      minSem,
      perdidas: temQuartos ? Math.round(quartos.reduce((s, x) => s + x.perdidasExatas, 0)) : Math.round((padrao / 60) * minSem),
      quartos: temQuartos ? quartos : [],
      registrado: !!t,
      aberta: h === horaAtual,
    })
  })
  return {
    div,
    taxa,
    limite: LIMITE_TELA[div],
    linhas,
    minSem: linhas.reduce((s, l) => s + l.minSem, 0),
    perdidas: linhas.reduce((s, l) => s + l.perdidas, 0),
    registrado: linhas.some((l) => l.registrado),
  }
}

// Carrinhos para montar por andar com as caixas (oLPNs) das tarefas para montar (Container size
// do Agente T3, B2B + ALPAR juntos): C01 e C12 (caixa 1.2) cabem 6 por carrinho, C02 e C03 9,
// C05 12. A sobra de cada caixa vira mais um carrinho. -> [{ andar, carrinhos }] na ordem MT..M3
export const CAIXAS_CARRINHO = { C01: 6, C12: 6, C02: 9, C03: 9, C05: 12 }
export function carrinhos(containerSize) {
  const caixas = {} // andar -> tamanho -> oLPNs
  for (const a of (containerSize && containerSize.andares) || []) {
    const d = (caixas[a.andar] ||= {})
    for (const [c, n] of Object.entries(a.olpns || {})) d[c] = (d[c] || 0) + (Number(n) || 0)
  }
  return ANDARES.filter((a) => caixas[a]).map((andar) => ({
    andar,
    carrinhos: Object.entries(CAIXAS_CARRINHO).reduce((s, [c, n]) => s + Math.ceil((caixas[andar][c] || 0) / n), 0),
  }))
}

// Caixas (oLPNs) que o Container size pede num andar, B2B + ALPAR juntos -> { C01: n, ... }
export function caixasDoAndar(containerSize, andar) {
  const r = {}
  for (const a of (containerSize && containerSize.andares) || [])
    if (a.andar === andar) for (const [c, n] of Object.entries(a.olpns || {})) r[c] = (r[c] || 0) + (Number(n) || 0)
  return r
}
export const nomeCaixa = (t) => ({ C01: '01', C12: '1.2', C02: '02', C03: '03', C05: '05' })[t] || String(t).replace(/^C/, '')
// Aviso de caixa no andar (aba Caixas): o PS tem menos que 50% do que o andar pede
export const LIMITE_CAIXA = 0.5

// E-commerce: cada tarefa para montar é um tote (Regular/B2C = tote amarelo, PP = tote azul) e
// cabem 6 tarefas por carrinho, juntando as duas. -> [{ andar, amarelo, azul, carrinhos }]
export const TOTES_CARRINHO = 6
export function carrinhosEcom(tarefas) {
  const t = (tipo, andar) => Number(((tarefas[tipo] || {})[andar] || {}).tarefas) || 0
  return ANDARES.map((andar) => {
    const amarelo = t('B2C', andar)
    const azul = t('PP', andar)
    return { andar, amarelo, azul, carrinhos: Math.ceil((amarelo + azul) / TOTES_CARRINHO) }
  }).filter((r) => r.amarelo + r.azul > 0)
}

// 1,75 h -> "1h45"
export function duracao(h) {
  if (h == null || !isFinite(h)) return '—'
  const min = Math.round(h * 60)
  if (min < 60) return `${min} min`
  return `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`
}

// BY ORDER começa de cima: M3 -> M2 -> M1 -> MT. Carrinho montado num andar abaixo do andar mais alto
// que ele tem para coletar = aviso. Devolve { montado, comeca } ou null.
export const ORDEM_BYORDER = ['M3', 'M2', 'M1', 'MT']
export function avisoByorder(t) {
  const pos = (a) => (ORDEM_BYORDER.indexOf(a) < 0 ? 99 : ORDEM_BYORDER.indexOf(a))
  const andares = (t && t.andares) || []
  if (!t || !t.andar || !andares.length) return null
  const comeca = [...andares].sort((a, b) => pos(a) - pos(b))[0]
  return pos(comeca) < pos(t.andar) ? { montado: t.andar, comeca } : null
}
