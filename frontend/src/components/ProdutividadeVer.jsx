// Aba "Produtividade" só pra ver: os cartazes salvos de cada turno, sem colar foto nem botões.
import { useState } from 'react'
import { herda } from '../lib/escopo.js'
import './ProdutividadeVer.escopo.css'

const NOMES = { 'APP/HDW': 'Apparel', FTW: 'Footwear', ECOM: 'E-commerce' }
const COR = { 'APP/HDW': '#4b2a9e', FTW: '#1463c8', ECOM: '#e8125f' }
const texto = (dt) => {
  const [a, m, d] = dt.split('-')
  return `${d}/${m}/${a}`
}

export default function ProdutividadeVer(props) {
  const { turnos = [] } = props // [{ data_turno, cartazes:[{divisao, v}] }]
  const [escolhido, setEscolhido] = useState('')
  const turno = turnos.find((t) => t.data_turno === escolhido) || turnos[0] || null
  const src = (c) => `/api/produtividade/imagem?data_turno=${turno.data_turno}&divisao=${encodeURIComponent(c.divisao)}&v=${c.v}`
  return (
    <div {...herda(props)} className="prod-ver">
      <div className="panel topo">
        <div>
          <h3>Produtividade hora a hora</h3>
          <p className="ajuda">Peças de cada picker, hora a hora, no turno da noite.</p>
        </div>
        {turnos.length > 1 ? (
          <label className="data">
            Turno da noite de{' '}
            <select value={turno ? turno.data_turno : ''} onChange={(e) => setEscolhido(e.target.value)}>
              {turnos.map((t) => (
                <option key={t.data_turno} value={t.data_turno}>
                  {texto(t.data_turno)}
                </option>
              ))}
            </select>
          </label>
        ) : (
          turno && (
            <p className="data-fixa">
              Turno da noite de <b>{texto(turno.data_turno)}</b>
            </p>
          )
        )}
      </div>
      {!turno && <p className="vazio">Nenhum cartaz de produtividade ainda.</p>}
      {(turno ? turno.cartazes : []).map((c) => (
        <section key={turno.data_turno + c.divisao} className="panel cartaz">
          <h3>
            <span className="key" style={{ background: COR[c.divisao] }}></span>
            {NOMES[c.divisao]}
          </h3>
          <img src={src(c)} alt={'Produtividade hora a hora · ' + NOMES[c.divisao]} loading="lazy" />
        </section>
      ))}
    </div>
  )
}
