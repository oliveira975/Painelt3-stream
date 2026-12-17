// Tela Andares: um card por andar com quem está coletando lá agora, separado por divisão
// (Appl ou FTW, conforme o andar, e Ecom = B2C regular + PP). Cada picker entra no andar e na
// divisão do último bip dele (ultimo_bip, o coletor grava a cada minuto).
import { useState } from 'react'
import { useAgora } from '../lib/tempo.js'
import { herda, cl } from '../lib/escopo.js'
import './Andares.escopo.css'

const ORDEM = ['M3', 'M2', 'M1', 'MT']
const DIVS_ANDAR = { M3: ['APP/HDW', 'ECOM'], M2: ['APP/HDW', 'ECOM'], M1: ['FTW', 'ECOM'], MT: ['FTW', 'ECOM'] }
const ROTULO = { 'APP/HDW': 'Appl', FTW: 'FTW', ECOM: 'Ecom' }
const JANELAS = [
  { min: 15, nome: '15 min' },
  { min: 30, nome: '30 min' },
  { min: 60, nome: '1 hora' },
  { min: 0, nome: 'Turno todo' },
]
const corMin = (min) => (min <= 5 ? 'ok' : min <= 15 ? '' : 'longe')
const hhmm = (iso) => new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })

export default function Andares(props) {
  const { ultimoBip = {} } = props
  const [janela, setJanela] = useState(30)
  const [busca, setBusca] = useState('')
  const termo = busca.trim().toUpperCase()
  const agora = useAgora(20000)
  const minDesde = (iso) => Math.max(0, Math.floor((agora - Date.parse(iso)) / 60000))

  // Cada picker uma vez só: a divisão (e o andar) do bip mais recente dele
  const m = new Map()
  for (const [div, ops] of Object.entries(ultimoBip || {}))
    for (const [op, x] of Object.entries(ops || {})) {
      if (!x || !x.ultimo) continue
      const t = Date.parse(x.ultimo)
      if (isNaN(t)) continue
      const atual = m.get(op)
      if (!atual || t > atual.t) m.set(op, { op, div, andar: x.andar || '', ultimo: x.ultimo, t })
    }
  const pessoas = [...m.values()]
  const ativos = pessoas.filter((p) => !janela || minDesde(p.ultimo) <= janela)
  const cards = ORDEM.map((andar) => {
    const doAndar = ativos.filter((p) => p.andar === andar)
    const divs = [...DIVS_ANDAR[andar], ...new Set(doAndar.map((p) => p.div).filter((d) => !DIVS_ANDAR[andar].includes(d)))]
    return {
      andar,
      total: doAndar.length,
      divs: divs.map((d) => ({ div: d, nome: ROTULO[d] || d, lista: doAndar.filter((p) => p.div === d).sort((a, b) => a.op.localeCompare(b.op)) })),
    }
  })
  const semAndar = ativos.filter((p) => !ORDEM.includes(p.andar)).sort((a, b) => a.op.localeCompare(b.op))
  const total = ativos.length
  const temAndar = pessoas.some((p) => p.andar)
  const bate = (op) => !!termo && op.toUpperCase().includes(termo)
  const tMax = Math.max(0, ...pessoas.map((p) => p.t))
  const maisRecente = tMax ? hhmm(new Date(tMax).toISOString()) : '—'

  return (
    <div {...herda(props)} className="an">
      <div className="filtros">
        <div className="seg" role="group" aria-label="Sem bipar há no máximo">
          {JANELAS.map((j) => (
            <button key={j.min} type="button" className={cl({ on: janela === j.min })} onClick={() => setJanela(j.min)}>
              {j.nome}
            </button>
          ))}
        </div>
        <input value={busca} onChange={(e) => setBusca(e.target.value)} type="search" className="busca" placeholder="Buscar login" aria-label="Buscar login" />
        <span className="hint">
          {total} picker{total === 1 ? '' : 's'} · cada um no andar e na divisão do último bip
          {janela ? ` (bipou nos últimos ${janela} min)` : ''} · último bip às {maisRecente}
        </span>
      </div>

      {!pessoas.length ? (
        <p className="hint">Ainda não chegou nenhum bip do turno.</p>
      ) : (
        !temAndar && <p className="aviso">O andar do último bip ainda não chegou.</p>
      )}

      <div className="cards">
        {cards.map((c) => (
          <article key={c.andar} className={cl('card-a', { vazio: !c.total })}>
            <header className="ca-topo">
              <b className="ca-andar">{c.andar}</b>
              <span className="ca-total">
                {c.total} picker{c.total === 1 ? '' : 's'}
              </span>
            </header>
            {c.divs.map((d) => (
              <section key={d.div} className="ca-div">
                <small className="ca-rot">
                  {d.nome}: <span>{d.lista.length}</span>
                </small>
                {d.lista.length ? (
                  <div className="logins">
                    {d.lista.map((p) => (
                      <span key={p.op} className={cl('login', corMin(minDesde(p.ultimo)), { achado: bate(p.op) })} title={`Último bip ${hhmm(p.ultimo)} (${ROTULO[p.div] || p.div}, ${c.andar})`}>
                        {p.op}
                        <small>{minDesde(p.ultimo) ? minDesde(p.ultimo) + ' min' : 'agora'}</small>
                      </span>
                    ))}
                  </div>
                ) : (
                  <span className="hint">ninguém</span>
                )}
              </section>
            ))}
          </article>
        ))}
      </div>

      {semAndar.length > 0 && (
        <section className="card-a sem">
          <small className="ca-rot">
            Sem andar: <span>{semAndar.length}</span>
          </small>
          <div className="logins">
            {semAndar.map((p) => (
              <span key={p.op} className={cl('login', corMin(minDesde(p.ultimo)), { achado: bate(p.op) })} title={`Último bip ${hhmm(p.ultimo)} (${ROTULO[p.div] || p.div})`}>
                {p.op}
                <small>
                  {ROTULO[p.div] || p.div} · {minDesde(p.ultimo) ? minDesde(p.ultimo) + ' min' : 'agora'}
                </small>
              </span>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
