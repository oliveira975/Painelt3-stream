// Meta da hora (a mesma da grade "Hora a hora · peças x meta ajustada" da Análise).
// Usada na Análise e nos gráficos de produção por hora da Visão geral (linha tracejada).
import { reactive, ref } from './reativo.js'
import { HOURS } from './t3.js'
import { E, ESCALA } from './escala.js'

// Horas com meta: as do turno (T1 06h-14h, T2 15h-21h, T3 22h-05h), a hora da janta/almoço inclusive.
export const META_HOURS = HOURS
// Porcentagem de cada hora (100% = meta ÷ nº de horas com meta). Configurada no ⚙ da grade
// "Hora a hora" (tabela t3_meta_horas, pelo Worker). Hora sem % fixa é automática: divide por
// igual o que sobra, pra soma continuar = 100% × nº de horas. Padrão (regra antiga do T3):
// 22h, 00h, 01h e 05h com 50% e as outras automáticas (150%); T1/T2: o almoço (11h, 19h) com 0%, como no Dashboard.
export const PCTS_PADRAO = E.pctsPadrao
export const pctsFixas = ref({ ...PCTS_PADRAO })
// % efetiva de cada hora a partir das fixas (as automáticas dividem o resto; sem automática e a
// soma diferente do total, ajusta todas na proporção)
export function pctsEfetivas(fixas, horas = META_HOURS) {
  const total = 100 * horas.length
  const fix = horas.filter((h) => fixas[h] != null && fixas[h] !== '')
  const auto = horas.filter((h) => !fix.includes(h))
  const somaFix = fix.reduce((s, h) => s + Number(fixas[h]), 0)
  const r = {}
  if (auto.length) {
    const cada = Math.max(total - somaFix, 0) / auto.length
    for (const h of horas) r[h] = fix.includes(h) ? Number(fixas[h]) : cada
  } else {
    for (const h of horas) r[h] = somaFix > 0 ? (Number(fixas[h]) * total) / somaFix : 100
  }
  return r
}
// Peso de cada hora (1 = meta/hora média). Reativo: muda na hora em que a config muda.
export const PESO = reactive({})
function recalcular() {
  const p = pctsEfetivas(pctsFixas.value)
  for (const h of META_HOURS) PESO[h] = p[h] / 100
}
recalcular()
export function definirPcts(fixas) {
  pctsFixas.value = { ...(fixas || PCTS_PADRAO) }
  recalcular()
}
export const somaPesos = (hs) => hs.reduce((s, h) => s + PESO[h], 0)
// Config do Worker: { escala, pcts, atualizado_em, atualizado_por, pode }
export const configPcts = ref({ escala: ESCALA, pode: false, atualizado_em: null, atualizado_por: '' })
export async function carregarPcts(escala = ESCALA) {
  try {
    const r = await fetch('/api/meta-horas?escala=' + escala)
    const j = await r.json().catch(() => ({}))
    if (!r.ok) return
    configPcts.value = { escala: j.escala, pode: !!j.pode, atualizado_em: j.atualizado_em, atualizado_por: j.atualizado_por || '' }
    definirPcts(j.pcts || PCTS_PADRAO)
  } catch {
    // sem rede: fica com o que tinha (ou o padrão)
  }
}
export async function salvarPcts(fixas) {
  const r = await fetch('/api/meta-horas', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ escala: configPcts.value.escala, pcts: fixas }),
  })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
  await carregarPcts(configPcts.value.escala)
}
// Texto curto das horas fixas, ex.: "22h 50%, 00h 50%"
export const resumoPcts = (fixas = pctsFixas.value) =>
  META_HOURS.filter((h) => fixas[h] != null).map((h) => `${h}h ${fixas[h]}%`).join(', ')

// Hora do relógio de Brasília ("22", "03"…)
export function horaAgora() {
  return new Date().toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', hour12: false }).slice(0, 2)
}

// Hora já fechada: fora da janela do turno (ex.: 22h-05h) o turno inteiro fechou.
export function horaFechada(h, agoraH) {
  const idxNow = HOURS.indexOf(agoraH)
  return idxNow === -1 || HOURS.indexOf(h) < idxNow
}

// Meta base de cada hora (sem ajuste): meta ÷ 8 × peso da hora.
export function metaBase(meta) {
  if (meta <= 0) return {}
  return Object.fromEntries(META_HOURS.map((h) => [h, (meta / META_HOURS.length) * PESO[h]]))
}

// Meta ajustada por hora: o que faltou (ou sobrou) nas horas anteriores é
// redividido entre as horas com meta que ainda restam, incluindo a própria,
// proporcional ao peso de cada uma.
//   hora fechada: (meta - produzido antes dela) × peso / pesos das horas dela em diante
//   hora aberta:  (meta - produzido nas horas fechadas) × peso / pesos das horas abertas
// hd = { "22": peças, "23": peças, … }
// Hora com 0% no fim do turno: sem divisão por zero
const dividir = (a, b) => (b > 0 ? a / b : 0)
export function metaAjustada(hd, meta, agoraH = horaAgora()) {
  const out = {}
  if (meta <= 0) return out
  const fechada = (h) => horaFechada(h, agoraH)
  let antes = 0
  const abertas = META_HOURS.filter((h) => !fechada(h))
  const fechadoTotal = HOURS.filter(fechada).reduce((s, h) => s + (hd[h] || 0), 0)
  for (const h of HOURS) {
    if (fechada(h)) {
      const restantes = META_HOURS.slice(META_HOURS.indexOf(h))
      out[h] = dividir(Math.max(meta - antes, 0) * PESO[h], somaPesos(restantes))
    } else {
      out[h] = dividir(Math.max(meta - fechadoTotal, 0) * PESO[h], somaPesos(abertas))
    }
    antes += hd[h] || 0
  }
  return out
}
