// Aba "Buscar container": tarefas em aberto de um planned container / tote. A API consulta o banco na hora.
import { useState } from 'react'
import { termos } from '../lib/termos.js'
import { pedirBusca } from '../lib/busca.js'
import { herda } from '../lib/escopo.js'
import './BuscaContainer.escopo.css'

const MAX = 20
const pl = (n, s = 's') => (n === 1 ? '' : s)

export default function BuscaContainer(props) {
  const [container, setContainer] = useState('')
  const [status, setStatus] = useState('3000')
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState('')
  // Um resultado por container pedido: { container, dados, erro, quando, buscando }
  const [resultados, setResultados] = useState([])

  const mudar = (c, x) => setResultados((rs) => rs.map((r) => (r.container === c ? { ...r, ...x } : r)))
  async function consultar(c, st) {
    try {
      const r = await pedirBusca({ tipo: 'container', container: c, status: st })
      mudar(c, { dados: r.resposta, quando: r.quando, buscando: false })
    } catch (e) {
      mudar(c, { erro: e.message || String(e), buscando: false })
    }
  }
  // Vários containers de uma vez (separados por espaço, vírgula ou ;): um pedido por container, todos juntos
  async function buscar(ev) {
    ev.preventDefault()
    const lista = termos(container)
    if (!lista.length || buscando) return
    setErro(lista.length > MAX ? `Busquei só os ${MAX} primeiros (de ${lista.length}).` : '')
    const pedir = lista.slice(0, MAX)
    setContainer(pedir.join(' '))
    setBuscando(true)
    setResultados(pedir.map((c) => ({ container: c, dados: null, erro: '', quando: '', buscando: true })))
    await Promise.all(pedir.map((c) => consultar(c, status)))
    setBuscando(false)
  }

  return (
    <div {...herda(props)} className="busca">
      <h2 className="titulo">
        Buscar container <span className="hint">planned container / tote · consulta na hora no banco</span>
      </h2>
      <form className="filters" onSubmit={buscar}>
        <label className="campo">
          <span className="lbl">Planned container / tote (vários: espaço ou vírgula)</span>
          <input value={container} onChange={(e) => setContainer(e.target.value)} placeholder="T00006767, T00006768" autoComplete="off" required />
        </label>
        <label className="campo">
          <span className="lbl">Status</span>
          <select value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="3000">Ready For Assignment</option>
            <option value="todos">Todos</option>
          </select>
        </label>
        <button type="submit" className="btn" disabled={buscando}>
          {buscando ? 'Buscando…' : 'Buscar'}
        </button>
        {buscando && <span className="hint">consultando o banco…</span>}
      </form>

      {erro && <p className="erro">⚠ {erro}</p>}

      {resultados.map((r) => (
        <section key={r.container} className="resultado">
          {resultados.length > 1 && <h3 className="res-titulo mono">{r.container}</h3>}
          {r.buscando ? <p className="hint">consultando…</p> : r.erro && <p className="erro">⚠ {r.erro}</p>}
          {r.dados && (
            <>
              <p className="hint">Banco consultado às {r.quando}</p>
              {!r.dados.tem_tarefa_pendente ? (
                <p className="vazio-p">
                  <span className="badge ok">Nenhuma tarefa</span> com esse status no container <b>{r.dados.container}</b>.
                </p>
              ) : (
                <>
                  <p>
                    <span className="badge warn">
                      {r.dados.tarefas.length} tarefa{pl(r.dados.tarefas.length)}
                    </span>{' '}
                    no container <b>{r.dados.container}</b>
                  </p>
                  {r.dados.tarefas.map((t) => (
                    <div key={t.tarefa} className="panel">
                      <div className="panel-head">
                        <h3 className="mono">{t.tarefa}</h3>
                        <span className="hint">
                          {t.status} · andar {t.andar} · origem {t.origem || '—'}
                        </span>
                      </div>
                      <div className="scroll-x">
                        <table className="tbl cartoes">
                          <thead>
                            <tr>
                              <th>Item</th>
                              <th className="num">Qtd</th>
                              <th>Origem</th>
                              <th>Pedido</th>
                            </tr>
                          </thead>
                          <tbody>
                            {t.itens.map((i, k) => (
                              <tr key={k}>
                                <td className="mono">{i.item}</td>
                                <td className="num forte">{i.quantidade}</td>
                                <td className="mono">{i.origem || '—'}</td>
                                <td className="mono">{i.pedido || '—'}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  ))}
                </>
              )}
              {r.dados.itens_sem_tarefa && r.dados.itens_sem_tarefa.length > 0 && (
                <div className="panel">
                  <div className="panel-head">
                    <h3>
                      {r.dados.itens_sem_tarefa.length} ite{r.dados.itens_sem_tarefa.length === 1 ? 'm' : 'ns'} em aberto sem tarefa
                    </h3>
                    <span className="hint">ainda não viraram tarefa</span>
                  </div>
                  <div className="scroll-x">
                    <table className="tbl cartoes">
                      <thead>
                        <tr>
                          <th>Tipo</th>
                          <th>Status</th>
                          <th>Item</th>
                          <th className="num">Qtd</th>
                          <th>Pedido</th>
                        </tr>
                      </thead>
                      <tbody>
                        {r.dados.itens_sem_tarefa.map((i, k) => (
                          <tr key={k}>
                            <td>{i.tipo}</td>
                            <td>{i.status}</td>
                            <td className="mono">{i.item}</td>
                            <td className="num forte">{i.quantidade}</td>
                            <td className="mono">{i.pedido || '—'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      ))}
    </div>
  )
}
