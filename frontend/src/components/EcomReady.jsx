// E-commerce · duas telas:
//  parte 'liberadas' (Monitoramento): quantas WRPICK do Regular e PP foram liberadas em cada hora do turno em
//  cada andar (foto ecom_ready, a cada 5 min no coletor);
//  parte 'tipos' (Análise, Montadas por tipo): peças do turno por tipo — Multi e Single pelo Picking task
//  criteria, BY ORDER e Bulk (foto extras_ecom).
import { Fragment, useState } from 'react'
import { E } from '../lib/escala.js'
import { usePainel } from '../lib/painel.js'
import { herda, cl } from '../lib/escopo.js'
import './EcomReady.escopo.css'

const ANDARES = ['MT', 'M1', 'M2', 'M3']
const fmt = (n) => Math.round(Number(n) || 0).toLocaleString('pt-BR')
const hhmm = (iso) => (iso ? new Date(iso).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : '')
const grupoDe = (t) => (/bulk/i.test(t) ? 'Bulk' : /by ?order/i.test(t) ? 'BY ORDER' : /multi/i.test(t) ? 'Multi' : /single/i.test(t) ? 'Single' : 'Outro')
const vazia = () => ({ n: 0, pc: 0 })
const soma = (a, n, pc) => {
  a.n += n
  a.pc += pc || 0
}
const rotHora = (h) => h.slice(11, 13) + 'h'
// Começo do turno ("AAAA-MM-DDTHH", Brasília): a chave das horas é a mesma do coletor
function inicioTurno() {
  const br = new Date(Date.now() - 3 * 3600000)
  const h = br.getUTCHours()
  const dia = h >= E.inicio ? br : new Date(br.getTime() - 86400000)
  return dia.toISOString().slice(0, 10) + 'T' + String(E.inicio).padStart(2, '0')
}

function calcCrit(extras, andarSel) {
  const c = extras && extras.criterios
  if (!c) return null
  const temPecas = Array.isArray(c.linhas)
  const doCriteria = temPecas ? c.linhas : Object.entries(c.por_tipo || {}).flatMap(([t, x]) => Object.entries(x.por_hora || {}).map(([h, n]) => [t, '—', h, n, 0]))
  const x = extras || {}
  const byo = x.byorder || {}
  const bipadas = [
    ...(byo.por_andar_hora
      ? Object.entries(byo.por_andar_hora).map(([k, pc]) => ['BY ORDER', k.split('|')[0], k.split('|')[1], 1, pc])
      : Object.entries(byo.por_hora || {}).map(([h, pc]) => ['BY ORDER', '—', h, 1, pc])),
    ...Object.entries((x.bulk || {}).por_hora || {}).map(([h, pc]) => ['Bulk', '—', h, 1, pc]),
  ].filter((l) => l[4] > 0)
  const brutas = [...doCriteria.filter((l) => !['BY ORDER', 'Bulk'].includes(grupoDe(l[0]))), ...(temPecas ? bipadas : [])]
  const tipos = ['Multi', 'Single', 'BY ORDER', 'Bulk', ...(brutas.some((l) => grupoDe(l[0]) === 'Outro') ? ['Outro'] : [])]
  const doAndar = brutas.filter((l) => grupoDe(l[0]) !== 'Bulk' && l[1] !== '—')
  const andares = [...ANDARES.filter((a) => doAndar.some((l) => l[1] === a)), ...[...new Set(doAndar.map((l) => l[1]))].filter((a) => !ANDARES.includes(a)).sort()]
  const sel = andares.includes(andarSel) ? andarSel : ''
  const hora = {}
  const tot = {}
  const partes = {}
  const andar = {}
  const cols = sel ? tipos.filter((t) => t !== 'Bulk') : tipos
  const tiposAndar = tipos.filter((t) => t !== 'Bulk')
  for (const [t, a, h, n, pc] of brutas) {
    const g = grupoDe(t)
    if (g !== 'Bulk' && a !== '—') soma(((andar[a] ||= {})[g] ||= vazia()), n, pc)
    else if (sel) continue
    if (sel && a !== sel) continue
    soma(((hora[h] ||= {})[g] ||= vazia()), n, pc)
    soma((tot[g] ||= vazia()), n, pc)
  }
  const somaLinha = (cels) => cels.reduce((p, q) => ({ n: p.n + q.n, pc: p.pc + q.pc }), vazia())
  const horas = E.horas.filter((h) => hora[h])
  const porHora = horas.map((h) => {
    const cel = cols.map((t) => hora[h][t] || vazia())
    return { h, cel, tot: somaLinha(cel) }
  })
  const totais = cols.map((t) => tot[t] || vazia())
  const porAndar = andares.map((a) => {
    const cel = tiposAndar.map((t) => andar[a][t] || vazia())
    return { andar: a, cel, tot: somaLinha(cel) }
  })
  return {
    temPecas, semTipo: c.pecas_sem_tipo || 0, campo: c.campo, sem: c.sem_criterio || 0, em: c.atualizado_em, tipos: cols, tiposAndar, andares, sel, porHora, totais,
    total: somaLinha(totais), porAndar,
    totalTipo: tiposAndar.map((t, i) => somaLinha(porAndar.map((r) => r.cel[i]))),
    totalAndares: somaLinha(porAndar.map((r) => r.tot)),
    partes: Object.entries(partes).map(([k, p]) => k + ' ' + (temPecas ? fmt(p.pc) + ' pç' : fmt(p.n))).join(' · '),
    resumo: cols.map((t, i) => ({ tipo: t, ...totais[i] })),
  }
}

