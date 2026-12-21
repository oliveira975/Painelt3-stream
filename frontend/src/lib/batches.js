// Tela Batches: um card por resource batch, montado da foto "resource_batch" do Agente T3 (as tarefas
// em aberto com linhas num batch). Cada card junta as tarefas WRPICK* do batch, as PICK* (carrinho
// montado: pick cart number, current user e andar) e os totes do batch. A WRPICK some do Manhattan
// quando vira carrinho, então o batch mostra a WRPICK enquanto não monta e a PICK* depois.
// Batches acompanhados (caixinha no card) ficam salvos neste navegador; AvisoBatch.vue avisa a cada 5 min.
import { ref, watch } from './reativo.js'

const ORDEM = ['MT', 'M1', 'M2', 'M3']

// Tipo da WRPICK pela transação: Adidas_Pick_Cart_PP = PP; Adidas_Pick_Cart_B2C = B2C
export function tipoWr(transacao) {
  const t = String(transacao || '').toUpperCase()
  if (t === 'ADIDAS_PICK_CART_PP') return 'PP'
  if (t === 'ADIDAS_PICK_CART_B2C') return 'B2C'
  return ''
}
const hm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })

// ---------- WRPICK nova no batch ----------
// Guarda, por batch, as WRPICK vistas. Batch visto pela primeira vez: as WRPICK dele são "de início".
// Uma WRPICK que aparece depois num batch que já estava aqui (ex.: começou a noite com 10 e
// liberaram mais uma) é "nova": selo no chip e aviso no sino. Fica salvo neste navegador;
// batch sem aparecer há 24 h sai do registro.
// Batch reusado: começa do zero (sem aviso) quando a criação do batch no Manhattan muda.
const CHAVE_WR = 't3_batch_wr_vistas'
let wrIni = {}
try {
  wrIni = JSON.parse(localStorage.getItem(CHAVE_WR) || '{}') || {}
} catch {}
// { batch: { desde: iso, visto: iso, criado: iso da criação do batch, wr: { tarefa: iso em que apareceu | null (já estava) } } }
export const wrVistas = ref(wrIni && typeof wrIni === 'object' ? wrIni : {})
let ultimaLeitura = ''
// Novas ainda não avisadas no sino (o App drena com drenarWrNovas)
let pendentes = []
// ate (ms): só as que apareceram antes dessa hora (as outras ficam pra próxima marca de meia hora)
export function drenarWrNovas(ate = Infinity) {
  const l = pendentes.filter((n) => Date.parse(n.hora) < ate)
  pendentes = pendentes.filter((n) => !(Date.parse(n.hora) < ate))
  return l
}

// Chamar a cada foto nova do resource_batch. Devolve as WRPICK novas desta leitura.
export function registrarWrNovas(dados) {
  if (!dados || !dados.andares) return []
  const lida = dados.atualizado_em || new Date().toISOString()
  if (lida === ultimaLeitura) return []
  ultimaLeitura = lida
  const agora = new Date().toISOString()
  const reg = { ...wrVistas.value }
  const porBatch = new Map()
  const criacao = {}
  for (const a of dados.andares)
    for (const t of a.lista || []) {
      const id = String(t.tarefa || '').toUpperCase()
      if (!id.startsWith('WRPICK')) continue
      for (const b of new Set([...(t.batches || []), ...Object.keys(t.batch_tempo || {})])) {
        const cr = t.batch_tempo && t.batch_tempo[b] && t.batch_tempo[b].desde
        if (cr && (!criacao[b] || cr < criacao[b])) criacao[b] = cr
        if (!porBatch.has(b)) porBatch.set(b, [])
        porBatch.get(b).push({ tarefa: t.tarefa, andar: a.andar || '', tipo: tipoWr(t.transacao) })
      }
    }
  const novas = []
  for (const [b, l] of porBatch) {
    const r = reg[b]
    // Primeira vez, ou reusado com outra criação no Manhattan: tudo o que tem agora é "de início"
    if (!r || (r.criado && criacao[b] && r.criado !== criacao[b])) {
      reg[b] = { desde: agora, visto: agora, criado: criacao[b] || '', wr: Object.fromEntries(l.map((w) => [w.tarefa, null])) }
      continue
    }
    const wr = { ...r.wr }
    for (const w of l)
      if (!(w.tarefa in wr)) {
        wr[w.tarefa] = agora
        novas.push({ batch: b, ...w, hora: agora, desde: r.desde })
        pendentes.push({ batch: b, ...w, hora: agora, desde: r.desde })
      }
    reg[b] = { ...r, visto: agora, criado: r.criado || criacao[b] || '', wr }
  }
  const limite = Date.now() - 24 * 3600 * 1000
  for (const b of Object.keys(reg)) if (new Date(reg[b].visto).getTime() < limite) delete reg[b]
  wrVistas.value = reg
  try {
    localStorage.setItem(CHAVE_WR, JSON.stringify(reg))
  } catch {}
  return novas
}

