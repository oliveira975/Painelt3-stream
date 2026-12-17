// Aba "Consolidação": um card por resource batch com as tarefas, os pick carts e os totes, onde cada tote
// está (picking -> FLW) e a situação do batch:
//   Picking: ainda tem tarefa aberta · A caminho: picking acabou, falta tote no FLW
//   Pronta para consolidação: tarefas concluídas e todos os totes no FLW · Em consolidação: apareceu PACK*
// Foto do coletor (chave consolidacao), lida do banco a cada minuto.
import { useState } from 'react'
import { usePainel } from '../lib/painel.js'
import { useAgora, tempoDesde } from '../lib/tempo.js'
import { herda, cl } from '../lib/escopo.js'
import './Consolidacao.escopo.css'

const SIT = {
  consolidacao: { nome: 'Em consolidação', curto: 'Em consolidação', icone: '🔄' },
  pronta: { nome: 'Pronta para consolidação', curto: 'Prontas', icone: '✅' },
  a_caminho: { nome: 'A caminho do FLW', curto: 'A caminho', icone: '🚚' },
  picking: { nome: 'Picking', curto: 'Picking', icone: '⏳' },
}
const EST_TOTE = {
  consolidacao: 'Em consolidação',
  flw: 'No FLW',
  a_caminho: 'A caminho',
  picking: 'Em separação',
}
// Horas vêm do banco já em Brasília ("AAAA-MM-DDTHH:MM:SS")
const hm = (t) => (t ? t.slice(11, 16) : '—')
const dm = (t) => (t ? `${t.slice(8, 10)}/${t.slice(5, 7)} ${t.slice(11, 16)}` : '—')
const minDesde = (t) => {
  if (!t) return null
  const d = Date.parse(t + '-03:00')
  return isNaN(d) ? null : Math.max(0, Math.round((Date.now() - d) / 60000))
}
const dur = (m) => (m == null ? '' : m < 60 ? `${m} min` : `${Math.floor(m / 60)}h${String(m % 60).padStart(2, '0')}`)
const dataHora = (iso) =>
  new Date(iso).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
const pl = (n, s = 's') => (n === 1 ? '' : s)

