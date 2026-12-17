// Avisos do sino (só a v2, sem som): calculados no navegador com os dados que o site já tem.
//   - Andar sem tarefa para montar: B2B (MT, M1, M2, M3) e E-commerce (B2C + PP) por andar
//   - Divisão sem tela (nenhuma tarefa para montar): o que tem em progresso e quanto falta pra meta
//   - Picker abaixo do padrão com pick cart aberto há mais de 1 h (dono e admin: foto "pick_cart")
//   - Tela vai acabar: o disponível acaba em menos de 30 min com os operadores de agora
//   - Projeção abaixo de 95% da meta (a partir das 02h; T1/T2 da metade do turno)
//   - Hora fechada abaixo da meta ajustada da hora
//   - Agente T3 parado ou sem login no Manhattan / site sem dados novos
//   - Pick cart trocado: operador com uma tarefa In Progress começou outra (qual deixou, qual começou e se mudou de divisão)
//   - Picker parado: vinha bipando e está há 20 min ou mais sem bipar
//   - Picker saiu de divisão abaixo da meta para uma que já bateu
//   - Sobra na hora a hora: a divisão fez mais do que a meta esperava até agora e a hora prevista para bater a meta
// Cada condição avisa uma vez quando começa; se passar e voltar, avisa de novo. A lista fica no
// navegador (localStorage) só pro turno atual.
import { ref, computed, watch } from './reativo.js'
import { ANDARES, TAXA_PADRAO, LIMITE_TELA, tarefasMontar, emProgressoDiv, LADO_DIV, paraMontar, alparDiv, operadoresAgora, caixasDoAndar, nomeCaixa, LIMITE_CAIXA } from './manhattan.js'
import { HOURS, JANTA_HOUR, WORK_HOURS } from './t3.js'
import { E, ESCALA, noHorario } from './escala.js'
const SEM_META_TELA = false
import { metaAjustada, metaBase } from './metaHora.js'

const NOME = { FTW: 'Footwear', 'APP/HDW': 'Apparel', ECOM: 'E-commerce' }
const CHAVE = 'painel-t3-alertas'
const fmt = (n) => Math.round(n || 0).toLocaleString('pt-BR')
const hhmm = (d = new Date()) => d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
const duracao = (m) => {
  const min = Math.round(m)
  return min < 60 ? `${min} min` : `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`
}

const horaBrt = (d = new Date()) => d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).slice(0, 2)
const minutoBrt = (d = new Date()) => Number(d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).slice(3, 5))

// Hora prevista para bater a meta: falta ÷ ritmo (peças/h), andando hora a hora; a janta (00h) rende a metade e o
// turno acaba às 06h. Devolve a Date prevista ou null (não bate no turno / sem ritmo).
function previsaoMeta(falta, ritmo, agora = new Date()) {
  if (!(ritmo > 0)) return null
  let t = new Date(agora)
  let resta = falta
  for (let i = 0; i < 12; i++) {
    const h = horaBrt(t)
    if (h === String(E.fim).padStart(2, '0')) return null
    const porHora = ritmo * (h === JANTA_HOUR ? 0.5 : 1)
    const minResta = 60 - minutoBrt(t)
    if ((porHora * minResta) / 60 >= resta) return new Date(t.getTime() + (resta / porHora) * 3600000)
    resta -= (porHora * minResta) / 60
    t = new Date(t.getTime() + minResta * 60000)
  }
  return null
}

// No horário do turno (T1 06h–15h, T2 15h–22h, T3 22h–06h; horário de Brasília)
const noTurno = (d = new Date()) => noHorario(d)

