// Pequenos ganchos usados pelas telas
import { useEffect, useRef, useState } from 'react'

// Largura de um elemento (ResizeObserver), como o "width" dos gráficos do site-v2
export function useLargura(inicial = 160, minimo = 40) {
  const ref = useRef(null)
  const [largura, setLargura] = useState(inicial)
  useEffect(() => {
    if (!ref.current) return
    const ro = new ResizeObserver(([e]) => setLargura(Math.max(minimo, e.contentRect.width)))
    ro.observe(ref.current)
    return () => ro.disconnect()
  }, [minimo])
  return [ref, largura]
}

// setInterval que sempre chama a versão mais nova da função
export function useIntervalo(fn, ms, ativo = true) {
  const f = useRef(fn)
  f.current = fn
  useEffect(() => {
    if (!ativo || !ms) return
    const t = setInterval(() => f.current(), ms)
    return () => clearInterval(t)
  }, [ms, ativo])
}

// Estado salvo no localStorage
export function useSalvo(chave, inicial) {
  const [v, setV] = useState(() => {
    try {
      const s = localStorage.getItem(chave)
      return s == null ? inicial : JSON.parse(s)
    } catch (e) {
      return inicial
    }
  })
  const definir = (novo) =>
    setV((velho) => {
      const x = typeof novo === 'function' ? novo(velho) : novo
      try {
        localStorage.setItem(chave, JSON.stringify(x))
      } catch (e) {}
      return x
    })
  return [v, definir]
}

// Valor mais novo num ref (pra usar dentro de timers/efeitos sem refazer)
export function useUltimo(v) {
  const r = useRef(v)
  r.current = v
  return r
}

export const n0 = (v) => Math.round(Number(v) || 0).toLocaleString('pt-BR')
