// Foto de uma tela do Manhattan (o coletor da API local grava a cada 1 min), lida pela API.
//   const { dados, erro, carregando, lido, carregar } = usePainel('pick_cart')
import { useCallback, useEffect, useMemo, useState } from 'react'

export const ANDARES = ['MT', 'M1', 'M2', 'M3']
export const fmt = (n) => (n == null || isNaN(n) ? '—' : Math.round(n).toLocaleString('pt-BR'))
// Posição dos totes no carrinho pelo planned slot (igual ao t3-cli e ao painel): slots numéricos na
// posição deles, em blocos de 3 (1–3, 4–6…), com os vazios no meio; sem slot ou não numérico vai pro fim.
export function gradeSlots(slots) {
  const temSlot = (s) => s != null && String(s).trim() !== ''
  if (!slots.some(temSlot)) return []
  const num = (s) => {
    const n = temSlot(s) && /^\d+$/.test(String(s).trim()) ? Number(String(s).trim()) : 0
    return n >= 1 && n <= 60 ? n : 0
  }
  const maior = Math.max(0, ...slots.map(num))
  const grade = Array(Math.ceil(maior / 3) * 3).fill(null)
  const resto = []
  slots.forEach((s, i) => {
    const n = num(s)
    if (n && grade[n - 1] === null) grade[n - 1] = i
    else resto.push(i)
  })
  return [
    ...grade.map((i, k) => ({ slot: String(k + 1), i })),
    ...resto.map((i) => ({ slot: temSlot(slots[i]) ? String(slots[i]).trim() : '?', i })),
  ]
}
export const classeStatus = (s) => ({ 'Ready For Assignment': 'ready', Assigned: 'assigned', 'In Progress': 'progress' })[s] || ''

export async function lerPainel(chave) {
  const r = await fetch('/api/painel?chave=' + chave)
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
  return j
}

export function usePainel(chave, intervalo = 60 * 1000) {
  const [dados, setDados] = useState(null)
  const [atualizado, setAtualizado] = useState(null)
  const [erro, setErro] = useState('')
  const [carregando, setCarregando] = useState(false)
  const carregar = useCallback(async () => {
    setCarregando(true)
    try {
      const j = await lerPainel(chave)
      setDados(j.dados)
      setAtualizado(j.atualizado_em)
      setErro('')
    } catch (e) {
      setErro('Não carreguei: ' + (e.message || e))
    } finally {
      setCarregando(false)
    }
  }, [chave])
  useEffect(() => {
    carregar()
    const t = setInterval(() => document.visibilityState === 'visible' && carregar(), intervalo)
    return () => clearInterval(t)
  }, [carregar, intervalo])
  // Hora em que o banco foi lido (ou, sem ela, em que a foto foi gravada)
  const lido = useMemo(() => {
    const iso = (dados && dados.atualizado_em) || atualizado
    return iso ? new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''
  }, [dados, atualizado])
  return { dados, atualizado, erro, carregando, lido, carregar }
}
