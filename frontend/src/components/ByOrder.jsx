// Aba "BY ORDER":
//  - Para montar: WRPICK BY ORDER (Ready For Assignment) por andar, simples e multinível, e os grupos
//    multinível (task groups BY_ORD_*_MULTI) com os andares de cada grupo.
//  - Aviso: carrinho BY ORDER montado num andar abaixo do andar mais alto que ele tem para coletar
//    (o BY ORDER começa de cima: M3, M2, M1, MT).
//  - Carrinhos montados de BY ORDER por andar (PickCart byorder).
// Com persona: a mesma tela para a Persona (para_montar_persona e as PICK marcadas persona).
import { Fragment, useState } from 'react'
import { usePainel, fmt } from '../lib/painel.js'
import { ORDEM_BYORDER, avisoByorder } from '../lib/manhattan.js'
import PickCart from './PickCart.jsx'
import { herda, cl } from '../lib/escopo.js'
import './ByOrder.escopo.css'

const ehMulti = (tipo) => /multin/i.test(tipo)
// Andares de um grupo: B2C_MZ2R_BYOrder -> M2, B2C_MZTR_BYOrder -> MT, BY_ORD_M3_MULTI -> M3
function andaresDoGrupo(chave) {
  const l = new Set()
  for (const g of chave.split('·').map((x) => x.trim())) {
    let m = g.match(/MZ([123T])R/i)
    if (m) l.add(m[1].toUpperCase() === 'T' ? 'MT' : 'M' + m[1])
    m = g.match(/BY_ORD_(M[123]|MT)_MULTI/i)
    if (m) l.add(m[1].toUpperCase())
  }
  return ORDEM_BYORDER.filter((a) => l.has(a))
}
const chaveLinha = (g) => g.chave + '|' + g.andar

