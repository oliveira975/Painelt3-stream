// Tela × equipe: com a tela (demanda pendente do labor plan) e as pessoas bipando
// na hora (Dashboard Produção), quanto tempo leva pra zerar a tela e, quando a tela
// acabou, quantas peças o time deixou de bipar. Ritmo = peças/pessoa/hora padrão
// de cada divisão (o que bate a meta). Usado na Análise (ao vivo) e no Histórico.
import { HOURS } from './t3.js'

export const TAXA_PADRAO = { 'APP/HDW': 220, FTW: 160, ECOM: 120 }

// Hora "sem tela": a tela ficou abaixo de 600 peças por 5 min ou mais na hora
// (somado; o agente lê o labor plan a cada minuto)
export const SEM_TELA = 600 // igual ao 600 da t3_sync_labor (supabase/t3-labor-hora.sql)
export const MIN_SEM_TELA = 5

// Tela por hora de uma divisão já contando o Manhattan: o Agente T3 grava TELA_MANH_<div>
// = a tela, ou 0 quando o Manhattan não tem tarefa da divisão pra montar. Menor e última
// tela continuam as do labor plan; o tempo sem tela vem da chave do Manhattan (quando há),
// e semTarefa é o que passou sem tela só por falta de tarefa no Manhattan.
//   porChave: { chave: { hora: { min, ultima, seg } } }
export function telaComManhattan(porChave, div) {
  const tela = porChave[div] || {}
  const manh = porChave['TELA_MANH_' + div] || {}
  const r = {}
  for (const h of new Set([...Object.keys(tela), ...Object.keys(manh)])) {
    const t = tela[h]
    const m = manh[h]
    const segTela = t ? t.seg || 0 : 0
    const seg = Math.max(segTela, m ? m.seg || 0 : 0)
    r[h] = { min: t ? t.min : m.min, ultima: t ? t.ultima : m.ultima, seg, semTarefa: seg - segTela }
  }
  return r
}

// Horas do turno, uma linha por hora com algum dado.
//   producao: {hora: peças} · pessoas: {hora: nº} · tela: {hora: {min, ultima, seg}}
//   horaAtual: a hora em andamento é a última linha (null no Histórico: turno fechado)
//   Padrão = pessoas × taxa da hora cheia. Perdidas = padrão ÷ 60 × minutos sem tela.
export function horasTela(div, { producao = {}, pessoas = {}, tela = {}, horaAtual = null }) {
  const taxa = TAXA_PADRAO[div] || 0
  const fim = horaAtual ? HOURS.indexOf(horaAtual) : HOURS.length - 1
  const linhas = []
  HOURS.forEach((h, i) => {
    if (fim >= 0 && i > fim) return
    const p = pessoas[h] || 0
    const real = producao[h] || 0
    const t = tela[h] || null
    if (!p && !real && !t) return
    const capacidade = p * taxa
    const minSem = t ? Math.round((t.seg || 0) / 60) : 0
    const semTela = !!t && minSem >= MIN_SEM_TELA
    linhas.push({
      hora: h,
      pessoas: p,
      capacidade,
      real,
      telaMin: t ? t.min : null,
      telaFim: t ? t.ultima : null,
      minSem,
      // Minutos sem tela só porque o Manhattan estava sem tarefa da divisão
      minSemTarefa: t ? Math.round((t.semTarefa || 0) / 60) : 0,
      semTela,
      // Sem tela: o padrão por minuto × os minutos sem tela
      perdidas: semTela ? Math.round((capacidade / 60) * minSem) : 0,
      aberta: h === horaAtual,
    })
  })
  return linhas
}

// Em quantas horas zera a tela, no ritmo padrão com as pessoas da hora.
// pessoas: a hora em andamento se já tem 10 min (antes disso a contagem ainda está
// subindo), senão a última hora com gente.
export function zerarTela(div, { telaAgora, pessoas = {}, horaAtual, minAtual }) {
  const taxa = TAXA_PADRAO[div] || 0
  let p = 0
  let de = null
  const i = HOURS.indexOf(horaAtual)
  if (i >= 0 && minAtual >= 10 && pessoas[horaAtual] > 0) {
    p = pessoas[horaAtual]
    de = horaAtual
  } else {
    for (let j = (i >= 0 ? i : HOURS.length) - 1; j >= 0; j--)
      if (pessoas[HOURS[j]] > 0) {
        p = pessoas[HOURS[j]]
        de = HOURS[j]
        break
      }
  }
  const ritmo = p * taxa
  return { pessoas: p, deHora: de, ritmo, horas: ritmo > 0 && telaAgora != null ? telaAgora / ritmo : null }
}

// 1,75 h -> "1h45"
export function duracao(h) {
  if (h == null || !isFinite(h)) return '—'
  const min = Math.round(h * 60)
  if (min < 60) return `${min} min`
  return `${Math.floor(min / 60)}h${String(min % 60).padStart(2, '0')}`
}