export default function Consolidacao(props) {
  const { dados, erro, carregando, lido } = usePainel('consolidacao')
  const [filtro, setFiltro] = useState('')
  const [busca, setBusca] = useState('')
  const [aberto, setAberto] = useState({})
  const agora = useAgora()
  const lista = (dados && dados.batches) || []
  const conta = (dados && dados.contagem) || {}
  const q = busca.trim().toUpperCase()
  const vis = lista.filter(
    (b) =>
      (!filtro || b.situacao === filtro) &&
      (!q || b.batch.toUpperCase().includes(q) || b.carrinhos.some((c) => c.toUpperCase().includes(q)) || (b.flws || []).some((c) => c.local.toUpperCase().includes(q)) || b.lista_totes.some((t) => t.tote.includes(q))),
  )

  return (
    <div {...herda(props)} className="cons">
      {erro ? <p className="erro">⚠ {erro}</p> : !dados && carregando ? <p className="vazio">Carregando…</p> : !dados && <p className="vazio">Ainda não chegou nada do coletor.</p>}
      {dados && (
        <>
          <div className="resumo">
            {Object.entries(SIT).map(([k, s]) => (
              <button key={k} type="button" className={cl('res', k, { on: filtro === k })} onClick={() => setFiltro(filtro === k ? '' : k)}>
                <span className="res-n">{conta[k] || 0}</span>
                <span className="res-l">
                  {s.icone} {s.curto}
                </span>
              </button>
            ))}
          </div>
          <div className="filters">
            <input className="busca" value={busca} onChange={(e) => setBusca(e.target.value)} placeholder="Batch, FLW, pick cart ou tote" aria-label="Buscar batch, FLW, pick cart ou tote" />
            {filtro && (
              <button type="button" className="link" onClick={() => setFiltro('')}>
                Mostrar todos
              </button>
            )}
            <span className="hint">
              Batches das últimas {dados.janela_h} h · banco lido às {lido} · atualiza a cada 1 min
            </span>
          </div>

          {!vis.length && <p className="vazio">{lista.length ? 'Nenhum batch com esse filtro.' : 'Nenhum batch nas últimas horas.'}</p>}

          <div className="cards">
            {vis.map((b) => {
              const s = SIT[b.situacao] || SIT.picking
              const pct = b.totes ? Math.round((b.no_flw / b.totes) * 100) : 0
              const espera = b.situacao === 'pronta' ? minDesde(b.pronta_em) : null
              const ab = !!aberto[b.batch]
              const idade = b.batch_desde ? tempoDesde(b.batch_desde, agora) : null
              return (
                <div key={b.batch} className={cl('card', b.situacao)}>
                  <div className="card-head">
                    <span className="batch">{b.batch}</span>
                    <span className={cl('sit', b.situacao)}>
                      {s.icone} {s.nome}
                    </span>
                  </div>
                  <div className="barra" title={`${b.no_flw} de ${b.totes} totes no FLW`}>
                    <span style={{ width: pct + '%' }}></span>
                  </div>
                  <div className="grade">
                    <div>
                      <span className="lbl">Totes no FLW</span>
                      <span className="v">
                        {b.no_flw}/{b.totes}
                      </span>
                    </div>
                    <div>
                      <span className="lbl">Tarefas</span>
                      <span className="v">
                        {b.tarefas - b.tarefas_abertas}/{b.tarefas}
                        <small> concluídas</small>
                      </span>
                    </div>
                    <div>
                      <span className="lbl">Peças</span>
                      <span className="v">{Math.round(b.pecas).toLocaleString('pt-BR')}</span>
                    </div>
                  </div>
                  <p className="linha-info">
                    {b.situacao === 'picking' && (
                      <>
                        {b.tarefas_abertas} tarefa{pl(b.tarefas_abertas)} aberta{pl(b.tarefas_abertas)}
                        {b.em_separacao > 0 && ` · ${b.em_separacao} tote${pl(b.em_separacao)} em separação`}
                      </>
                    )}
                    {b.situacao === 'a_caminho' && `Picking concluído · falta${b.a_caminho === 1 ? '' : 'm'} ${b.a_caminho} tote${pl(b.a_caminho)} chegar ao FLW`}
                    {b.situacao === 'pronta' && `Todos no FLW desde ${hm(b.pronta_em)}${espera != null ? ` · esperando há ${dur(espera)}` : ''}`}
                    {b.situacao === 'consolidacao' && `PACK desde ${hm(b.consolidacao_em)}`}
                  </p>
                  <div className="chips">
                    {idade && (
                      <span className={cl('hora', idade.cor)} title={`Batch criado ${dataHora(b.batch_desde)}`}>
                        {idade.texto}
                      </span>
                    )}
                    {(b.flws || []).map((c) => (
                      <span key={c.local} className="chip" title={`${c.totes} tote${pl(c.totes)} na posição ${c.local}`}>
                        {c.local}
                        {b.flws.length > 1 && <small className="qt"> · {c.totes}</small>}
                      </span>
                    ))}
                    {!(b.flws || []).length && <span className="chip vazio-flw">sem FLW ainda</span>}
                  </div>
                  <button type="button" className="link ver" aria-expanded={ab} onClick={() => setAberto({ ...aberto, [b.batch]: !ab })}>
                    {ab ? '▲ Esconder' : `▼ Ver ${b.totes} tote${pl(b.totes)} e ${b.tarefas} tarefa${pl(b.tarefas)}`}
                  </button>
                  {ab && (
                    <div className="det">
                      <div className="scroll-x">
                        <table className="tbl">
                          <thead>
                            <tr>
                              <th>Tote</th>
                              <th>Situação</th>
                              <th>Tarefa · carrinho</th>
                              <th>Último pick</th>
                              <th>FLW</th>
                              <th>PACK</th>
                            </tr>
                          </thead>
                          <tbody>
                            {b.lista_totes.map((t) => (
                              <tr key={t.tote}>
                                <td className="mono forte">{t.tote}</td>
                                <td>
                                  <span className={cl('est', t.estado)}>{EST_TOTE[t.estado] || t.estado}</span>
                                </td>
                                <td className="mono">
                                  {t.tarefas.join(', ')}
                                  {t.carrinhos.length > 0 && <span className="sub">{t.carrinhos.join(', ')}</span>}
                                </td>
                                <td>{dm(t.ultimo_pick)}</td>
                                <td>
                                  {t.flw_em ? (
                                    <>
                                      {hm(t.flw_em)}
                                      <span className="sub mono">{t.flw_local}</span>
                                    </>
                                  ) : (
                                    '—'
                                  )}
                                </td>
                                <td className="mono">
                                  {t.pack ? (
                                    <>
                                      {t.pack}
                                      <span className="sub">{hm(t.pack_em)}</span>
                                    </>
                                  ) : (
                                    '—'
                                  )}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                      <div className="scroll-x">
                        <table className="tbl">
                          <thead>
                            <tr>
                              <th>Tarefa</th>
                              <th>Status</th>
                              <th>Pick cart</th>
                              <th>Picker</th>
                              <th>Andar</th>
                            </tr>
                          </thead>
                          <tbody>
                            {b.lista_tarefas.map((t) => (
                              <tr key={t.tarefa}>
                                <td className="mono forte">{t.tarefa}</td>
                                <td>
                                  <span className={cl('est', t.aberta ? 'picking' : 'flw')}>{t.status}</span>
                                </td>
                                <td className="mono">{t.carrinho || '—'}</td>
                                <td>{t.usuario || '—'}</td>
                                <td>{t.andar}</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  )}
                </div>
              )
            })}
          </div>
          <p className="nota">
            Pronta para consolidação = todas as tarefas do batch concluídas e todos os totes no FLW (OBPW com destino FLW*). Em consolidação = apareceu a tarefa
            PACK* do tote.
          </p>
        </>
      )}
    </div>
  )
}