// WRPICK nova neste batch? -> { curto, titulo } ou null
export function liberadaDepois(t, b) {
  const id = String((t && t.tarefa) || '').toUpperCase()
  if (!b || !id.startsWith('WRPICK')) return null
  const r = wrVistas.value[b]
  const quando = r && r.wr && r.wr[t.tarefa]
  if (!quando) return null
  return {
    em: quando,
    curto: hm(quando),
    titulo: `Tarefa nova: entrou no batch ${b} às ${hm(quando)} (o batch já estava aqui desde ${hm(r.desde)})`,
  }
}

// ---------- Tela Batchs de meia em meia hora ----------
// As WRPICK (e as outras que não são PICK*) e os batches novos só mudam na tela nas marcas de meia hora
// (:00 e :30): a tela usa a foto da primeira leitura de cada meia hora (salva neste navegador, a janela à
// parte usa a mesma). As PICK* (carrinho montado) vêm da leitura de agora (a cada 1 min), só dos batches
// que estavam na foto. O resumo do sino das WRPICK novas sai nas mesmas marcas.
export const MEIA_HORA = 30 * 60 * 1000
export const marcaMeiaHora = (ms = Date.now()) => Math.floor(ms / MEIA_HORA) * MEIA_HORA
const CHAVE_FOTO = 't3_batch_foto_meia'
let fotoMeia = null // { marca, lida, batches: [], andares: [{ andar, lista }] }
const ehPick = (t) => String(t.tarefa || '').toUpperCase().startsWith('PICK')
const batchesDaTarefa = (t) => [...new Set([...(t.batches || []), ...Object.keys(t.batch_tempo || {}), ...Object.values(t.tote_batch || {})])].filter(Boolean)

