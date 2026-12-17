// Tela de notificações: todos os avisos do turno (os mesmos do sino) com filtro por tipo, busca,
// não lidas, e o que está sendo acompanhado agora (pick carts e batches), com botão pra parar.
import { useState } from 'react'
import { acompanhados } from '../lib/carrinhoAcompanhado.js'
import { batchesAcompanhados } from '../lib/batches.js'
import { useReativo } from '../lib/reativo.js'
import { herda, cl } from '../lib/escopo.js'
import './Notificacoes.escopo.css'

const GRUPOS = {
  andar: { rot: 'Andar sem tarefa', tipos: ['andar'] },
  tela: { rot: 'Tela / projeção / ritmo', tipos: ['tela', 'acaba', 'proj', 'hora', 'ritmo', 'sobra', 'ecomlib'] },
  pessoas: { rot: 'Pickers', tipos: ['cart', 'parado', 'multi', 'saiu'] },
  putwall: { rot: 'Batch / carrinho', tipos: ['batch', 'troca', 'acomp'] },
  monitor: { rot: 'Prioridades', tipos: ['prio'] },
  cons: { rot: 'Consolidação', tipos: ['cons'] },
  sistema: { rot: 'Coletor / caixas', tipos: ['agente', 'caixa'] },
}
const ROTULO_TIPO = {
  andar: 'Andar', tela: 'Tela', acaba: 'Tela', proj: 'Projeção', hora: 'Hora', cart: 'Picker', parado: 'Parado', batch: 'Batch', troca: 'Batch',
  acomp: 'Acompanhando', monitor: 'Monitorar', prio: 'Prioridades', cons: 'Consolidação', agente: 'Coletor', caixa: 'Caixas', multi: 'Multinível', saiu: 'Saiu da divisão',
  ritmo: 'Ritmo', sobra: 'Sobra', ecomlib: 'Liberadas',
}
const grupoDe = (tipo) => Object.keys(GRUPOS).find((g) => GRUPOS[g].tipos.includes(tipo)) || 'outros'

export default function Notificacoes(props) {
  const { lista = [], sistema = [], veFerramentas = false, onMarcarLidos, onLimpar } = props
  useReativo(acompanhados, batchesAcompanhados)
  const [filtro, setFiltro] = useState('')
  const [soNaoLidas, setSoNaoLidas] = useState(false)
  const [busca, setBusca] = useState('')
  const [permissao, setPermissao] = useState(typeof Notification !== 'undefined' ? Notification.permission : 'unsupported')

  const contagem = {}
  for (const a of lista) contagem[grupoDe(a.tipo)] = (contagem[grupoDe(a.tipo)] || 0) + 1
  const naoLidas = lista.filter((a) => !a.lido).length
  const q = busca.trim().toLowerCase()
  const visiveis = lista.filter((a) => (!filtro || grupoDe(a.tipo) === filtro) && (!soNaoLidas || !a.lido) && (!q || `${a.titulo} ${a.texto}`.toLowerCase().includes(q)))
  async function pedirPermissao() {
    try {
      setPermissao(await Notification.requestPermission())
    } catch {}
  }

  return (
    <div {...herda(props)} className="notif">
      {sistema.map((a, i) => (
        <div key={'s' + i} className={cl('item sistema', a.tipo)}>
          <span className="hora">agora</span>
          <span className="corpo">
            <b>{a.texto}</b>
          </span>
        </div>
      ))}

      {veFerramentas && (
        <div className="panel">
          <div className="panel-head">
            <h3>Acompanhando agora</h3>
            <span className="hint">aviso a cada 5 min em pop-up{permissao === 'granted' ? ' e na notificação do Windows' : ''}</span>
            {permissao === 'default' ? (
              <button type="button" className="link" onClick={pedirPermissao}>
                Ativar notificação do Windows
              </button>
            ) : (
              permissao === 'denied' && <span className="hint">notificação do Windows bloqueada no navegador</span>
            )}
          </div>
          {acompanhados.value.length || batchesAcompanhados.value.length ? (
            <div className="acomp">
              {acompanhados.value.map((t) => (
                <span key={'c' + t} className="chip">
                  <small>Pick cart</small>
                  <b className="mono">{t}</b>
                  <button type="button" className="x" title="Parar de acompanhar" onClick={() => (acompanhados.value = acompanhados.value.filter((x) => x !== t))}>
                    ×
                  </button>
                </span>
              ))}
              {batchesAcompanhados.value.map((b) => (
                <span key={'b' + b} className="chip batch">
                  <small>Batch</small>
                  <b className="mono">{b}</b>
                  <button type="button" className="x" title="Parar de acompanhar" onClick={() => (batchesAcompanhados.value = batchesAcompanhados.value.filter((x) => x !== b))}>
                    ×
                  </button>
                </span>
              ))}
            </div>
          ) : (
            <p className="hint vazio">Nada sendo acompanhado. Marque a caixinha na linha do Pick cart ou no card da tela Batchs.</p>
          )}
        </div>
      )}

      <div className="filtros">
        <div className="seg">
          <button type="button" className={cl({ on: !filtro })} onClick={() => setFiltro('')}>
            Todos <small>{lista.length}</small>
          </button>
          {Object.entries(GRUPOS).map(([k, g]) => (
            <button key={k} type="button" className={cl({ on: filtro === k })} onClick={() => setFiltro(filtro === k ? '' : k)}>
              {g.rot} <small>{contagem[k] || 0}</small>
            </button>
          ))}
        </div>
        <label className="chk">
          <input checked={soNaoLidas} onChange={(e) => setSoNaoLidas(e.target.checked)} type="checkbox" /> Só não lidas ({naoLidas})
        </label>
        <input value={busca} onChange={(e) => setBusca(e.target.value)} type="search" className="busca" placeholder="Buscar nos avisos" />
        <span className="acoes">
          <button type="button" className="link" disabled={!naoLidas} onClick={() => onMarcarLidos && onMarcarLidos()}>
            Marcar todas como lidas
          </button>
          <button type="button" className="link" disabled={!lista.length} onClick={() => onLimpar && onLimpar()}>
            Limpar
          </button>
        </span>
      </div>

      <div className="panel">
        <div className="panel-head">
          <h3>
            {visiveis.length} aviso{visiveis.length === 1 ? '' : 's'}
          </h3>
          <span className="hint">do turno atual · ficam salvos neste navegador</span>
        </div>
        {visiveis.map((a) => (
          <div key={a.id} className={cl('item', a.tipo, { novo: !a.lido, encerrado: a.encerrado })}>
            <span className="hora">{a.hora}</span>
            <span className="corpo">
              <span className="topo">
                <span className="tag">{ROTULO_TIPO[a.tipo] || a.tipo}</span>
                <b>{a.titulo}</b>
              </span>
              <span className="texto">{a.texto}</span>
              {a.encerrado && <small className="ok">Normalizou às {a.encerrado}</small>}
            </span>
          </div>
        ))}
        {!visiveis.length && <p className="hint vazio">{lista.length ? 'Nenhum aviso nesse filtro.' : 'Nenhum aviso neste turno.'}</p>}
      </div>
    </div>
  )
}
