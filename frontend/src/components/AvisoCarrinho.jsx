// Aviso dos pick carts acompanhados (linhas marcadas na tela Pick cart): quando marca e depois a cada
// 5 min mostra quanto falta em cada um (balão e, se o navegador deixar, notificação do sistema).
// Tarefa que terminou ou sumiu da lista do Pick cart: avisa e sai do acompanhamento.
import { useEffect, useRef, useState } from 'react'
import { acompanhados, situacaoTarefa } from '../lib/carrinhoAcompanhado.js'
import { useReativo } from '../lib/reativo.js'
import { useUltimo } from '../lib/ganchos.js'
import { herda, cl } from '../lib/escopo.js'
import './AvisoCarrinho.escopo.css'

const CINCO_MIN = 5 * 60 * 1000
const fmt = (n) => Math.round(Number(n) || 0).toLocaleString('pt-BR')

function linha(x) {
  const nome = x.carrinho || x.tarefa
  if (!x.achado) return { chave: x.tarefa, nome: x.tarefa, texto: 'terminou ou saiu da lista do Pick cart', fim: true }
  if (x.exato && x.faltam <= 0) return { chave: x.tarefa, nome, texto: `terminou · ${x.status}`, fim: true }
  const totes = x.totes ? ` · ${x.totesFaltam}/${x.totes} totes` : ''
  return {
    chave: x.tarefa,
    nome,
    texto: `faltam ${fmt(x.faltam)} de ${fmt(x.pecas)} pç${totes} · ${x.andar ? x.andar + ' · ' : ''}${x.status}${x.usuario ? ' · ' + x.usuario : ''}`,
    fim: false,
  }
}

export default function AvisoCarrinho(props) {
  const { pickCart = null, onAviso } = props
  useReativo(acompanhados)
  const [balao, setBalao] = useState(null) // { linhas: [{ chave, nome, texto, fim }] }
  const ultimo = useRef(0)
  const antes = useRef('')
  const vivo = useUltimo({ pickCart, onAviso, balao })

  function avisar() {
    const { pickCart, onAviso } = vivo.current
    if (!pickCart || !acompanhados.value.length) return
    ultimo.current = Date.now()
    const linhas = acompanhados.value.map((t) => linha(situacaoTarefa(pickCart, t)))
    setBalao({ linhas })
    for (const l of linhas) onAviso && onAviso({ chave: 'acomp-' + l.chave + '-' + ultimo.current, titulo: 'Pick cart ' + l.nome, texto: l.texto })
    try {
      if ('Notification' in window && Notification.permission === 'granted') {
        const corpo = linhas.map((l) => `${l.nome}: ${l.texto}`).join('\n')
        new Notification(linhas.length === 1 ? `Pick cart ${linhas[0].nome}` : `${linhas.length} pick carts acompanhados`, { body: corpo, tag: 'pick-cart-acompanhado' })
      }
    } catch {}
    // Os que terminaram saem do acompanhamento
    const fim = new Set(linhas.filter((l) => l.fim).map((l) => l.chave))
    if (fim.size) acompanhados.value = acompanhados.value.filter((t) => !fim.has(t))
  }

  // Linha marcada: avisa já (com a foto do pick cart carregada); desmarcou todas: fecha o balão
  const chave = acompanhados.value.join(',')
  useEffect(() => {
    const velho = antes.current
    antes.current = chave
    const novos = chave.split(',').filter((t) => t && !velho.split(',').includes(t))
    if (!acompanhados.value.length) {
      const b = vivo.current.balao
      if (b && !b.linhas.some((l) => l.fim)) setBalao(null)
      return
    }
    if (novos.length && vivo.current.pickCart) avisar()
  }, [chave]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (pickCart && acompanhados.value.length && !ultimo.current) avisar()
  }, [pickCart]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    const t = setInterval(() => {
      if (acompanhados.value.length && Date.now() - ultimo.current >= CINCO_MIN) avisar()
    }, 15 * 1000)
    return () => clearInterval(t)
  }, []) // eslint-disable-line react-hooks/exhaustive-deps

  if (!balao) return null
  return (
    <div {...herda(props)} className="modal-fundo" role="alertdialog" aria-modal="true" aria-labelledby="pop-carrinho" onClick={(e) => e.target === e.currentTarget && setBalao(null)}>
      <div className={cl('modal pop', { fim: balao.linhas.every((l) => l.fim) })}>
        <h2 id="pop-carrinho">{balao.linhas.length === 1 ? 'Pick cart acompanhado' : `${balao.linhas.length} pick carts acompanhados`}</h2>
        <ul>
          {balao.linhas.map((l) => (
            <li key={l.chave} className={cl({ fim: l.fim })}>
              <b className="nome">{l.nome}</b>
              <span>{l.texto}</span>
            </li>
          ))}
        </ul>
        <p className="rodape">Próximo aviso em 5 min · desmarque a linha na tela Pick cart para parar</p>
        <div className="botoes">
          <button type="button" className="btn-pri" onClick={() => setBalao(null)}>
            Entendi
          </button>
        </div>
      </div>
    </div>
  )
}