function calcTabela(d) {
  if (!d) return null
  const ini = inicioTurno()
  // Fim do turno na mesma chave "AAAA-MM-DDTHH" (T1: +9 h, T2: +7 h, T3: +8 h)
  const fim = new Date(Date.parse(ini + ':00:00Z') + E.horas.length * 3600000).toISOString().slice(0, 13)
  const horas = new Set()
  const cel = {}
  for (const [k, c] of Object.entries(d.coortes || {})) {
    const [h, a] = k.split('|')
    if (h < ini || h >= fim) continue
    horas.add(h)
    const x = ((cel[a] ||= {})[h] ||= { caiu: 0, pc: 0 })
    x.caiu += c.caiu
    x.pc += c.pc
  }
  const cols = [...horas].sort()
  const linhas = [...ANDARES, ...Object.keys(cel).filter((a) => !ANDARES.includes(a))]
    .filter((a) => cel[a])
    .map((a) => {
      const c = cel[a]
      const total = Object.values(c).reduce((s, x) => ({ caiu: s.caiu + x.caiu, pc: s.pc + x.pc }), { caiu: 0, pc: 0 })
      return { andar: a, horas: cols.map((h) => ({ h, ...(c[h] || { caiu: 0, pc: 0 }) })), total }
    })
  const libs = (d.liberacoes || []).filter((l) => l.em >= new Date(Date.parse(ini + ':00:00Z') + 3 * 3600000).toISOString()).slice(-8).reverse()
  return { cols, linhas, libs, minAviso: d.min_aviso || 10 }
}

function Tipos(props) {
  const { dados: extras } = usePainel('extras_ecom')
  const [andarSel, setAndarSel] = useState('')
  const crit = calcCrit(extras, andarSel)
  const v = (x) => fmt(crit.temPecas ? x.pc : x.n)
  return (
    <div {...herda(props)} className="panel">
      <div className="panel-head">
        <h3>E-commerce · peças do turno por tipo</h3>
        <span className="hint">
          Peças bipadas no turno: Multi e Single pelo Picking task criteria (AP e FTW somados), BY ORDER e Bulk{crit && crit.em && ` · atualizado ${hhmm(crit.em)}`}
        </span>
      </div>
      {!crit ? (
        <p className="vazio">⏳ Aguardando o coletor (conta as tarefas por tipo a cada 15 min)</p>
      ) : !crit.total.n && !crit.andares.length ? (
        <p className="vazio">{crit.sem ? `O banco não tem o Picking task criteria nas ${fmt(crit.sem)} WRPICK montadas no turno.` : 'Nenhuma tarefa do E-commerce montada neste turno ainda.'}</p>
      ) : (
        <>
          {crit.andares.some((a) => a !== '—') && (
            <div className="filtro" role="group" aria-label="Andar">
              <button type="button" className={cl({ on: !crit.sel })} aria-pressed={!crit.sel} onClick={() => setAndarSel('')}>
                Todos
              </button>
              {crit.andares.map((a) => (
                <button key={a} type="button" className={cl({ on: crit.sel === a })} aria-pressed={crit.sel === a} onClick={() => setAndarSel(a)}>
                  {a}
                </button>
              ))}
            </div>
          )}
          <p className="resumo">
            {crit.resumo.map((r, i) => (
              <Fragment key={r.tipo}>
                {i > 0 && ' · '}
                <b>{v(r)}</b>
                {crit.temPecas ? ' pç' : ''} {r.tipo}
              </Fragment>
            ))}
            {crit.sel && ` · no ${crit.sel}`}
          </p>
          <div className="rolar">
            <table className="tab">
              <thead>
                <tr>
                  <th>Hora</th>
                  {crit.tipos.map((t) => (
                    <th key={t}>{t}</th>
                  ))}
                  <th>Total</th>
                </tr>
              </thead>
              <tbody>
                {crit.porHora.map((r) => (
                  <tr key={r.h}>
                    <th>{r.h}h</th>
                    {r.cel.map((x, i) => (
                      <td key={i} className={cl({ zero: !x.n })}>
                        {!x.n ? '—' : crit.temPecas ? <b>{fmt(x.pc)}</b> : fmt(x.n)}
                      </td>
                    ))}
                    <td className="tot">
                      <b>{v(r.tot)}</b>
                    </td>
                  </tr>
                ))}
                <tr className="linha-tot">
                  <th>No turno</th>
                  {crit.totais.map((x, i) => (
                    <td key={i} className="tot">
                      <b>{v(x)}</b>
                      {crit.tipos[i] === 'BY ORDER' && crit.partes && <small className="partes">{crit.partes}</small>}
                    </td>
                  ))}
                  <td className="tot">
                    <b>{v(crit.total)}</b>
                  </td>
                </tr>
              </tbody>
            </table>
          </div>
          {crit.temPecas && crit.porAndar.length > 0 && (
            <>
              <h4 className="sub">Por andar · no turno</h4>
              <div className="rolar">
                <table className="tab">
                  <thead>
                    <tr>
                      <th>Andar</th>
                      {crit.tiposAndar.map((t) => (
                        <th key={t}>{t}</th>
                      ))}
                      <th>Total</th>
                    </tr>
                  </thead>
                  <tbody>
                    {crit.porAndar.map((r) => (
                      <tr key={r.andar} className={cl({ marcado: crit.sel === r.andar })}>
                        <th>{r.andar}</th>
                        {r.cel.map((x, i) => (
                          <td key={i} className={cl({ zero: !x.n })}>
                            {x.n ? <b>{fmt(x.pc)}</b> : '—'}
                          </td>
                        ))}
                        <td className="tot">
                          <b>{fmt(r.tot.pc)}</b>
                        </td>
                      </tr>
                    ))}
                    <tr className="linha-tot">
                      <th>Total</th>
                      {crit.totalTipo.map((x, i) => (
                        <td key={i} className="tot">
                          <b>{fmt(x.pc)}</b>
                        </td>
                      ))}
                      <td className="tot">
                        <b>{fmt(crit.totalAndares.pc)}</b>
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </>
          )}
          <p className="nota">
            {crit.temPecas
              ? `Peças pela hora em que a tarefa foi concluída. Peças bipadas no turno, pela hora e pelo andar do bip (o mesmo total da produção do E-commerce). Multi e Single pelo criteria da WRPICK de cada peça; BY ORDER e Bulk são os mesmos números dos painéis deles; o Bulk não é do mezanino e fica fora do andar.${crit.semTipo ? ` ${fmt(crit.semTipo)} pç bipadas sem tipo identificado não entram.` : ''}`
              : 'Quantidade de tarefas pela hora em que foram concluídas.'}{' '}
            WRPICK montadas; no Bulk, as tarefas de pick.{crit.sem ? ` ${fmt(crit.sem)} sem criteria não entram.` : ''}
          </p>
        </>
      )}
    </div>
  )
}

