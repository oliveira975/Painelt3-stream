// Tabela "Disponível · para montar + pick carts": peças prontas para montar + o que falta terminar nas
// tarefas em andamento (pick carts), por divisão e andar. Usada na Análise (T3) e na Visão geral do Marshall.
import { disponivelLinhas } from '../lib/manhattan.js'
import { herda, cl } from '../lib/escopo.js'
import './DisponivelMontar.escopo.css'

const DIV_COLOR = { FTW: '#d40511', 'APP/HDW': '#2a78d6', ECOM: '#c98500' }
const ANDARES = ['MT', 'M1', 'M2', 'M3']
const fmt = (n) => Math.round(Number(n) || 0).toLocaleString('pt-BR')

export default function DisponivelMontar(props) {
  const { divs, tarefas = {}, byorder = null, emProgresso = null, alpar = null, multiB2b = [], temDados = false } = props
  if (!temDados)
    return (
      <p {...herda(props)} className="demanda-vazio">
        ⏳ Aguardando o coletor (banco)
      </p>
    )
  const linhas = disponivelLinhas(divs, { tarefas, byorder, emProgresso, alpar, multiB2b })
  const soma = (k) => linhas.reduce((s, r) => s + r[k], 0)
  const somaAndar = (a) => linhas.reduce((s, r) => s + (r.andares[a] || 0), 0)
  return (
    <div {...herda(props)} className="scroll-x">
      <table className="data demanda-tbl cartoes">
        <thead>
          <tr>
            <th>Divisão</th>
            <th>Para montar</th>
            <th>Em progresso</th>
            <th>Total</th>
            {ANDARES.map((a) => (
              <th key={a}>{a}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {linhas.map((row) => (
            <tr key={row.div}>
              <th className="rowh">
                <span className="key" style={{ background: DIV_COLOR[row.div] }}></span>
                {row.div}
              </th>
              <td className="num">
                {row.alpar ? <small className="alp-nota">(Alpar = {fmt(row.alpar)})</small> : null}
                {fmt(row.montar + row.alpar)}
              </td>
              <td className="num" title={row.tarefasProg ? row.tarefasProg + ' tarefas em andamento' : ''}>
                {fmt(row.progresso)}
              </td>
              <td className="num strong">{fmt(row.total)}</td>
              {ANDARES.map((a) => (
                <td key={a} className={cl('num', { ausente: !(a in row.andares) })}>
                  {a in row.andares ? fmt(row.andares[a]) : '—'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <th className="rowh">Total</th>
            <td className="num">
              {soma('alpar') ? <small className="alp-nota">(Alpar = {fmt(soma('alpar'))})</small> : null}
              {fmt(soma('montar') + soma('alpar'))}
            </td>
            <td className="num">{fmt(soma('progresso'))}</td>
            <td className="num strong">{fmt(soma('total'))}</td>
            {ANDARES.map((a) => (
              <td key={a} className="num">
                {fmt(somaAndar(a))}
              </td>
            ))}
          </tr>
        </tfoot>
      </table>
    </div>
  )
}
