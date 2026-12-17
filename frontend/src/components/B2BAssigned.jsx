// Aba "B2B Assigned": tarefas B2B (Adidas_Pick_Cart) em Assigned, por andar onde a tarefa começa,
// com operador, endereços e peças. Foto do coletor (chave b2b_assigned).
import { useState } from 'react'
import { usePainel } from '../lib/painel.js'
import { herda, cl } from '../lib/escopo.js'
import './B2BAssigned.escopo.css'

const fmt = (n) => (n == null || isNaN(n) ? '—' : Math.round(n).toLocaleString('pt-BR'))
// As datas do banco vêm em UTC (às vezes sem o "Z")
const horaManhattan = (iso) => {
  if (!iso) return '—'
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z')
  if (isNaN(d)) return '—'
  return d.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
}
const media = (pecas, enderecos) => (enderecos ? (pecas / enderecos).toLocaleString('pt-BR', { maximumFractionDigits: 1 }) : '—')
const pl = (n, s = 's') => (n === 1 ? '' : s)

export default function B2BAssigned(props) {
  const { dados, erro, carregando, lido } = usePainel('b2b_assigned')
  const [andar, setAndar] = useState('')
  const andares = (dados && dados.andares) || []
  const grupos = andares.filter((a) => !andar || a.andar === andar)
  const total = grupos.reduce((s, a) => ({ tarefas: s.tarefas + a.tarefas, enderecos: s.enderecos + a.enderecos, pecas: s.pecas + a.pecas }), { tarefas: 0, enderecos: 0, pecas: 0 })

  return (
    <div {...herda(props)} className="rb">
      {erro ? <p className="erro">⚠ {erro}</p> : !dados && carregando ? <p className="vazio">Carregando…</p> : !dados && <p className="vazio">Ainda não chegou nada do coletor.</p>}
      {dados && (
        <>
          <div className="filters">
            <div className="seg">
              <span className="seg-lbl">Andar</span>
              <button type="button" className={cl({ on: !andar })} onClick={() => setAndar('')}>
                Todos
              </button>
              {andares.map((a) => (
                <button key={a.andar} type="button" className={cl({ on: andar === a.andar })} onClick={() => setAndar(a.andar)}>
                  {a.andar}
                </button>
              ))}
            </div>
            <span className="hint">Banco lido às {lido} (atualiza a cada 1 min)</span>
          </div>

          {andares.length ? (
            <div className="tiles">
              {andares.map((a) => (
                <button key={a.andar} type="button" className={cl('tile', { on: andar === a.andar })} onClick={() => setAndar(andar === a.andar ? '' : a.andar)}>
                  <div className="tile-head">
                    <span className="tile-div">{a.andar}</span>
                    <span className="status">
                      {a.operadores} operador{pl(a.operadores, 'es')}
                    </span>
                  </div>
                  <span className="big">{a.tarefas}</span>
                  <span className="lbl">tarefa{pl(a.tarefas)} em Assigned</span>
                  <div className="tile-grid">
                    <div>
                      <span className="lbl">Endereços</span>
                      <span className="v">{fmt(a.enderecos)}</span>
                    </div>
                    <div>
                      <span className="lbl">Peças</span>
                      <span className="v">{fmt(a.pecas)}</span>
                    </div>
                    <div>
                      <span className="lbl">Pç / end.</span>
                      <span className="v">{media(a.pecas, a.enderecos)}</span>
                    </div>
                  </div>
                </button>
              ))}
            </div>
          ) : (
            <p className="vazio">Nenhuma tarefa B2B em Assigned agora.</p>
          )}

          {grupos.length > 0 && (
            <div className="panel">
              <div className="panel-head">
                <h3>
                  {total.tarefas} tarefa{pl(total.tarefas)} · {fmt(total.enderecos)} endereços · {fmt(total.pecas)} pç
                </h3>
                <span className="hint">B2B (Adidas_Pick_Cart) em Assigned, últimos 14 dias</span>
              </div>
              <div className="scroll-x">
                <table className="tbl cartoes">
                  <thead>
                    <tr>
                      <th>Tarefa</th>
                      <th>Operador</th>
                      <th>Atribuída em</th>
                      <th>Andares do picking</th>
                      <th className="num">Endereços</th>
                      <th className="num">Peças</th>
                    </tr>
                  </thead>
                  {grupos.map((g) => (
                    <tbody key={g.andar}>
                      <tr className="grupo">
                        <th colSpan="6">
                          {g.andar}{' '}
                          <span className="hint">
                            · {g.tarefas} tarefa{pl(g.tarefas)} · {fmt(g.pecas)} pç
                          </span>
                        </th>
                      </tr>
                      {g.lista.map((t) => (
                        <tr key={t.tarefa}>
                          <td>
                            <span className="mono forte">{t.tarefa}</span>
                            <small className="sub">{t.origem || '—'}</small>
                          </td>
                          <td>{t.usuario || '—'}</td>
                          <td className="mono">{horaManhattan(t.atribuida_em)}</td>
                          <td>
                            {t.andares_picking.map((x) => (
                              <span key={x} className="chip">
                                {x}
                              </span>
                            ))}
                            {!t.andares_picking.length && <span>—</span>}
                          </td>
                          <td className="num">{fmt(t.enderecos)}</td>
                          <td className="num forte">{fmt(t.pecas)}</td>
                        </tr>
                      ))}
                    </tbody>
                  ))}
                </table>
              </div>
              <p className="nota">Endereços = paradas físicas (várias linhas no mesmo endereço contam uma vez). Andar da tarefa = onde ela começa.</p>
            </div>
          )}
        </>
      )}
    </div>
  )
}