// Condições ativas agora: { chave: { titulo, texto, tipo } }
// Quem escolheu um andar na aba Caixas só recebe os avisos do andar dele: os do andar (sem tarefa,
// caixas, pick cart, resource batch) e os da divisão desse andar (MT/M1 Footwear, M2/M3 Apparel;
// E-commerce em todos). Os do sistema (agente parado) valem pra todo mundo.
const DIVS_DO_ANDAR = { MT: ['FTW', 'ECOM'], M1: ['FTW', 'ECOM'], M2: ['APP/HDW', 'ECOM'], M3: ['APP/HDW', 'ECOM'] }
// Divisão que já bateu a meta do turno: para de avisar sobre ela (pedido do usuário em 25/11)
export function divisoesQueBateram(producao, metas) {
  const r = new Set()
  for (const d of Object.keys(NOME)) {
    const m = Number((metas || {})[d]) || 0
    const feito = Object.values((producao || {})[d] || {}).reduce((s, v) => s + (Number(v) || 0), 0)
    if (m > 0 && feito >= m) r.add(d)
  }
  return r
}
export function condicoes(f, o) {
  const meuAndar = (f && f.estoque && f.estoque.andar) || ''
  const todas = condicoesTodas(f, o, meuAndar)
  const bateram = divisoesQueBateram(f && f.producao, f && f.metas)
  for (const k of Object.keys(todas)) if (todas[k].divisao && bateram.has(todas[k].divisao)) delete todas[k]
  if (!meuAndar) return todas
  const divs = DIVS_DO_ANDAR[meuAndar] || []
  const r = {}
  for (const [k, a] of Object.entries(todas)) {
    if (a.andar && a.andar !== meuAndar) continue
    if (a.divisao && !divs.includes(a.divisao)) continue
    r[k] = a
  }
  return r
}

