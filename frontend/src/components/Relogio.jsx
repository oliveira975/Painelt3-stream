// Relógio do cabeçalho: só este pedacinho re-renderiza a cada segundo (não o App inteiro)
import { useEffect, useState } from 'react'

export default function Relogio() {
  const [hora, setHora] = useState(() => new Date().toLocaleTimeString('pt-BR'))
  useEffect(() => {
    const t = setInterval(() => setHora(new Date().toLocaleTimeString('pt-BR')), 1000)
    return () => clearInterval(t)
  }, [])
  return hora
}