function Liberadas(props) {
  const { dados, atualizado: em } = usePainel('ecom_ready')
  const tabela = calcTabela(dados)
  return (
    <div {...herda(props)} className="panel">
      <div className="panel-head">
        <h3>E-commerce · tarefas liberadas por hora</h3>
        <span className="hint">Regular e PP, WRPICK liberadas para montar por hora{em && ` · atualizado ${hhmm(em)}`}</span>
      </div>
      {!tabela ? (
        <p className="vazio">⏳ Aguardando o coletor (lista das WRPICK do E-commerce no Para montar)</p>
      ) : (
        <>
          {tabela.linhas.length ? (
            <div className="rolar">
              <table className="tab">
                <thead>
                  <tr>
                    <th>Andar</th>
                    {tabela.cols.map((h) => (
                      <th key={h}>{rotHora(h)}</th>
                    ))}
                    <th>No turno</th>
                  </tr>
                </thead>
                <tbody>
                  {tabela.linhas.map((l) => (
                    <tr key={l.andar}>
                      <th>{l.andar}</th>
                      {l.horas.map((c) => (
                        <td key={c.h} className={cl({ zero: !c.caiu })} title={c.caiu ? `${fmt(c.caiu)} tarefas (${fmt(c.pc)} pç) liberadas às ${rotHora(c.h)}` : ''}>
                          {c.caiu ? (
                            <>
                              <b>{fmt(c.caiu)}</b> <small>{fmt(c.pc)} pç</small>
                            </>
                          ) : (
                            '—'
                          )}
                        </td>
                      ))}
                      <td className="tot">
                        <b>{fmt(l.total.caiu)}</b> <small>{fmt(l.total.pc)} pç</small>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="vazio">Nenhuma tarefa do E-commerce liberada neste turno ainda.</p>
          )}
          <p className="nota">Tarefas (e peças) liberadas em cada hora, em cada andar. A hora é a da liberação no banco.</p>
          {tabela.libs.length > 0 && (
            <div className="libs">
              <small>Liberações ({tabela.minAviso}+ tarefas de uma vez num andar)</small>
              <ul>
                {tabela.libs.map((x) => (
                  <li key={x.chave}>
                    <span className="h">{hhmm(x.em)}</span> <b>{x.andar}</b> · {fmt(x.tarefas)} tarefas · {fmt(x.pecas)} pç
                    {x.texto && <p className="lib-txt">{x.texto}</p>}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// parte: 'tipos' (Montadas por tipo) ou 'liberadas' (Liberadas E-com)
export default function EcomReady(props) {
  return props.parte === 'tipos' ? <Tipos {...props} /> : <Liberadas {...props} />
}
