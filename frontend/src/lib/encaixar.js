// Janelas à parte (Batches e Produtividade, botão "Abrir em janela"): o conteúdo se ajusta ao tamanho da janela com
// zoom, sem barra de rolagem. Procura o maior zoom (0,4 a 1,6) em que tudo cabe na altura e sem rolagem para o lado.
// Zoom próprio da janela: Ctrl + / Ctrl − / Ctrl 0 e Ctrl + roda do mouse mudam só esta janela.
import { useEffect, useLayoutEffect, useRef } from 'react'

export function useEncaixe(raiz, ativo, nome = 'janela') {
  const estado = useRef(null)
  if (!estado.current) {
    const CHAVE = 'painel-janela-zoom-' + nome
    let fator = 1
    try {
      fator = Number(localStorage.getItem(CHAVE)) || 1
    } catch (e) {}
    let ajustando = false
    const ajustar = () => {
      const el = raiz.current
      if (!ativo() || !el || ajustando) return
      ajustando = true
      el.style.zoom = 1
      const cabe = (z) => {
        el.style.zoom = z
        return el.getBoundingClientRect().height <= innerHeight - 2 && document.documentElement.scrollWidth <= innerWidth + 1
      }
      let lo = 0.4
      let hi = 1.6
      if (cabe(hi)) lo = hi
      else
        for (let i = 0; i < 9; i++) {
          const m = (lo + hi) / 2
          if (cabe(m)) lo = m
          else hi = m
        }
      el.style.zoom = lo * fator
      document.documentElement.style.overflow = fator > 1.001 ? 'auto' : 'hidden'
      ajustando = false
    }
    const depois = () => requestAnimationFrame(ajustar)
    const mudarZoom = (novo) => {
      fator = Math.max(0.5, Math.min(2.5, Math.round(novo * 100) / 100))
      try {
        localStorage.setItem(CHAVE, String(fator))
      } catch (e) {}
      ajustar()
    }
    const teclas = (e) => {
      if (!(e.ctrlKey || e.metaKey)) return
      if (e.key === '+' || e.key === '=') mudarZoom(fator * 1.1)
      else if (e.key === '-' || e.key === '_') mudarZoom(fator / 1.1)
      else if (e.key === '0') mudarZoom(1)
      else return
      e.preventDefault()
    }
    const roda = (e) => {
      if (!e.ctrlKey) return
      e.preventDefault()
      mudarZoom(e.deltaY < 0 ? fator * 1.1 : fator / 1.1)
    }
    estado.current = { depois, teclas, roda }
  }
  useEffect(() => {
    const { depois, teclas, roda } = estado.current
    if (!ativo()) return
    document.documentElement.style.overflow = 'hidden'
    addEventListener('resize', depois)
    addEventListener('keydown', teclas)
    addEventListener('wheel', roda, { passive: false })
    depois()
    return () => {
      removeEventListener('resize', depois)
      removeEventListener('keydown', teclas)
      removeEventListener('wheel', roda)
    }
  }, []) // eslint-disable-line react-hooks/exhaustive-deps
  // a cada redesenho (o onUpdated do Vue)
  useLayoutEffect(() => {
    estado.current.depois()
  })
}

// Abre a janela à parte com 1/4 da tela (metade da largura × metade da altura) no canto pedido
export function abrirQuarto(url, nome, canto = 'cima-direita') {
  const w = Math.round(screen.availWidth / 2)
  const h = Math.round(screen.availHeight / 2)
  const x = (screen.availLeft || 0) + (canto.endsWith('direita') ? screen.availWidth - w : 0)
  const y = (screen.availTop || 0) + (canto.startsWith('baixo') ? screen.availHeight - h : 0)
  return window.open(url, nome, `popup,width=${w},height=${h},left=${x},top=${y}`)
}