function condicoesTodas(
  { tarefas, byorder = null, alpar = null, held = null, emProgresso, pickCart, manhattanHora, meiaHora = {}, ultimoBip = {}, producao, metas, agenteAviso = '', parado = '', containerSize = null, estoque = null, resourceBatch = null },
  { fresco = true, agora = new Date() } = {},
  meuAndar = '',
) {
  const r = {}
  // Avisos do sistema: valem mesmo com os dados parados
  if (agenteAviso) r['sis-agente'] = { tipo: 'agente', titulo: 'Agente T3', texto: agenteAviso }
  if (parado) r['sis-parado'] = { tipo: 'agente', titulo: 'Site sem dados novos', texto: parado }
  // O resto só com os dados do Manhattan em dia (agente parado não gera aviso velho)
  // Caixas no andar do PS (aba Caixas): menos de 50% do que o Container size pede (com o Container size em dia)
  const cs = containerSize
  const meu = estoque
  const csFresco = cs && cs.atualizado_em && agora - new Date(cs.atualizado_em) < 15 * 60 * 1000
  if (csFresco && meu && meu.andar) {
    const pede = caixasDoAndar(cs, meu.andar)
    for (const [t, p] of Object.entries(pede)) {
      const tem = (meu.caixas || {})[t]
      if (tem == null || !(p > 0) || tem >= p * LIMITE_CAIXA) continue
      r['caixa-' + meu.andar + '-' + t] = {
        andar: meu.andar,
        tipo: 'caixa',
        titulo: `${meu.andar}: caixa ${nomeCaixa(t)} abaixo de 50%`,
        texto: `O Container size pede ${fmt(p)} caixas ${nomeCaixa(t)} no ${meu.andar} e você tem ${fmt(tem)}. Faltam ${fmt(p - tem)}.`,
      }
    }
  }
  // Resource batch (dono e admin): o andar com os batches mais antigos e o carrinho com o batch mais
  // antigo. Avisa de novo quando muda o andar ou o batch mais antigo.
  const rb = resourceBatch
  const rbFresco = rb && rb.atualizado_em && agora - new Date(rb.atualizado_em) < 15 * 60 * 1000
  if (rbFresco) {
    const itens = []
    for (const a of rb.andares || [])
      for (const t of a.lista || []) {
        const desde = Object.values(t.batch_tempo || {}).map((x) => x && x.desde).filter(Boolean).sort()[0]
        if (desde) itens.push({ andar: a.andar, t, desde })
      }
    itens.sort((x, y) => (x.desde < y.desde ? -1 : 1))
    if (itens.length) {
      const v = itens[0]
      // Com andar escolhido: o carrinho com o batch mais antigo do andar dele
      const vMeu = meuAndar ? itens.find((x) => x.andar === meuAndar) : v
      const criado = new Date(v.desde)
      const idade = duracao((agora - criado) / 60000)
      // Andares do mais antigo pro mais novo (o batch mais antigo de cada um)
      const porAndar = []
      for (const x of itens) if (!porAndar.some((y) => y.andar === x.andar)) porAndar.push(x)
      r['rb-andar-' + v.andar] = {
        andar: v.andar,
        tipo: 'batch',
        titulo: `${v.andar}: andar com os batches mais antigos`,
        texto: `Batch mais antigo criado às ${hhmm(criado)} (há ${idade}).` +
          (porAndar.length > 1 ? ' Depois: ' + porAndar.slice(1).map((x, k) => `${k + 2}º ${x.andar} ${hhmm(new Date(x.desde))}`).join(', ') + '.' : ''),
      }
      if (vMeu) {
        const cMeu = new Date(vMeu.desde)
        const iMeu = duracao((agora - cMeu) / 60000)
        r['rb-cart-' + vMeu.t.tarefa + '-' + vMeu.desde] = {
          andar: vMeu.andar,
          tipo: 'batch',
          titulo: `Batch mais antigo${meuAndar ? ' do ' + meuAndar : ''}: ${vMeu.t.carrinho || 'sem carrinho'} · ${vMeu.andar}`,
          texto: `Criado às ${hhmm(cMeu)} (há ${iMeu}). Carrinho ${vMeu.t.carrinho || '—'}, andar ${vMeu.andar}, current user ${vMeu.t.usuario || '—'}, tarefa ${vMeu.t.tarefa}.`,
        }
      }
    }
  }
  if (!fresco) return r
  const t = (tipo, andar) => Number(((tarefas[tipo] || {})[andar] || {}).tarefas) || 0
  const temAndar = (tipo, andar) => !!(tarefas[tipo] || {})[andar]

  // 1. Andar sem tarefa para montar
  for (const a of ANDARES) {
    if (temAndar('B2B', a) && t('B2B', a) === 0)
      r['andar-B2B-' + a] = { andar: a, divisao: ['MT', 'M1'].includes(a) ? 'FTW' : 'APP/HDW', tipo: 'andar', titulo: `B2B acabou no ${a}`, texto: `Nenhuma tarefa B2B para montar no ${a}.` }
    if ((temAndar('B2C', a) || temAndar('PP', a)) && t('B2C', a) + t('PP', a) === 0)
      r['andar-ECOM-' + a] = { andar: a, divisao: 'ECOM', tipo: 'andar', titulo: `E-commerce acabou no ${a}`, texto: `Nenhuma tarefa B2C nem PP para montar no ${a}.` }
  }

  // 2. Divisão sem tela
  const qtd = tarefasMontar(tarefas)
  const prog = emProgressoDiv(emProgresso)
  for (const d of Object.keys(LIMITE_TELA)) {
    if (SEM_META_TELA || qtd[d] > LIMITE_TELA[d]) continue
    const feito = Object.values(producao[d] || {}).reduce((s, v) => s + (Number(v) || 0), 0)
    const meta = Number(metas[d]) || 0
    const falta = meta ? Math.max(meta - feito, 0) : null
    const p = prog[d]
    r['tela-' + d] = {
      divisao: d,
      tipo: 'tela',
      titulo: `${NOME[d]} sem tela`,
      texto:
        `Nenhuma tarefa para montar. ` +
        `Em progresso: ${fmt(p.total)} peças em ${p.tarefas} tarefa${p.tarefas === 1 ? '' : 's'}. ` +
        (falta == null ? 'Sem meta definida.' : falta > 0 ? `Falta para a meta: ${fmt(falta)} peças.` : 'A meta já foi batida.'),
    }
  }

  // 3. Picker abaixo do padrão com pick cart há mais de 1 h
  const agoraMs = agora.getTime()
  for (const c of (pickCart && pickCart.lista) || []) {
    if (c.status !== 'In Progress' || !c.usuario || !c.tempo || !c.tempo.desde) continue
    const min = (agoraMs - new Date(c.tempo.desde).getTime()) / 60000
    if (!(min > 60)) continue
    // Divisão do picker: onde bipou mais no turno; peças/h = peças ÷ horas em que bipou
    let melhor = null
    for (const [d, ops] of Object.entries(manhattanHora || {})) {
      const horas = Object.values(ops[c.usuario] || {}).map(Number).filter((v) => v > 0)
      const pecas = horas.reduce((s, v) => s + v, 0)
      if (pecas && (!melhor || pecas > melhor.pecas)) melhor = { d, pecas, horas: horas.length }
    }
    if (!melhor || !TAXA_PADRAO[melhor.d]) continue
    const pph = melhor.pecas / melhor.horas
    if (pph >= TAXA_PADRAO[melhor.d]) continue
    r['cart-' + c.usuario + '-' + c.tarefa] = {
      andar: c.andar || '',
      tipo: 'cart',
      titulo: `${c.usuario}: pick cart há ${duracao(min)}`,
      texto:
        `${c.carrinho || 'Carrinho'} (${c.tarefa}, ${c.andar || '—'}) sem atualizar desde ${hhmm(new Date(c.tempo.desde))}. ` +
        `${NOME[melhor.d]}: ${fmt(pph)} peças/h no turno, abaixo do padrão de ${TAXA_PADRAO[melhor.d]}.`,
    }
  }

  // 6a. Carrinho multinível iniciado: tarefa In Progress (Em progresso) com linhas em mais de um andar.
  // Avisa uma vez por tarefa (quando aparece); a mesma tarefa pode vir em mais de um lado: junta os andares.
  if (fresco) {
    const ORDEM = ['M3', 'M2', 'M1', 'MT']
    const multi = {}
    for (const x of Object.values((emProgresso && emProgresso.lados) || {}))
      for (const t of (x && x.lista) || []) {
        if (!t.tarefa) continue
        const m = (multi[t.tarefa] ||= { ...t, andares: [], pecas: 0, faltam: 0 })
        m.andares = [...new Set([...m.andares, ...(t.andares || [])])]
        m.pecas += Number(t.pecas) || 0
        m.faltam += Number(t.faltam) || 0
      }
    for (const t of Object.values(multi)) {
      if (t.andares.length < 2) continue
      const origem = String(t.origem || '').slice(0, 2)
      // rota: começa no andar da origem, depois de cima pra baixo (como nos cards de multinível)
      const rota = [...(t.andares.includes(origem) ? [origem] : []), ...ORDEM.filter((a) => a !== origem && t.andares.includes(a))]
      r['multi-' + t.tarefa] = {
        andar: t.andares.includes(origem) ? origem : '',
        tipo: 'multi',
        titulo: `${t.usuario || 'Alguém'} iniciou carrinho multinível ${rota.join(' → ')}`,
        texto: `${t.carrinho || 'Carrinho'} (${t.tarefa}): ${fmt(t.pecas)} peças, faltam ${fmt(t.faltam)}.`,
      }
    }
  }

  // 6b. Pick cart trocado: o mesmo operador como current user em 2+ tarefas In Progress (Em progresso).
  // A mais nova (atribuída por último; sem data, a de número maior) é a que ele começou; as outras ele deixou.
  const dataManh = (iso) => (iso ? new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z').getTime() : NaN)
  const andarDe = (t) => (String(t.origem || '').match(/^(M[123T])/i) || [])[1] || (t.andares || [])[0] || ''
  const porOp = {}
  for (const [lado, x] of Object.entries((emProgresso && emProgresso.lados) || {}))
    for (const t of (x && x.lista) || []) if (t.usuario) (porOp[t.usuario] = porOp[t.usuario] || []).push({ ...t, div: LADO_DIV[lado], andar: andarDe(t) })
  for (const [op, l] of Object.entries(porOp)) {
    if (l.length < 2) continue
    const quando = (t) => (isNaN(dataManh(t.atribuida_em)) ? -Infinity : dataManh(t.atribuida_em))
    l.sort((a, b) => quando(a) - quando(b) || String(a.tarefa).localeCompare(String(b.tarefa)))
    const nova = l[l.length - 1]
    const desc = (t) => `${t.carrinho || 'sem carrinho'} (${t.tarefa}, ${t.andar || '—'})`
    for (const velha of l.slice(0, -1)) {
      const mesma = velha.div === nova.div
      r['troca-' + op + '-' + velha.tarefa + '-' + nova.tarefa] = {
        andar: nova.andar,
        divisao: nova.div,
        tipo: 'troca',
        titulo: `${op} começou outro pick cart`,
        texto:
          `Deixou ${desc(velha)} em progresso com ${fmt(velha.faltam)} peças faltando e começou ${desc(nova)}` +
          (isFinite(quando(nova)) ? ` às ${hhmm(new Date(quando(nova)))}` : '') +
          '. ' +
          (mesma ? `Na mesma divisão (${NOME[nova.div] || nova.div}).` : `Saiu de ${NOME[velha.div] || velha.div} e foi para ${NOME[nova.div] || nova.div}.`),
      }
    }
  }

  const hAgora = horaBrt(agora)
  const idx = HOURS.indexOf(hAgora)
  const montar = paraMontar(tarefas, byorder)
  for (const d of Object.keys(LIMITE_TELA)) {
    const porHora = producao[d] || {}
    const feito = Object.values(porHora).reduce((s, v) => s + (Number(v) || 0), 0)
    const meta = SEM_META_TELA ? 0 : Number(metas[d]) || 0

    // 4. Tela vai acabar em menos de 30 min (antes de ficar sem tela)
    if (!SEM_META_TELA && !r['tela-' + d]) {
      const disp = montar[d].total + prog[d].total
      const ops = operadoresAgora(meiaHora, d, agora).n
      const ritmo = ops * (TAXA_PADRAO[d] || 0)
      if (ritmo > 0 && disp > 0) {
        const min = (disp / ritmo) * 60
        if (min < 30)
          r['acaba-' + d] = {
            divisao: d,
            tipo: 'acaba',
            titulo: `${NOME[d]}: tela acaba em ~${Math.max(1, Math.round(min))} min`,
            texto: `Disponível ${fmt(disp)} peças (para montar ${fmt(montar[d].total)} + em progresso ${fmt(prog[d].total)}) para ${ops} operadores no ritmo de ${TAXA_PADRAO[d]} peças/h.`,
          }
      }
    }
    // 4b. Tela B2B + Alpar perto de acabar (< 30 min) e a divisão tem tarefas em Held: liberar o Held
    if (d !== 'ECOM') {
      const andaresDiv = d === 'FTW' ? ['MT', 'M1'] : ['M2', 'M3']
      const alp = alparDiv(alpar)[d] || { total: 0 }
      const dispB2b = montar[d].total + alp.total + prog[d].total
      const opsB2b = operadoresAgora(meiaHora, d, agora).n
      const ritmoB2b = opsB2b * (TAXA_PADRAO[d] || 0)
      let heldTarefas = 0
      let heldPecas = 0
      for (const [tipo, porAndar] of Object.entries((held && held.tipos) || {})) {
        if (tipo !== 'B2B' && !/ALPAR/i.test(tipo)) continue
        for (const a of andaresDiv) {
          heldTarefas += Number(((porAndar || {})[a] || {}).tarefas) || 0
          heldPecas += Number(((porAndar || {})[a] || {}).pecas) || 0
        }
      }
      if (ritmoB2b > 0 && heldTarefas > 0) {
        const min = (dispB2b / ritmoB2b) * 60
        if (min < 30)
          r['held-' + d] = {
            divisao: d,
            tipo: 'acaba',
            titulo: `${NOME[d]}: tela B2B/Alpar acaba em ~${Math.max(1, Math.round(min))} min e tem Held`,
            texto: `${fmt(heldTarefas)} tarefas em Held (${fmt(heldPecas)} peças) no ${andaresDiv.join('/')}: liberar o Held. Disponível ${fmt(dispB2b)} peças (B2B ${fmt(montar[d].total)} + Alpar ${fmt(alp.total)} + em progresso ${fmt(prog[d].total)}) para ${opsB2b} operadores.`,
          }
      }
    }
    if (!meta || idx < 0) continue

    // Horas de trabalho fechadas (sem a janta) e o ritmo delas
    const fechadas = WORK_HOURS.filter((h) => HOURS.indexOf(h) < idx)
    const restantes = WORK_HOURS.filter((h) => HOURS.indexOf(h) >= idx)

    // 5. Projeção abaixo de 95% da meta, a partir das 02h: ritmo médio das horas fechadas
    //    × o que falta de horas de trabalho (a hora atual conta só o que resta dela)
    if (idx >= (HOURS.includes('02') ? HOURS.indexOf('02') : Math.floor(HOURS.length / 2)) && fechadas.length) {
      const ritmo = fechadas.reduce((s, h) => s + (Number(porHora[h]) || 0), 0) / fechadas.length
      const fracAtual = hAgora === JANTA_HOUR ? 0 : (60 - minutoBrt(agora)) / 60
      const horasFaltam = restantes.filter((h) => h !== hAgora).length + fracAtual
      const proj = feito + ritmo * horasFaltam
      if (proj < meta * 0.95)
        r['proj-' + d] = {
          divisao: d,
          tipo: 'proj',
          titulo: `${NOME[d]}: projeção ${Math.round((proj / meta) * 100)}% da meta`,
          texto: `No ritmo das horas fechadas (${fmt(ritmo)} peças/h) fecha com ~${fmt(proj)} de ${fmt(meta)}. Feito até agora: ${fmt(feito)}.`,
        }
    }

    // 9. Sobra na hora a hora: feito acima do esperado até agora (meta base de cada hora fechada + a parte que já
    //    passou da hora atual; a mesma meta base da grade Hora a hora). Avisa a cada 1 hora média de sobra (meta ÷ horas).
    //    Só enquanto a divisão não bateu a meta do turno (depois disso o aviso é outro).
    if (feito < meta) {
      const base = metaBase(meta)
      const fracAgora = minutoBrt(agora) / 60
      const esperado = HOURS.filter((h) => HOURS.indexOf(h) < idx).reduce((s, h) => s + (base[h] || 0), 0) + (base[hAgora] || 0) * fracAgora
      const sobra = feito - esperado
      const passo = meta / HOURS.length
      if (passo > 0 && sobra >= passo) {
        const nivel = Math.floor(sobra / passo)
        // Previsão no ritmo médio das horas de trabalho fechadas
        const ritmoF = fechadas.length ? fechadas.reduce((s, h) => s + (Number(porHora[h]) || 0), 0) / fechadas.length : 0
        const prev = previsaoMeta(meta - feito, ritmoF, agora)
        r['sobra-' + d + '-' + nivel] = {
          divisao: d,
          tipo: 'sobra',
          titulo: `${NOME[d]}: ${fmt(sobra)} peças de sobra na hora a hora`,
          texto: `Feito ${fmt(feito)}; a meta esperava ${fmt(esperado)} até agora. Faltam ${fmt(meta - feito)} de ${fmt(meta)}: ${prev ? 'no ritmo das horas fechadas (' + fmt(ritmoF) + ' peças/h) bate a meta por volta das ' + hhmm(prev) : ritmoF > 0 ? 'no ritmo das horas fechadas (' + fmt(ritmoF) + ' peças/h) não bate a meta até 06h' : 'ainda sem hora fechada para prever'}.`,
        }
      }
    }

    // 6. Hora fechada abaixo da meta ajustada (o que faltava ÷ horas de trabalho que restavam)
    const ultima = fechadas[fechadas.length - 1]
    if (ultima && hAgora !== ultima) {
      // Mesma meta ajustada da grade Hora a hora (22h, 00h, 01h e 05h com 50%)
      const hd = Object.fromEntries(HOURS.map((h) => [h, Number(porHora[h]) || 0]))
      const alvo = metaAjustada(hd, meta, hAgora)[ultima] || 0
      const fez = Number(porHora[ultima]) || 0
      if (alvo > 0 && fez < alvo)
        r['hora-' + d + '-' + ultima] = {
          divisao: d,
          tipo: 'hora',
          titulo: `${NOME[d]}: ${ultima}h fechou abaixo`,
          texto: `Fez ${fmt(fez)} peças na hora; precisava de ${fmt(alvo)} para seguir no ritmo da meta (${fmt(meta)}).`,
        }
    }
  }

  // 8. Picker saiu de divisão ABAIXO da meta para uma que JÁ BATEU: bipou 50+ peças na divisão de antes (último bip
  //    lá há até 60 min) e agora bipa na outra (último bip há até 15 min, depois do de antes).
  if (!SEM_META_TELA) {
    const pctMeta = (d) => {
      const m = Number(metas[d]) || 0
      if (!m) return null
      return Object.values(producao[d] || {}).reduce((s, v) => s + (Number(v) || 0), 0) / m
    }
    const pcts = Object.fromEntries(Object.keys(NOME).map((d) => [d, pctMeta(d)]))
    const porOp = {} // operador -> [{ d, ultimo, pecas }]
    for (const [d, ops] of Object.entries(ultimoBip || {}))
      for (const [op, x] of Object.entries(ops || {})) if (x && x.ultimo) (porOp[op] ||= []).push({ d, ult: new Date(x.ultimo), pecas: Number(x.pecas) || 0 })
    for (const [op, l] of Object.entries(porOp)) {
      if (l.length < 2) continue
      l.sort((a, b) => b.ult - a.ult)
      const [agoraEm, antes] = l
      const minAgora = (agora - agoraEm.ult) / 60000
      const minAntes = (agora - antes.ult) / 60000
      if (minAgora > 15 || minAntes > 60 || antes.pecas < 50) continue
      const pA = pcts[antes.d], pB = pcts[agoraEm.d]
      if (pA == null || pB == null || pA >= 1 || pB < 1) continue
      const falta = (Number(metas[antes.d]) || 0) - Object.values(producao[antes.d] || {}).reduce((s, v) => s + (Number(v) || 0), 0)
      r['saiu-' + op + '-' + antes.d + '-' + agoraEm.d] = {
        divisao: antes.d,
        tipo: 'saiu',
        titulo: `${op} saiu de ${NOME[antes.d]} (${Math.round(pA * 100)}% da meta) para ${NOME[agoraEm.d]}`,
        texto: `Bipou em ${NOME[antes.d]} até ${hhmm(antes.ult)} (${fmt(antes.pecas)} peças no turno lá) e agora bipa em ${NOME[agoraEm.d]}, que já bateu a meta. ${NOME[antes.d]} ainda precisa de ${fmt(falta)} peças.`,
      }
    }
  }

// Minutos sem bipar SEM contar a janta (1 h a partir de jantaH, horário de Brasília: T3 00h–01h): quem para na janta não está
// parado nem largou o carrinho. Ex. (T3): último bip 23:55, agora 01:10 -> 15 min.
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

  // 7. Picker parado: bipou 50 peças ou mais na divisão e está há 20 min (até 2 h) sem bipar.
  //    Fora da conta: a hora da janta e a volta dela.
  const minAgora = minutoBrt(agora)
  // Hora da janta da escala (T1 11h, T2 19h, T3 00h) e a volta dela (até :20 da hora seguinte): sem aviso
  const hJanta = String(E.janta || 0).padStart(2, '0')
  const hVolta = String((E.janta || 0) + 1).padStart(2, '0')
  if (hAgora !== hJanta && !(hAgora === hVolta && minAgora < 20)) {
    for (const [d, ops] of Object.entries(ultimoBip || {})) {
      for (const [op, x] of Object.entries(ops || {})) {
        if (!x || !x.ultimo || (Number(x.pecas) || 0) < 50) continue
        const ult = new Date(x.ultimo)
        const min = minSemBip(ult, agora, E.janta || 0) // sem contar a janta (T3 00h–01h)
        if (min == null || min < 20 || min > 120) continue
        if (horaBrt(ult) === String(((E.janta || 0) + 23) % 24).padStart(2, '0') && hAgora === hVolta) continue // parou pra janta
        // Se depois bipou em outra divisão, não está parado
        const outra = Object.entries(ultimoBip).some(([d2, o2]) => d2 !== d && o2[op] && new Date(o2[op].ultimo) > ult)
        if (outra) continue
        r['parado-' + op + '-' + x.ultimo] = {
          divisao: d,
          tipo: 'parado',
          titulo: `${op} parado há ${duracao(min)}`,
          texto: `Último bip em ${NOME[d] || d} às ${hhmm(ult)} (${fmt(x.pecas)} peças no turno nessa divisão).`,
        }
      }
    }
  }
  return r
}

// usaPopup(): dono e admin recebem a janela; os leitores recebem o cartão do canto
// inerte: janela à parte (?janela=detalhes) — não avalia nem registra (a aba do site é quem avisa)
export function usarAlertas(fontes, { usaPopup = () => false, inerte = false } = {}) {
  const lista = ref([]) // [{ id, chave, tipo, titulo, texto, hora, lido }]
  const toasts = ref([])
  const popups = ref([]) // sem tela e agente parado: janela que fica até clicar em "Entendi"
  let ativos = null // chaves ativas na última conta (null = ainda não contou)
  let turnoSalvo = ''

  function salvar() {
    try {
      localStorage.setItem(CHAVE, JSON.stringify({ turno: turnoSalvo, lista: lista.value.slice(0, 100) }))
    } catch (e) {}
  }
  function carregar(turno) {
    turnoSalvo = turno
    try {
      const s = JSON.parse(localStorage.getItem(CHAVE) || 'null')
      lista.value = s && s.turno === turno ? s.lista || [] : []
    } catch (e) {
      lista.value = []
    }
    ativos = null
  }

  function avaliar() {
    const f = fontes()
    if (!f.turno) return
    if (f.turno !== turnoSalvo) carregar(f.turno)
    // Dados do Manhattan velhos (agente parado) não geram aviso
    const fresco = !!f.tarefasAtualizado && Date.now() - new Date(f.tarefasAtualizado).getTime() < 15 * 60 * 1000
    if (!noTurno()) {
      ativos = null
      return
    }
    const agora = condicoes(f, { fresco })
    const primeira = ativos === null
    for (const [chave, c] of Object.entries(agora)) {
      if (ativos && ativos.has(chave)) continue
      // Ao abrir o site, o que já estava valendo entra na lista sem pular na tela
      if (primeira && lista.value.some((a) => a.chave === chave && !a.encerrado)) continue
      const a = { id: Date.now() + '-' + chave, chave, ...c, hora: hhmm(), lido: false }
      lista.value = [a, ...lista.value]
      // Caixa no andar: o pop-up é de quem informou as caixas (vale também ao abrir o site)
      if (a.tipo === 'caixa') {
        popups.value = [...popups.value, a]
      } else if (!primeira && (a.tipo === 'tela' || a.tipo === 'agente') && usaPopup()) {
        popups.value = [...popups.value, a]
      } else if (!primeira) {
        toasts.value = [a, ...toasts.value].slice(0, 3)
        setTimeout(() => (toasts.value = toasts.value.filter((x) => x.id !== a.id)), 60 * 1000)
      }
    }
    // O que deixou de valer fica marcado (pode avisar de novo depois)
    // (a hora fechada abaixo não "normaliza": fica como registro)
    for (const a of lista.value) if (!a.encerrado && a.tipo !== 'hora' && a.tipo !== 'monitor' && a.tipo !== 'prio' && a.tipo !== 'ecomlib' && a.tipo !== 'cons' && !(a.chave in agora)) a.encerrado = hhmm()
    ativos = new Set(Object.keys(agora))
    salvar()
  }

  const naoLidos = computed(() => lista.value.filter((a) => !a.lido).length)
  function marcarLidos() {
    if (!naoLidos.value) return
    lista.value = lista.value.map((a) => ({ ...a, lido: true }))
    salvar()
  }
  function limpar() {
    lista.value = []
    salvar()
  }
  // Abriu a tela: os avisos dela contam como lidos (some o número no menu)
  function marcarTipos(tipos) {
    if (!lista.value.some((a) => !a.lido && tipos.includes(a.tipo))) return
    lista.value = lista.value.map((a) => (tipos.includes(a.tipo) ? { ...a, lido: true } : a))
    salvar()
  }
  function fecharToast(id) {
    toasts.value = toasts.value.filter((x) => x.id !== id)
  }

  let timer = null
  if (!inerte) {
    watch(fontes, avaliar, { deep: true })
    timer = setInterval(avaliar, 60 * 1000)
  }
  function fecharPopup() {
    const [a, ...resto] = popups.value
    popups.value = resto
    if (a) {
      lista.value = lista.value.map((x) => (x.id === a.id ? { ...x, lido: true } : x))
      salvar()
    }
  }
  // Aviso avulso (ex.: Monitorar: tarefa mudou de status): entra no sino e no balão, sem pop-up
  function registrar({ chave, tipo, titulo, texto }, { toast = true } = {}) {
    if (inerte) return
    const a = { id: Date.now() + '-' + chave, chave, tipo, titulo, texto, hora: hhmm(), lido: false }
    lista.value = [a, ...lista.value]
    if (toast) {
      toasts.value = [a, ...toasts.value].slice(0, 3)
      setTimeout(() => (toasts.value = toasts.value.filter((x) => x.id !== a.id)), 60 * 1000)
    }
    salvar()
  }
  return { lista, naoLidos, toasts, popups, avaliar, marcarLidos, marcarTipos, limpar, fecharToast, fecharPopup, registrar, parar: () => clearInterval(timer) }
}
