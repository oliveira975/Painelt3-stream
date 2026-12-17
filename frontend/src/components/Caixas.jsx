// Aba "Caixas": escolhe o andar pelo qual está responsável e diz quantas caixas de cada tamanho tem lá.
// O site compara com o que o Container size pede no andar (B2B + ALPAR) e, se um tamanho ficar abaixo
// de 50% do pedido, abre um pop-up (alertas.js, tipo "caixa"). Grava pela API (/api/estoque).
// Caixas usadas: quando o Container size de um tamanho baixa no andar, a diferença sai do que você tem.
import { useEffect, useState } from 'react'
import { ANDARES, CAIXAS_CARRINHO, caixasDoAndar, nomeCaixa, LIMITE_CAIXA } from '../lib/manhattan.js'
import { herda, cl } from '../lib/escopo.js'
import './Caixas.escopo.css'

const fmt = (v) => Math.round(v || 0).toLocaleString('pt-BR')
const hhmm = (iso) => {
  const d = iso ? new Date(iso) : null
  return d && !isNaN(d) ? d.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }) : ''
}

export default function Caixas(props) {
  const { containerSize = null, estoque = { meu: null, todos: [] }, podeEditar = false, onMudou } = props
  const t0 = containerSize && containerSize.tamanhos
  const tamanhos = t0 && t0.length ? t0 : Object.keys(CAIXAS_CARRINHO)
  const [andar, setAndar] = useState('')
  const [caixas, setCaixas] = useState({})
  const [mexendo, setMexendo] = useState(false)
  const [salvando, setSalvando] = useState(false)
  const [msg, setMsg] = useState('')
  const [erro, setErro] = useState('')
  const meu = estoque && estoque.meu
  // Formulário: só recarrega do servidor enquanto ninguém está mexendo
  useEffect(() => {
    if (mexendo) return
    setAndar((meu && meu.andar) || '')
    setCaixas({ ...((meu && meu.caixas) || {}) })
  }, [meu]) // eslint-disable-line react-hooks/exhaustive-deps

  const pede = andar ? caixasDoAndar(containerSize, andar) : {}
  const linhas = tamanhos.map((t) => {
    const p = pede[t] || 0
    const bruto = caixas[t]
    const informado = bruto !== '' && bruto != null && isFinite(Number(bruto))
    const tem = informado ? Number(bruto) : null
    const baixo = informado && p > 0 && tem < p * LIMITE_CAIXA
    const usadas = Number(((meu && meu.usadas) || {})[t]) || 0
    return { t, pede: p, tem, informado, baixo, falta: informado ? Math.max(p - tem, 0) : 0, usadas }
  })
  const nBaixo = linhas.filter((l) => l.baixo).length
  const mudou = () => {
    setMexendo(true)
    setMsg('')
  }
  async function salvar(ev) {
    ev.preventDefault()
    setSalvando(true)
    setErro('')
    setMsg('')
    const c = {}
    for (const [k, v] of Object.entries(caixas)) if (v !== '' && v != null && isFinite(Number(v))) c[k] = Math.max(0, Math.floor(Number(v)))
    try {
      const r = await fetch('/api/estoque', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ andar: andar || null, caixas: c }) })
      const j = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(j.erro || 'HTTP ' + r.status)
      setMexendo(false)
      setMsg(andar ? `Salvo às ${hhmm(new Date().toISOString())}.` : 'Salvo: você não está responsável por nenhum andar.')
      onMudou && onMudou()
    } catch (e) {
      setErro('Não salvou: ' + e.message)
    } finally {
      setSalvando(false)
    }
  }
  const outros = ((estoque && estoque.todos) || []).map((u) => {
    const p = caixasDoAndar(containerSize, u.andar)
    return {
      ...u,
      cel: tamanhos.map((t) => {
        const tem = (u.caixas || {})[t]
        const informado = tem != null
        return { t, tem, pede: p[t] || 0, informado, baixo: informado && (p[t] || 0) > 0 && tem < (p[t] || 0) * LIMITE_CAIXA }
      }),
    }
  })
  const containerHora = hhmm(containerSize && containerSize.atualizado_em)

  return (
    <div {...herda(props)} className="cx">
      <form className="card" onSubmit={salvar}>
        <div className="tit">Meu andar</div>
        <div className="sub">
          Escolha o andar que você está cuidando e coloque quantas caixas de cada tamanho tem lá. Se alguma ficar abaixo de 50% do que o Container size pede no andar (B2B + ALPAR), aparece um
          pop-up pra você. Quando o Container size de um tamanho baixa, a diferença conta como caixas usadas e sai sozinha do que você tem. Quando chegar caixa nova, coloque o total e salve.
          {containerHora && ` Container size atualizado às ${containerHora}.`}
        </div>

        <div className="seg" role="group" aria-label="Andar">
          <button
            type="button"
            className={cl({ on: !andar })}
            onClick={() => {
              setAndar('')
              mudou()
            }}
          >
            Nenhum
          </button>
          {ANDARES.map((a) => (
            <button
              key={a}
              type="button"
              className={cl({ on: andar === a })}
              onClick={() => {
                setAndar(a)
                mudou()
              }}
            >
              {a}
            </button>
          ))}
        </div>

        {!containerSize && <p className="aviso">⏳ Aguardando o coletor (Container size).</p>}

        {andar && (
          <div className="caixas">
            {linhas.map((l) => (
              <label key={l.t} className={cl('caixa', { baixo: l.baixo })}>
                <span className="nome">Caixa {nomeCaixa(l.t)}</span>
                <input
                  type="number"
                  min="0"
                  inputMode="numeric"
                  placeholder="—"
                  value={caixas[l.t] ?? ''}
                  onChange={(e) => {
                    setCaixas({ ...caixas, [l.t]: e.target.value })
                    mudou()
                  }}
                />
                <span className="pede">
                  pede <b>{fmt(l.pede)}</b>
                </span>
                {l.usadas > 0 && !mexendo && (
                  <span className="pede">
                    usadas <b>{fmt(l.usadas)}</b>
                  </span>
                )}
                {l.baixo ? <span className="estado">⚠ faltam {fmt(l.falta)}</span> : l.informado && l.pede > 0 && <span className="estado ok">ok</span>}
              </label>
            ))}
          </div>
        )}

        {andar && nBaixo > 0 && (
          <p className="resumo baixo">
            {nBaixo} tamanho{nBaixo > 1 ? 's' : ''} abaixo de 50% do que o {andar} pede.
          </p>
        )}

        <div className="rodape">
          <button type="submit" className="btn-pri" disabled={salvando}>
            {salvando ? 'Salvando…' : 'Salvar'}
          </button>
          {msg ? (
            <span className="msg">{msg}</span>
          ) : (
            meu &&
            meu.informado_em &&
            !mexendo && (
              <span className="msg">
                Você informou às {hhmm(meu.informado_em)}
                {meu.atualizado_em !== meu.informado_em && hhmm(meu.atualizado_em) !== hhmm(meu.informado_em) && ` · descontou caixas usadas às ${hhmm(meu.atualizado_em)}`}
              </span>
            )
          )}
          {erro && <span className="msg erro">{erro}</span>}
        </div>
      </form>

      {podeEditar && (
        <div className="card">
          <div className="tit">Andares dos PS</div>
          <div className="sub">Caixas que cada PS tem (já sem as usadas) × o que o Container size pede no andar. Em vermelho: abaixo de 50%.</div>
          <div className="scroll-x">
            <table className="grade cartoes">
              <thead>
                <tr>
                  <th>PS</th>
                  <th>Andar</th>
                  {tamanhos.map((t) => (
                    <th key={t} className="num">
                      Caixa {nomeCaixa(t)}
                    </th>
                  ))}
                  <th className="num">Atualizado</th>
                </tr>
              </thead>
              <tbody>
                {outros.map((u, k) => (
                  <tr key={u.id + k}>
                    <td>
                      <b>{u.nome || '—'}</b>
                      {u.id === 'eu' && <small> (você)</small>}
                    </td>
                    <td>{u.andar}</td>
                    {u.cel.map((c) => (
                      <td key={c.t} className={cl('num', { baixo: c.baixo })}>
                        {c.informado ? fmt(c.tem) : '—'}
                        <small> / {fmt(c.pede)}</small>
                      </td>
                    ))}
                    <td className="num">
                      <small>{hhmm(u.atualizado_em)}</small>
                    </td>
                  </tr>
                ))}
                {!outros.length && (
                  <tr>
                    <td colSpan={tamanhos.length + 3} className="vazio">
                      Nenhum PS com andar escolhido.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  )
}
