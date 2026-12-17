// Janela do ⚙ da grade "Hora a hora · peças x meta ajustada": a % da meta de cada hora do turno.
// 100% = meta do turno ÷ nº de horas. Hora em branco = automática (divide o que sobra por igual).
import { useState } from 'react'
import { META_HOURS, pctsFixas, pctsEfetivas, configPcts, salvarPcts, PCTS_PADRAO, resumoPcts } from '../lib/metaHora.js'
import { useReativo } from '../lib/reativo.js'
import { herda, cl } from '../lib/escopo.js'
import './ConfigMetaHoras.escopo.css'

const fmt = (n) => (Math.round(n * 10) / 10).toLocaleString('pt-BR')
const TOTAL = 100 * META_HOURS.length

export default function ConfigMetaHoras(props) {
  const { metas = {}, onFechar } = props
  useReativo(configPcts)
  const pode = configPcts.value.pode
  const [campos, setCampos] = useState(() => Object.fromEntries(META_HOURS.map((h) => [h, pctsFixas.value[h] != null ? String(pctsFixas.value[h]) : ''])))
  const [salvando, setSalvando] = useState(false)
  const [erro, setErro] = useState('')

  const fixas = {}
  for (const h of META_HOURS) {
    const v = String(campos[h] || '').replace(',', '.').trim()
    if (v !== '') fixas[h] = Number(v)
  }
  const invalida = Object.entries(fixas).find(([, v]) => !Number.isFinite(v) || v < 0 || v > 400)
  const efetivas = pctsEfetivas(fixas)
  const somaFix = Object.values(fixas).reduce((s, v) => s + (Number.isFinite(v) ? v : 0), 0)
  const nAuto = META_HOURS.filter((h) => fixas[h] == null).length
  const aviso = invalida
    ? `${invalida[0]}h: use um número de 0 a 400.`
    : nAuto && somaFix > TOTAL
      ? `As horas fixas passam de ${TOTAL}%: as automáticas ficam com 0%.`
      : !nAuto && Math.abs(somaFix - TOTAL) > 0.5
        ? `A soma dá ${fmt(somaFix)}% (o total do turno é ${TOTAL}%): todas serão ajustadas na proporção.`
        : ''
  const divs = Object.entries(metas || {}).filter(([, m]) => m > 0)
  const pecas = (meta, h) => Math.round((meta / META_HOURS.length) * (efetivas[h] / 100)).toLocaleString('pt-BR')
  const c = configPcts.value
  const quando = c.atualizado_em
    ? `Última mudança ${new Date(c.atualizado_em).toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })}${c.atualizado_por ? ' por ' + c.atualizado_por : ''}`
    : ''

  const padrao = () => setCampos(Object.fromEntries(META_HOURS.map((h) => [h, PCTS_PADRAO[h] != null ? String(PCTS_PADRAO[h]) : ''])))
  async function salvar(ev) {
    ev.preventDefault()
    if (invalida) return
    setSalvando(true)
    setErro('')
    try {
      await salvarPcts(fixas)
      onFechar && onFechar()
    } catch (e) {
      setErro(e.message || String(e))
    } finally {
      setSalvando(false)
    }
  }

  return (
    <div {...herda(props)} className="modal-fundo" onClick={(e) => e.target === e.currentTarget && !salvando && onFechar && onFechar()}>
      <form className="modal cfg" onSubmit={salvar}>
        <h2>Meta por hora · {(ESCALAS[c.escala] || E).nome}</h2>
        <p className="sub">
          Quanto cada hora cobra da meta. <b>100%</b> = meta do turno ÷ {META_HOURS.length} horas. Deixe em branco pra hora ser <b>automática</b> (divide por igual o que sobra).
        </p>
        <table className="tab">
          <thead>
            <tr>
              <th>Hora</th>
              <th>%</th>
              <th>Fica</th>
              {divs.map(([d]) => (
                <th key={d}>{d}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {META_HOURS.map((h) => (
              <tr key={h} className={cl({ auto: fixas[h] == null })}>
                <td className="h">{h}h</td>
                <td>
                  <input
                    value={campos[h]}
                    onChange={(e) => setCampos({ ...campos, [h]: e.target.value })}
                    className="pct"
                    inputMode="decimal"
                    placeholder="auto"
                    disabled={!pode || salvando}
                    aria-label={`Porcentagem das ${h}h`}
                  />
                </td>
                <td className="ef">
                  {fmt(efetivas[h])}%{fixas[h] == null && <small> auto</small>}
                </td>
                {divs.map(([d, m]) => (
                  <td key={d} className="num">
                    {pecas(m, h)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
        {aviso && <p className="aviso">{aviso}</p>}
        {!pode && <p className="hint">Só o dono e o Dono do turno mudam as porcentagens.</p>}
        {quando && <p className="hint">{quando}</p>}
        {erro && <p className="modal-erro">{erro}</p>}
        <div className="botoes">
          {pode && (
            <button type="button" className="btn-sec esq" disabled={salvando} onClick={padrao}>
              Padrão ({resumoPcts(PCTS_PADRAO)})
            </button>
          )}
          <button type="button" className="btn-sec" disabled={salvando} onClick={() => onFechar && onFechar()}>
            {pode ? 'Cancelar' : 'Fechar'}
          </button>
          {pode && (
            <button type="submit" className="btn-pri" disabled={salvando || !!invalida}>
              {salvando ? 'Salvando…' : 'Salvar'}
            </button>
          )}
        </div>
      </form>
    </div>
  )
}