// Dados pra tela Batchs: WRPICK e batches da foto da meia hora + PICK* de agora. Devolve também o que espera a
// próxima marca: aguardando { batch: [tarefa] } (WRPICK novas em batch da foto) e batchesNovos (nº).
export function dadosDaMeiaHora(dados, agoraMs = Date.now()) {
  if (!dados || !dados.andares) return dados
  const marca = marcaMeiaHora(agoraMs)
  if (!fotoMeia || fotoMeia.marca !== marca) {
    let salva = null
    try {
      salva = JSON.parse(localStorage.getItem(CHAVE_FOTO) || 'null')
    } catch {}
    if (salva && salva.marca === marca && Array.isArray(salva.andares)) fotoMeia = salva
    else {
      const bs = new Set()
      for (const a of dados.andares) for (const t of a.lista || []) for (const b of batchesDaTarefa(t)) bs.add(b)
      fotoMeia = {
        marca,
        lida: dados.atualizado_em || new Date(agoraMs).toISOString(),
        batches: [...bs],
        andares: dados.andares.map((a) => ({ andar: a.andar, lista: (a.lista || []).filter((t) => !ehPick(t)) })),
      }
      try {
        localStorage.setItem(CHAVE_FOTO, JSON.stringify(fotoMeia))
      } catch {}
    }
  }
  const naFoto = new Set(fotoMeia.batches)
  const wrFoto = new Set()
  for (const a of fotoMeia.andares) for (const t of a.lista || []) wrFoto.add(String(t.tarefa || ''))
  const porAndar = new Map(fotoMeia.andares.map((a) => [a.andar, [...(a.lista || [])]]))
  const aguardando = {}
  const novos = new Set()
  for (const a of dados.andares)
    for (const t of a.lista || []) {
      const bs = batchesDaTarefa(t)
      if (!bs.some((b) => naFoto.has(b))) {
        bs.forEach((b) => novos.add(b))
        continue
      }
      if (ehPick(t)) {
        if (!porAndar.has(a.andar)) porAndar.set(a.andar, [])
        porAndar.get(a.andar).push(t)
      } else if (!wrFoto.has(String(t.tarefa || '')))
        for (const b of bs) if (naFoto.has(b)) (aguardando[b] = aguardando[b] || []).push(String(t.tarefa || ''))
    }
  return {
    ...dados,
    andares: [...porAndar].map(([andar, lista]) => ({ andar, lista })),
    fotoLida: fotoMeia.lida,
    proxima: marca + MEIA_HORA,
    aguardando,
    batchesNovos: novos.size,
  }
}

// coleta: { tarefa: { tote: { coletado, andares } } } da foto pick_cart (opcional)
export function montarBatches(dados, coleta = {}) {
  const m = new Map()
  const aguardando = (dados && dados.aguardando) || {}
  for (const a of (dados && dados.andares) || []) {
    for (const t of a.lista || []) {
      const lista = new Set([...(t.batches || []), ...Object.keys(t.batch_tempo || {}), ...Object.values(t.tote_batch || {})])
      for (const b of lista) {
        if (!b) continue
        const nova = liberadaDepois(t, b)
        if (!m.has(b)) m.set(b, { batch: b, desde: null, andares: new Set(), wr: [], picks: [], outras: [], totes: [], outros: [], depois: 0 })
        const x = m.get(b)
        const desde = t.batch_tempo && t.batch_tempo[b] && t.batch_tempo[b].desde
        if (desde && (!x.desde || desde < x.desde)) x.desde = desde
        if (a.andar) x.andares.add(a.andar)
        const id = String(t.tarefa || '')
        const depois = nova
        if (depois) x.depois++
        const item = { tarefa: id, status: t.status || '', usuario: t.usuario || '', carrinho: t.carrinho || '', andar: a.andar || '', pecas: t.pecas_batch, depois, tipo: tipoWr(t.transacao) }
        if (id.toUpperCase().startsWith('PICK')) x.picks.push(item)
        else if (id.toUpperCase().startsWith('WRPICK')) x.wr.push(item)
        else x.outras.push(item)
        const col = coleta[id] || {}
        // Batches de cada tote: tote_batches (agente novo: todos os batches das linhas do tote) ou tote_batch (um só)
        const batchesDo = (tote) => {
          const l = t.tote_batches && t.tote_batches[tote]
          if (l && l.length) return l
          const um = t.tote_batch && t.tote_batch[tote]
          return um ? [um] : []
        }
        // Todos os totes do carrinho (os mesmos da tela Resource batch): deste batch, ou "outros do carrinho"
        const totesTarefa = [...new Set([...(t.containers || []), ...Object.keys(t.tote_batch || {}), ...Object.keys(t.tote_batches || {})])]
        for (const tote of totesTarefa) {
          const bs = batchesDo(tote)
          const c = col[tote]
          // Finalizado: a coleta do pick_cart diz que terminou, ou (PICK*) todas as linhas do tote já fecharam (totes_fim)
          const fim = !!(c && c.coletado) || (t.totes_fim || []).includes(tote)
          const item = { tote, tarefa: id, carrinho: t.carrinho || '', slot: (t.slots || {})[tote] || '', coletado: fim, batches: bs }
          if (bs.includes(b)) {
            if (!x.totes.some((z) => z.tote === tote)) x.totes.push(item)
          } else if (!x.outros.some((z) => z.tote === tote)) x.outros.push(item)
        }
      }
    }
  }
  const num = (s) => (/^\d+$/.test(String(s || '').trim()) ? Number(s) : 999)
  return [...m.values()]
    .map((x) => ({
      ...x,
      andares: [...x.andares].sort((p, q) => ORDEM.indexOf(p) - ORDEM.indexOf(q)),
      // WRPICK por andar (de cima pra baixo: M3, M2, M1, MT) e pelo número
      wr: x.wr.sort((p, q) => ORDEM.indexOf(q.andar) - ORDEM.indexOf(p.andar) || p.tarefa.localeCompare(q.tarefa)),
      totes: x.totes.sort((p, q) => num(p.slot) - num(q.slot) || p.tote.localeCompare(q.tote)),
      // Um tote que está neste batch não entra nos "outros" (veio de outra tarefa do mesmo carrinho)
      outros: x.outros
        .filter((o) => !x.totes.some((z) => z.tote === o.tote))
        .sort((p, q) => num(p.slot) - num(q.slot) || p.tote.localeCompare(q.tote)),
      montado: x.picks.length > 0,
      aguardando: aguardando[x.batch] || [],
    }))
    .sort((p, q) => String(p.desde || '9').localeCompare(String(q.desde || '9')) || p.batch.localeCompare(q.batch))
}

