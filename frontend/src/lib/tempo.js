// Cronômetro das tarefas (Resource batch, Pick cart, Multinível), igual ao do painel:
// tempo desde `desde` (ISO em UTC); verde até 5h, amarelo até 8h, vermelho acima.
import { useEffect, useState } from 'react'

export function useAgora(ms = 30000) {
  const [agora, setAgora] = useState(Date.now())
  useEffect(() => {
    const t = setInterval(() => setAgora(Date.now()), ms)
    return () => clearInterval(t)
  }, [ms])
  return agora
}

export function tempoDesde(desde, agora) {
  const ms = Date.parse(desde)
  if (isNaN(ms)) return null
  const min = Math.max(0, Math.floor((agora - ms) / 60000))
  const h = Math.floor(min / 60)
  const d = Math.floor(h / 24)
  const mm = String(min % 60).padStart(2, '0')
  return {
    texto: d ? `${d}d ${h % 24}h ${mm}min` : `${h}h ${mm}min`,
    cor: min <= 300 ? 'verde' : min <= 480 ? 'amarelo' : 'vermelho',
  }
}
