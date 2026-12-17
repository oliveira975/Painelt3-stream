// Tela Multinível: tarefas B2B (Adidas_Pick_Cart) e ALPAR para montar com coleta em mais de um andar
// (pelo task detail). Vêm das fotos do coletor: para_montar → multinivel (B2B) e
// para_montar_alpar → multinivel (ALPAR, ex. M1 → MT).
import { usePainel, ANDARES, fmt } from '../lib/painel.js'
import { herda } from '../lib/escopo.js'
import './MultiB2B.escopo.css'

const multi = (d, tipo) => ((d && d.multinivel) || []).filter((m) => m.tipo === tipo)
// Rota da tarefa: andar de origem primeiro, depois os outros (M1 → MT)
const rota = (m) => {
  const ands = ANDARES.filter((a) => m.andares && m.andares[a])
  return [m.andar_origem, ...ands.filter((a) => a !== m.andar_origem)].filter(Boolean).join(' → ')
}

export default function MultiB2B(props) {
  const { dados, lido } = usePainel('para_montar')
  const alp = usePainel('para_montar_alpar')
  const lista = [...multi(dados, 'B2B'), ...multi(alp.dados, 'ALPAR')].map((m) => {
    const ands = ANDARES.filter((a) => m.andares && m.andares[a])
    return {
      ...m,
      pecas: ands.reduce((s, a) => s + (Number(m.andares[a].pecas) || 0), 0),
      enderecos: ands.reduce((s, a) => s + (Number(m.andares[a].enderecos) || 0), 0),
    }
  })
  const totalPecas = lista.reduce((s, m) => s + m.pecas, 0)
  const conta = (tipo) => lista.filter((m) => m.tipo === tipo).length

  function baixar() {
    const linhas = [['Tipo', 'Tarefa', 'Andar origem', 'Task group', 'Origem', ...ANDARES.map((a) => 'Peças ' + a), 'Peças total', 'Endereços']]
    for (const m of lista) linhas.push([m.tipo, m.tarefa, m.andar_origem, m.grupo, m.origem || '', ...ANDARES.map((a) => (m.andares[a] ? m.andares[a].pecas : '')), m.pecas, m.enderecos])
    const csv = '﻿' + linhas.map((l) => l.map((c) => `"${String(c ?? '').replace(/"/g, '""')}"`).join(';')).join('\r\n')
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const d = new Date().toLocaleString('sv-SE', { timeZone: 'America/Sao_Paulo' }).slice(0, 16).replace(/[-: ]/g, '')
    a.download = `multinivel_${d}.csv`
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  }

  return (
    <div {...herda(props)} className="mb2b mh">
      <div className="topo">
        <h3>
          B2B e Alpar multinível para montar{' '}
          <span className="hint">
            ({conta('B2B')} B2B · {conta('ALPAR')} Alpar · {fmt(totalPecas)} pç)
          </span>
        </h3>
        <span className="hint">pelo task detail · lido às {lido || alp.lido || '—'}</span>
        {lista.length > 0 && (
          <button type="button" className="btn-sec" onClick={baixar}>
            ⬇ Baixar Excel
          </button>
        )}
      </div>
      {lista.length ? (
        <div className="panel scroll-x">
          <table className="tbl cartoes">
            <thead>
              <tr>
                <th>Tipo</th>
                <th>Tarefa</th>
                <th>Andar origem</th>
                <th>Task group</th>
                {ANDARES.map((a) => (
                  <th key={a} className="n">
                    {a}
                  </th>
                ))}
                <th className="n">Total</th>
              </tr>
            </thead>
            <tbody>
              {lista.map((m) => (
                <tr key={m.tipo + m.tarefa}>
                  <td>
                    <span className={'tipo ' + (m.tipo === 'ALPAR' ? 'alpar' : 'b2b')}>{m.tipo === 'ALPAR' ? 'Alpar' : 'B2B'}</span>
                  </td>
                  <td className="mono forte">{m.tarefa}</td>
                  <td>
                    {m.andar_origem}
                    <small className="d">{rota(m)}</small>
                  </td>
                  <td className="mono grupo">{m.grupo}</td>
                  {ANDARES.map((a) => (
                    <td key={a} className="n">
                      {m.andares[a] ? (
                        <>
                          {fmt(m.andares[a].pecas)} pç<small className="d">{m.andares[a].enderecos} end.</small>
                        </>
                      ) : (
                        <span className="hint">—</span>
                      )}
                    </td>
                  ))}
                  <td className="n forte">{fmt(m.pecas)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <p className="hint vazio">Nenhuma tarefa B2B ou Alpar para montar com coleta em mais de um andar.</p>
      )}
    </div>
  )
}
