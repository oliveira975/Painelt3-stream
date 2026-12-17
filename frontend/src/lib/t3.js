// Regras do turno compartilhadas entre as abas. As horas são as do turno que a pessoa vê
// (escala.js): T1 06h–14h, T2 15h–21h, T3 22h–05h.
import { E } from './escala.js'
export const HOURS = E.horas
export const JANTA_HOUR = E.jantaHora // janta/almoço
// Horas de coleta: todas exceto a Janta (fora da divisão da meta).
export const WORK_HOURS = HOURS.filter((h) => h !== JANTA_HOUR)

// Site: metas do turno vindas do Supabase (o App preenche; o app Meta T3 é quem digita)
import { reactive } from './reativo.js'
export const metas = reactive({})
export function readMeta(div) {
  return metas[div] || 0
}

// Horas do turno que uma ocorrência cobre ("01:10"–"01:35" -> ['01']; sem fim, só a
// hora do início). Na ordem do turno (22h..05h); horas fora do turno ficam de fora.
export function horasDaOcorrencia(o) {
  const ini = HOURS.indexOf(String(o.inicio || '').slice(0, 2))
  const fim = o.fim ? HOURS.indexOf(String(o.fim).slice(0, 2)) : ini
  if (ini === -1) return fim === -1 ? [] : [HOURS[fim]]
  return HOURS.slice(ini, (fim === -1 || fim < ini ? HOURS.length - 1 : fim) + 1)
}

// Sistema de ocorrências (painel na Análise, ⚠ na grade e no Histórico): oculto por
// enquanto. O código e a tabela t3_ocorrencias continuam; true mostra de novo.
export const OCORRENCIAS_ATIVAS = false