// ---------- Acompanhar ----------
const CHAVE = 't3_batches_acompanhados'
let inicial = []
try {
  inicial = JSON.parse(localStorage.getItem(CHAVE) || '[]')
} catch {}
export const batchesAcompanhados = ref(Array.isArray(inicial) ? inicial.filter(Boolean) : [])
watch(
  batchesAcompanhados,
  (v) => {
    try {
      localStorage.setItem(CHAVE, JSON.stringify(v))
    } catch {}
  },
  { deep: true },
)
export function alternarBatch(b) {
  const l = batchesAcompanhados.value
  if (!l.includes(b)) {
    try {
      if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission()
    } catch {}
  }
  batchesAcompanhados.value = l.includes(b) ? l.filter((x) => x !== b) : [...l, b]
}

// Coleta dos totes por tarefa, da foto pick_cart
export function coletaDoPickCart(pc) {
  const m = {}
  for (const t of (pc && pc.lista) || []) {
    const porTote = {}
    for (const c of t.totes || []) {
      porTote[c.tote] = c
      if (c.olpn) porTote[c.olpn] = c
    }
    m[t.tarefa] = porTote
  }
  return m
}

// ---------- Ciclo das WRPICK: Ready -> Held -> Ready (tela WRPICK Ready do Putwall) ----------
// A cada leitura (foto resource_batch + foto para_montar_held, que traz as WRPICK em Held em "wrpick"),
// guarda o status de cada WRPICK com batch e o histórico das trocas. WRPICK em Ready há PARADA_MIN ou mais
// sem trocar de status é "parada": aparece marcada na tela Batchs. Sumiu da foto sem estar em Held = virou
// carrinho ou fechou ("Saiu"; sai do registro em 2 h). Fica salvo neste navegador (24 h sem aparecer, sai).
export const PARADA_MIN = 30
const CHAVE_CICLO = 't3_wr_ciclo'
const CURTO_ST = { 'Ready For Assignment': 'Ready', Assigned: 'Assigned', 'In Progress': 'In Progress' }
function lerCiclo() {
  try {
    const v = JSON.parse(localStorage.getItem(CHAVE_CICLO) || '{}')
    return v && typeof v === 'object' ? v : {}
  } catch {
    return {}
  }
}
// { tarefa: { andar, tipo, batches: [], status: 'Ready'|'Assigned'|'In Progress'|'Held'|'Saiu', desde: iso,
//   primeiro: iso, voltas: nº de vezes que voltou pra Ready, hist: [{ s, em }], visto: iso, falta: leituras sem achar } }
export const wrCiclo = ref(lerCiclo())
// A janela à parte (Batchs) não grava: pega o que a aba do site gravou
try {
  window.addEventListener('storage', (e) => {
    if (e.key === CHAVE_CICLO) wrCiclo.value = lerCiclo()
  })
} catch {}
let ultimaCiclo = ''

