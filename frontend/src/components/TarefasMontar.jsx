// Painéis "B2B · tarefas para montar" (com a linha de cards do ALPAR) e "E-commerce · tarefas para
// montar": tarefas Ready For Assignment, um card por andar. Usado na Análise (T3) e na Visão geral do
// Marshall. paineis: quais mostrar ('b2b', 'ecom').
import { Fragment } from 'react'
import { andaresMontar, b2bMultiNoAlpar } from '../lib/manhattan.js'
import { herda, cl } from '../lib/escopo.js'
import './TarefasMontar.escopo.css'

const ANDARES = ['MT', 'M1', 'M2', 'M3']
const fmt = (n) => (n == null ? '—' : Math.round(n).toLocaleString('pt-BR'))
const plural = (n, um, varios) => `${fmt(n)} ${n === 1 ? um : varios}`
const TIPOS_TAREFA = ['B2B', 'B2C', 'PP']
const vazio = () => ({ tarefas: 0, enderecos: 0, pecas: 0 })
const somar = (a, b) => ({ tarefas: a.tarefas + (b.tarefas || 0), enderecos: a.enderecos + (b.enderecos || 0), pecas: a.pecas + (b.pecas || 0) })
const PAINEIS_TAREFA = [
  { id: 'b2b', titulo: 'B2B', tipos: [['B2B', 'B2B']], media: true },
  { id: 'ecom', titulo: 'E-commerce', tipos: [['B2C', 'Regular'], ['PP', 'PP']], media: false },
]
const hm = (iso) => {
  const d = iso ? new Date(iso) : null
  return d && !isNaN(d) ? d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''
}
const linhaExtra = (nome, foto) => {
  if (!foto) return null
  const cards = andaresMontar(foto)
  const total = cards.reduce((s, c) => ({ pecas: s.pecas + c.pecas, tarefas: s.tarefas + c.tarefas }), { pecas: 0, tarefas: 0 })
  return { nome, cards, total, hora: hm(foto.atualizado_em) }
}
const dica = (l, andar) =>
  l.multi
    ? l.origem
      ? plural(l.tarefas, 'tarefa', 'tarefas') + ' multinível ' + l.rota.join(' → ') + ', começando no ' + l.ori + ' (' + fmt(l.pecas) + ' pç pegas no ' + andar + ')'
      : fmt(l.pecas) + ' pç pegas no ' + andar + ' por tarefas multinível ' + l.rota.join(' → ') + ' que começam no ' + l.ori
    : 'Tarefas que ficam só no ' + andar