export default function ByOrder(props) {
  const { persona = false } = props
  const NOME = persona ? 'Persona' : 'BY ORDER'
  const montar = usePainel(persona ? 'para_montar_persona' : 'para_montar_byorder')
  const carts = usePainel('pick_cart')
  const [abertos, setAbertos] = useState(new Set())

  const tipos = (montar.dados && montar.dados.tipos) || {}
  const soma = (filtro, andar, campo) =>
    Object.entries(tipos)
      .filter(([tipo]) => filtro(tipo))
      .reduce((s, [, x]) => s + (Number(((x || {})[andar] || {})[campo]) || 0), 0)
  const andares = ORDEM_BYORDER.map((a) => ({
    andar: a,
    simples: { tarefas: soma((t) => !ehMulti(t), a, 'tarefas'), pecas: soma((t) => !ehMulti(t), a, 'pecas') },
    multi: { tarefas: soma(ehMulti, a, 'tarefas'), pecas: soma(ehMulti, a, 'pecas') },
  }))
  const totalMontar = andares.reduce((s, a) => ({ tarefas: s.tarefas + a.simples.tarefas + a.multi.tarefas, pecas: s.pecas + a.simples.pecas + a.multi.pecas }), { tarefas: 0, pecas: 0 })
  const d = montar.dados || {}
  const multinivel = d.tarefas || d.multinivel || []
  const wrDaLinha = (chave, andar) =>
    multinivel
      .filter((m) => (m.grupo || '(sem grupo)') === chave && m.andar_origem === andar)
      .map((m) => {
        const ands = ORDEM_BYORDER.filter((a) => m.andares && m.andares[a]).map((a) => ({ andar: a, pecas: Number(m.andares[a].pecas) || 0, enderecos: Number(m.andares[a].enderecos) || 0 }))
        return { tarefa: m.tarefa, andares: ands, pecas: ands.reduce((x, a) => x + a.pecas, 0) }
      })
      .sort((a, b) => b.pecas - a.pecas || (a.tarefa < b.tarefa ? -1 : 1))
  const grupos = []
  for (const [chave, porAndar] of Object.entries(d.grupos || {}))
    for (const a of ORDEM_BYORDER) {
      const x = (porAndar || {})[a]
      if (!x || !Number(x.tarefas)) continue
      const doGrupo = andaresDoGrupo(chave)
      const ands = doGrupo.length ? doGrupo : [a]
      const wr = wrDaLinha(chave, a)
      const coleta = ORDEM_BYORDER.filter((y) => wr.some((w) => w.andares.some((z) => z.andar === y)))
      const andaresLinha = coleta.length ? coleta : ands
      grupos.push({ chave, andar: a, tarefas: Number(x.tarefas), pecas: Number(x.pecas) || 0, andares: andaresLinha, multi: /MULTI/i.test(chave), comeca: andaresLinha[0] || a, wr })
    }
  grupos.sort((p, q) => ORDEM_BYORDER.indexOf(p.andar) - ORDEM_BYORDER.indexOf(q.andar) || q.tarefas - p.tarefas)

  const alternar = (g) => {
    const n = new Set(abertos)
    const k = chaveLinha(g)
    n.has(k) ? n.delete(k) : n.add(k)
    setAbertos(n)
  }
  const todosAbertos = grupos.filter((g) => g.wr.length).every((g) => abertos.has(chaveLinha(g)))
  const alternarTodos = () => setAbertos(todosAbertos ? new Set() : new Set(grupos.filter((g) => g.wr.length).map(chaveLinha)))
  function baixar() {
    const cab = ['Andar origem', 'Tipo', 'Task groups', 'WRPICK', ...ORDEM_BYORDER.map((a) => 'Peças ' + a), 'Peças total', 'Endereços']
    const linhas = [cab]
    for (const g of grupos)
      for (const w of g.wr) {
        const por = Object.fromEntries(w.andares.map((a) => [a.andar, a]))
        linhas.push([g.andar, g.multi ? 'Multinível' : 'Simples', g.chave, w.tarefa, ...ORDEM_BYORDER.map((a) => (por[a] ? por[a].pecas : '')), w.pecas, w.andares.reduce((x, a) => x + a.enderecos, 0)])
      }
    const csv = '﻿' + linhas.map((l) => l.map((c) => `"${String(c ?? '').replace(/"/g, '""')}"`).join(';')).join('\r\n')
    const a = document.createElement('a')
    a.href = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const dt = new Date().toLocaleString('sv-SE', { timeZone: 'America/Sao_Paulo' }).slice(0, 16).replace(/[-: ]/g, '')
    a.download = `wrpick_${persona ? 'persona' : 'byorder'}_${dt}.csv`
    a.click()
    setTimeout(() => URL.revokeObjectURL(a.href), 5000)
  }
  const marca = (t) => (persona ? t.persona : t.byorder)
  const listaCarts = (carts.dados && carts.dados.lista) || []
  const errados = listaCarts
    .filter(marca)
    .map((t) => ({ t, aviso: avisoByorder(t) }))
    .filter((x) => x.aviso)
  const semMarca = listaCarts.length > 0 && !listaCarts.some((t) => (persona ? 'persona' : 'byorder') in t)

  return (
    <div {...herda(props)} className="byo">
      {montar.erro && <p className="erro">⚠ {montar.erro}</p>}
      <div className="filtros">
        <span className="hint">
          Para montar lido às {montar.lido || '—'} · carrinhos às {carts.lido || '—'} · atualiza a cada 1 min
        </span>
      </div>

      {errados.length ? (
        <div className="aviso-antigo vermelho" role="alert">
          <div className="aa-linha">
            <span className="aa-tit">
              ⚠ {errados.length} carrinho{errados.length === 1 ? '' : 's'} {NOME} montado{errados.length === 1 ? '' : 's'} abaixo do andar de início
            </span>
            <span className="hint">O {NOME} começa de cima: M3 → M2 → M1 → MT</span>
          </div>
          <div className="aa-lista">
            {errados.map((x) => (
              <span key={x.t.tarefa} className="aa-item">
                {x.t.carrinho && <span className="cart">{x.t.carrinho}</span>} montado no <b>{x.aviso.montado}</b>, tem coleta no <b>{x.aviso.comeca}</b> <small className="mono">{x.t.tarefa}</small>
                {x.t.usuario && <small> · {x.t.usuario}</small>}
              </span>
            ))}
          </div>
        </div>
      ) : (
        semMarca && <p className="hint aviso-agente">O coletor ainda não marcou quais carrinhos são de {NOME}.</p>
      )}

      <div className="panel">
        <div className="panel-head">
          <h3>
            Para montar · {fmt(totalMontar.tarefas)} tarefa{totalMontar.tarefas === 1 ? '' : 's'} · {fmt(totalMontar.pecas)} peças
          </h3>
          <span className="hint">WRPICK {NOME} em Ready For Assignment, do andar de cima para baixo</span>
        </div>
        <div className="cards">
          {andares.map((a) => (
            <div key={a.andar} className="card-andar">
              <span className="ca-topo">
                <b>{a.andar}</b>
                <span className="ca-n">
                  {fmt(a.simples.tarefas + a.multi.tarefas)}
                  <small> tarefas</small>
                </span>
                <span className="ca-pc">{fmt(a.simples.pecas + a.multi.pecas)} pç</span>
              </span>
              <span className="ca-st">
                <span>
                  Simples <b>{fmt(a.simples.tarefas)}</b> · {fmt(a.simples.pecas)} pç
                </span>
                <span>
                  Multinível <b>{fmt(a.multi.tarefas)}</b> · {fmt(a.multi.pecas)} pç
                </span>
              </span>
            </div>
          ))}
        </div>

        {grupos.some((g) => g.wr.length) && (
          <div className="abrir-todos">
            <button type="button" className="btn-sec" onClick={baixar}>
              ⬇ Baixar Excel
            </button>
            <button type="button" className="btn-sec" onClick={alternarTodos}>
              {todosAbertos ? '▴ Recolher todas as WRPICK' : '▾ Mostrar todas as WRPICK'}
            </button>
          </div>
        )}
        {grupos.length ? (
          <div className="scroll-x">
            <table className="tbl cartoes">
              <thead>
                <tr>
                  <th>Andar</th>
                  <th>Tipo</th>
                  <th>Task groups</th>
                  <th title="Andares onde as WRPICK coletam (task detail), de cima para baixo">Andares da coleta</th>
                  <th className="n">Tarefas</th>
                  <th className="n">Peças</th>
                  <th>WRPICK</th>
                </tr>
              </thead>
              <tbody>
                {grupos.map((g) => {
                  const aberto = abertos.has(chaveLinha(g))
                  return (
                    <Fragment key={g.chave + g.andar}>
                      <tr className="tarefa">
                        <td className="andar">{g.andar}</td>
                        <td>
                          <span className={cl('st', g.multi ? 'multi' : '')}>{g.multi ? 'Multinível' : 'Simples'}</span>
                        </td>
                        <td className="grupos mono">{g.chave}</td>
                        <td>
                          {g.andares.map((a, k) => (
                            <span key={a} className={cl('chip', { topo: k === 0 && g.andares.length > 1 })}>
                              {a}
                            </span>
                          ))}
                        </td>
                        <td className="n forte">{fmt(g.tarefas)}</td>
                        <td className="n">{fmt(g.pecas)}</td>
                        <td>
                          {g.wr.length ? (
                            <button type="button" className="btn-sec abrir" aria-expanded={aberto} onClick={() => alternar(g)}>
                              {aberto ? '▴ Recolher' : `▾ ${g.wr.length} WRPICK`}
                            </button>
                          ) : (
                            <span className="hint">—</span>
                          )}
                        </td>
                      </tr>
                      {g.wr.length > 0 && aberto && (
                        <tr className="wr-linha">
                          <td colSpan="7">
                            <div className="wr-lista">
                              {g.wr.map((w) => (
                                <div key={w.tarefa} className="wr-item">
                                  <span className="mono wr-id">{w.tarefa}</span>
                                  <span className="wr-ands">
                                    {w.andares.map((a) => (
                                      <span key={a.andar} className="chip" title={`${a.enderecos} endereço(s)`}>
                                        {a.andar} <b>{fmt(a.pecas)}</b> pç
                                      </span>
                                    ))}
                                  </span>
                                  <span className="wr-tot">{fmt(w.pecas)} pç</span>
                                </div>
                              ))}
                              {g.tarefas > g.wr.length && <p className="hint">+ {g.tarefas - g.wr.length} tarefa(s) deste grupo sem a lista</p>}
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>
        ) : (
          <p className="vazio-p">Nenhuma tarefa {NOME} para montar.</p>
        )}
      </div>

      <h3 className="sec">Carrinhos {NOME} montados</h3>
      {persona ? <PickCart persona /> : <PickCart byorder />}
    </div>
  )
}