export function registrarCiclo(rb, held) {
  if (!rb || !rb.andares) return
  const chave = (rb.atualizado_em || '') + '|' + ((held && held.atualizado_em) || '')
  if (chave === ultimaCiclo) return
  ultimaCiclo = chave
  const agora = new Date().toISOString()
  const reg = JSON.parse(JSON.stringify(wrCiclo.value || {}))
  // Agente antigo (sem a lista das WRPICK em Held): não dá pra separar Held de "virou carrinho"
  const emHeld = held && Array.isArray(held.wrpick) ? new Map(held.wrpick.map((r) => [r[0], r])) : null
  const trocar = (r, s, em = agora) => {
    if (r.status === s) return
    if (s === 'Ready' && (r.status === 'Held' || r.status === 'Saiu')) r.voltas = (r.voltas || 0) + 1
    r.status = s
    r.desde = em
    r.hist = [...(r.hist || []), { s, em }].slice(-12)
  }
  const vistas = new Set()
  for (const a of rb.andares)
    for (const t of a.lista || []) {
      const id = String(t.tarefa || '')
      if (!id.toUpperCase().startsWith('WRPICK')) continue
      vistas.add(id)
      const s = CURTO_ST[t.status] || t.status || '?'
      const bs = [...new Set([...(t.batches || []), ...Object.keys(t.batch_tempo || {})])]
      let r = reg[id]
      if (!r) {
        // Primeira vez: Ready desde a última atualização no Manhattan (em geral quando saiu de Held)
        const at = t.atualizada_em && Date.parse(t.atualizada_em) < Date.now() ? new Date(t.atualizada_em).toISOString() : agora
        const desde = s === 'Ready' ? at : agora
        r = reg[id] = { andar: a.andar || '', tipo: tipoWr(t.transacao), batches: [], status: s, desde, primeiro: desde, voltas: 0, hist: [{ s, em: desde }] }
      } else trocar(r, s)
      r.batches = [...new Set([...(r.batches || []), ...bs])]
      r.andar = a.andar || r.andar
      r.visto = agora
      r.falta = 0
    }
  for (const [id, r] of Object.entries(reg)) {
    if (vistas.has(id)) continue
    if (emHeld && emHeld.has(id)) {
      trocar(r, 'Held')
      r.visto = agora
      r.falta = 0
      continue
    }
    // Duas leituras seguidas sem achar (as duas fotos não saem no mesmo segundo): saiu
    r.falta = (r.falta || 0) + 1
    if (r.falta >= 2 && r.status !== 'Saiu') trocar(r, 'Saiu')
  }
  const limite = Date.now() - 24 * 3600 * 1000
  const limiteSaiu = Date.now() - 2 * 3600 * 1000
  for (const [id, r] of Object.entries(reg)) {
    const v = Date.parse(r.visto || r.desde)
    if (v < limite || (r.status === 'Saiu' && Date.parse(r.desde) < limiteSaiu)) delete reg[id]
  }
  wrCiclo.value = reg
  try {
    localStorage.setItem(CHAVE_CICLO, JSON.stringify(reg))
  } catch {}
}

// Minutos parada em Ready (sem trocar de status) ou 0 se não está parada
export function paradaEmReady(tarefa, agoraMs = Date.now()) {
  const r = wrCiclo.value[tarefa]
  if (!r || r.status !== 'Ready') return 0
  const min = Math.floor((agoraMs - Date.parse(r.desde)) / 60000)
  return min >= PARADA_MIN ? min : 0
}