export default function TarefasMontar(props) {
  const { tarefas = {}, alpar = null, byorder = null, multiB2b = [], tarefasAtualizado = '', paineis = ['b2b', 'ecom'] } = props
  const junta = b2bMultiNoAlpar(tarefas, alpar, multiB2b)
  const tarefaRows = TIPOS_TAREFA.map((tipo) => {
    const andares = Object.fromEntries(ANDARES.map((a) => [a, (junta.tarefas[tipo] || {})[a] || vazio()]))
    return { tipo, andares, total: Object.values(andares).reduce(somar, vazio()) }
  })
  const tarefaPaineis = PAINEIS_TAREFA.filter((p) => paineis.includes(p.id)).map((p) => {
    const linhas = p.tipos.map(([tipo, nome]) => ({ nome, row: tarefaRows.find((r) => r.tipo === tipo) }))
    const cards = ANDARES.map((andar) => {
      const tipos = linhas.map((l) => ({ nome: l.nome, ...l.row.andares[andar] }))
      return { andar, total: tipos.reduce(somar, vazio()), tipos: tipos.filter((t) => t.pecas > 0 || t.tarefas > 0) }
    })
    return { ...p, cards, total: linhas.reduce((s, l) => somar(s, l.row.total), vazio()) }
  })
  const extra = { b2b: linhaExtra('Alpar', junta.alpar), ecom: linhaExtra('BYOrder', byorder) }
  let tarefasHora = ''
  if (tarefasAtualizado) {
    const d = new Date(tarefasAtualizado)
    tarefasHora = isNaN(d) ? '' : d.toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
  }

  return tarefaPaineis.map((p) => {
    const x = extra[p.id]
    return (
      <div {...herda(props)} key={p.id} className="panel">
        <div className="panel-head">
          <h3>{p.titulo} · tarefas para montar</h3>
          <span className="hint">
            Banco, prontas para atribuir (Ready For Assignment){tarefasHora && ` · atualizado ${tarefasHora}`}
          </span>
        </div>
        {!tarefasHora ? (
          <p className="demanda-vazio">⏳ Aguardando o coletor (banco)</p>
        ) : (
          <>
            <p className="tarefas-resumo">
              <strong>{fmt(p.total.pecas)} peças</strong> para montar · {plural(p.total.tarefas, 'tarefa', 'tarefas')}
            </p>
            <div className="andar-grid">
              {p.cards.map((c) => (
                <div key={c.andar} className={cl('andar-card', { vazio: !c.tipos.length })}>
                  <div className="andar-tit">
                    <span className="andar-nome">{c.andar}</span>
                    {c.tipos.length > 0 && <small>{plural(c.total.tarefas, 'tarefa', 'tarefas')}</small>}
                  </div>
                  {c.tipos.length ? (
                    <>
                      <div className="andar-pecas">
                        {fmt(c.total.pecas)}
                        <span>peças</span>
                      </div>
                      {!p.media && (
                        <ul className="andar-tipos">
                          {c.tipos.map((t) => (
                            <li key={t.nome}>
                              <span className="tipo">{t.nome}</span>
                              <span className="pc">{fmt(t.pecas)} pç</span>
                              <span className="qtd">{plural(t.tarefas, 'tarefa', 'tarefas')}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </>
                  ) : (
                    <p className="andar-nada">Nada para montar</p>
                  )}
                </div>
              ))}
            </div>
            {x && x.cards.length > 0 && (
              <>
                <p className="tarefas-resumo alpar-resumo">
                  <span className={cl('alp-tag', p.id)}>{x.nome}</span>
                  <strong>{fmt(x.total.pecas)} peças</strong> para montar · {plural(x.total.tarefas, 'tarefa', 'tarefas')}
                  {x.hora && ` · lido às ${x.hora}`}
                </p>
                <div className="andar-grid">
                  {x.cards.map((c) => (
                    <div key={c.andar} className={cl('andar-card alpar', p.id, { vazio: !c.pecas })}>
                      <div className="andar-tit">
                        <span className="andar-nome">{c.andar}</span>
                        {c.pecas > 0 && <small>{plural(c.tarefas, 'tarefa', 'tarefas')}</small>}
                      </div>
                      {c.pecas ? (
                        <>
                          <div className="andar-pecas">
                            {fmt(c.pecas)}
                            <span>peças</span>
                          </div>
                          <ul className="andar-tipos alp-linhas">
                            {c.linhas.map((l) => (
                              <li key={l.k} title={dica(l, c.andar)}>
                                <span className="alp-rot">
                                  {!l.multi ? (
                                    <>
                                      Só no <i className="and">{c.andar}</i>
                                    </>
                                  ) : (
                                    l.rota.map((a, k) => (
                                      <Fragment key={a}>
                                        {k > 0 && <span className="seta">→</span>}
                                        <i className="and">{a}</i>
                                      </Fragment>
                                    ))
                                  )}
                                </span>
                                <span className="pc">{fmt(l.pecas)} pç</span>
                                {(!l.multi || l.origem) && <span className="qtd">{plural(l.tarefas, 'tarefa', 'tarefas')}</span>}
                              </li>
                            ))}
                          </ul>
                        </>
                      ) : (
                        <p className="andar-nada">Nada para montar</p>
                      )}
                    </div>
                  ))}
                </div>
              </>
            )}
            <p className="tarefas-nota">Peças contam no andar onde cada item é pego; a tarefa conta no andar onde começa.</p>
          </>
        )}
      </div>
    )
  })
}
