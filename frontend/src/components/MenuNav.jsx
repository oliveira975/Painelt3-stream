// Menu do site: barra de grupos (computador) + painel do grupo (o Painel tem os Favoritos) + busca Ctrl+K;
// no celular, a gaveta lateral (aberta pelo ☰ da barra de cima). Versão local: sem login (sem "Sair").
import { Fragment, useEffect, useImperativeHandle, useRef, useState } from 'react'
import Icone from './Icone.jsx'
import { useSalvo } from '../lib/ganchos.js'
import { herda, cl } from '../lib/escopo.js'
import './MenuNav.escopo.css'

const semAcento = (s) =>
  String(s || '')
    .normalize('NFD')
    .replace(/[̀-ͯ]/g, '')
    .toLowerCase()

export default function MenuNav(props) {
  const { grupos, aba = '', extras = [], aoVivo = false, ultimaMudanca = '', turno = '', onIr, onAcao, ref } = props
  const h = herda(props)
  const todas = grupos.flatMap((g) => g.telas.map((t) => ({ ...t, grupo: g })))
  const tela = (id) => todas.find((t) => t.id === id)
  const grupoAtual = tela(aba)?.grupo?.id || ''
  const somaGrupo = (g) => g.telas.reduce((s, t) => s + (t.n || 0), 0)

  const [favSalvas, setFavSalvas] = useSalvo('v2_menu_favs', [])
  const favs = (Array.isArray(favSalvas) ? favSalvas : []).map((id) => tela(id)).filter(Boolean)
  const ehFav = (id) => favSalvas.includes(id)
  const alternarFav = (id) => setFavSalvas((l) => (l.includes(id) ? l.filter((x) => x !== id) : [...l, id]))

  const [aberto, setAberto] = useState('')
  const grupoAberto = grupos.find((g) => g.id === aberto)
  const [topoPainel, setTopoPainel] = useState(0)
  const [mais, setMais] = useState(false)
  const [busca, setBusca] = useState(false)
  const [q, setQ] = useState('')
  const [sel, setSel] = useState(0)
  const campo = useRef(null)
  const railEl = useRef(null)

  function clicarGrupo(g, ev) {
    if (g.telas.length === 1 && g.id !== 'painel') return ir(g.telas[0].id)
    const novo = aberto === g.id ? '' : g.id
    setAberto(novo)
    if (novo && ev && ev.currentTarget) {
      const alto = 44 + (g.telas.length + (g.id === 'painel' ? favs.length + 2 : 0)) * 44
      const r = ev.currentTarget.getBoundingClientRect()
      setTopoPainel(Math.max(8, Math.min(r.top - 4, innerHeight - alto - 8)))
    }
  }
  function ir(id) {
    setAberto('')
    setMais(false)
    setBusca(false)
    onIr && onIr(id)
  }
  function acao(x) {
    setAberto('')
    setMais(false)
    onAcao && onAcao(x.id)
  }
  useImperativeHandle(ref, () => ({ abrirMais: () => setMais(true) }), [])

  const t0 = semAcento(q.trim())
  const achadas = todas.filter((x) => !t0 || semAcento(`${x.nome} ${x.curto} ${x.desc} ${x.grupo.nome}`).includes(t0))
  function abrirBusca() {
    setAberto('')
    setMais(false)
    setQ('')
    setSel(0)
    setBusca(true)
  }
  useEffect(() => {
    if (busca) requestAnimationFrame(() => campo.current && campo.current.focus())
  }, [busca])
  function teclaBusca(e) {
    if (e.key === 'ArrowDown') {
      e.preventDefault()
      setSel(Math.min(sel + 1, achadas.length - 1))
    } else if (e.key === 'ArrowUp') {
      e.preventDefault()
      setSel(Math.max(sel - 1, 0))
    } else if (e.key === 'Enter' && achadas[sel]) {
      ir(achadas[sel].id)
    }
  }
  const estadoBusca = useRef(busca)
  estadoBusca.current = busca
  useEffect(() => {
    function teclaGlobal(e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault()
        if (estadoBusca.current) setBusca(false)
        else abrirBusca()
      } else if (e.key === 'Escape') {
        setBusca(false)
        setAberto('')
        setMais(false)
      }
    }
    addEventListener('keydown', teclaGlobal)
    return () => removeEventListener('keydown', teclaGlobal)
  }, [])

  // Barra sem rolagem: encolhe por igual até caber na altura (mínimo 55%)
  useEffect(() => {
    function ajustar() {
      const el = railEl.current
      if (!el) return
      el.style.setProperty('--menu-zoom', '1')
      const natural = el.scrollHeight
      const z = natural > el.clientHeight ? Math.max(0.55, (el.clientHeight - 1) / natural) : 1
      el.style.setProperty('--menu-zoom', z.toFixed(3))
    }
    addEventListener('resize', ajustar)
    let obs = null
    if ('ResizeObserver' in window && railEl.current) {
      obs = new ResizeObserver(() => ajustar())
      obs.observe(railEl.current)
    }
    requestAnimationFrame(ajustar)
    return () => {
      removeEventListener('resize', ajustar)
      if (obs) obs.disconnect()
    }
  }, [grupos.length, extras.length])

  const itemTela = (t, chave, fav) => (
    <div key={chave} className={cl('item', { on: aba === t.id })}>
      <button type="button" className="item-ir" title={t.desc} onClick={() => ir(t.id)}>
        <Icone nome={t.icone} tam={22} />
        <span className="i-txt">{t.nome}</span>
        {t.n > 0 && <span className="i-badge">{t.n}</span>}
      </button>
      <button
        type="button"
        className={cl('estrela', { on: fav || ehFav(t.id) })}
        title={fav || ehFav(t.id) ? 'Tirar dos Favoritos' : 'Pôr nos Favoritos (no Painel)'}
        aria-label={fav || ehFav(t.id) ? 'Tirar dos Favoritos' : 'Pôr nos Favoritos (no Painel)'}
        onClick={() => alternarFav(t.id)}
      >
        <Icone nome={fav || ehFav(t.id) ? 'estrela' : 'estrelaV'} tam={17} />
      </button>
    </div>
  )
  const gItem = (t, chave) => (
    <button key={chave} type="button" className={cl('g-item', { on: aba === t.id })} onClick={() => ir(t.id)}>
      <Icone nome={t.icone} />
      <span>{t.nome}</span>
      {t.n > 0 && <span className="i-badge">{t.n}</span>}
    </button>
  )

  return (
    <>
      <nav {...h} ref={railEl} className="rail" aria-label="Menu">
        <div className="r-topo">
          <span className="logo" title={'Picking T3 · turno ' + turno}>
            DHL
          </span>
        </div>
        <div className="r-lista">
          <button type="button" className="r-btn r-busca" title="Ir para uma tela (Ctrl+K)" aria-label="Ir para uma tela (Ctrl+K)" onClick={abrirBusca}>
            <span className="ico">
              <Icone nome="busca" tam={22} />
            </span>
            <small>Ctrl K</small>
          </button>
          <div className="r-sep"></div>
          {grupos.map((g) => (
            <button
              key={g.id}
              type="button"
              className={cl('r-btn', { on: aberto ? aberto === g.id : grupoAtual === g.id })}
              aria-expanded={g.telas.length > 1 || g.id === 'painel' ? aberto === g.id : undefined}
              title={g.nome}
              onClick={(ev) => clicarGrupo(g, ev)}
            >
              <span className="ico">
                <Icone nome={g.icone} tam={26} />
              </span>
              <small>{g.curto || g.nome}</small>
              {somaGrupo(g) > 0 && <span className="badge">{somaGrupo(g)}</span>}
            </button>
          ))}
        </div>
        <div className="r-baixo">
          {extras.map((x) => (
            <button key={x.id} type="button" className={cl('r-btn', { on: x.on })} title={x.nome} onClick={() => acao(x)}>
              <span className="ico">
                <Icone nome={x.icone} tam={19} />
              </span>
              <small>{x.curto}</small>
            </button>
          ))}
          <div className="r-sep"></div>
          <div className="r-vivo" title={(aoVivo ? 'Ao vivo' : 'Conectando…') + (ultimaMudanca ? ' · última mudança ' + ultimaMudanca : '')}>
            <span className={cl('dot', { live: aoVivo })}></span>
            <small>{aoVivo ? 'Ao vivo' : 'Conect.'}</small>
          </div>
          <span className="avatar" title="Servidor local">
            L
          </span>
        </div>
      </nav>

      {grupoAberto && <div {...h} className="veu-painel" onClick={() => setAberto('')}></div>}
      {grupoAberto && (
        <aside {...h} className="painel" style={{ top: topoPainel + 'px' }} aria-label={'Telas de ' + grupoAberto.nome}>
          <div className="p-head">{grupoAberto.nome}</div>
          {grupoAberto.telas.map((t) => itemTela(t, t.id, false))}
          {grupoAberto.id === 'painel' && (
            <>
              <div className="p-head p-fav">Favoritos</div>
              {favs.map((t) => itemTela(t, 'f-' + t.id, true))}
              {!favs.length && <p className="p-vazio">Clique na ☆ de uma tela (em qualquer grupo) pra ela aparecer aqui.</p>}
            </>
          )}
        </aside>
      )}

      {mais && <div {...h} className="veu-cel" onClick={() => setMais(false)}></div>}
      {mais && (
        <aside {...h} className="gaveta" aria-label="Menu">
          <div className="g-topo">
            <span className="logo">DHL</span>
            <div className="g-marca">
              <b>Picking T3</b>
              <small>{turno}</small>
            </div>
            <button type="button" className="g-fechar" aria-label="Fechar menu" onClick={() => setMais(false)}>
              <Icone nome="fechar" />
            </button>
          </div>
          <nav className="g-nav">
            {grupos.map((g) => (
              <Fragment key={'g-' + g.id}>
                <div className="g-sec">{g.nome}</div>
                {g.telas.map((t) => gItem(t, 'g-' + t.id))}
                {g.id === 'painel' && favs.length > 0 && (
                  <>
                    <div className="g-sec">Favoritos</div>
                    {favs.map((t) => gItem(t, 'gf-' + t.id))}
                  </>
                )}
              </Fragment>
            ))}
          </nav>
          <div className="g-baixo">
            {extras.map((x) => (
              <button key={'gx-' + x.id} type="button" className={cl('g-item', { on: x.on })} onClick={() => acao(x)}>
                <Icone nome={x.icone} />
                <span>{x.nome}</span>
              </button>
            ))}
            <div className="card g-status">
              <span className={cl('dot', { live: aoVivo })}></span>
              <div>
                <b>{aoVivo ? 'Ao vivo' : 'Conectando…'}</b>
                <small>Última mudança {ultimaMudanca}</small>
              </div>
            </div>
          </div>
        </aside>
      )}

      {busca && (
        <div {...h} className="k-veu" onClick={(e) => e.target === e.currentTarget && setBusca(false)}>
          <div className="k-caixa" role="dialog" aria-label="Ir para uma tela">
            <div className="k-campo">
              <Icone nome="busca" tam={18} />
              <input
                ref={campo}
                value={q}
                onChange={(e) => {
                  setQ(e.target.value)
                  setSel(0)
                }}
                type="text"
                placeholder="Nome da tela (ex.: pick, tote, ranking)"
                autoComplete="off"
                onKeyDown={teclaBusca}
              />
              <kbd>Esc</kbd>
            </div>
            <div className="k-lista">
              {achadas.map((t, i) => (
                <button key={'k-' + t.id} type="button" className={cl('k-item', { sel: i === sel, on: aba === t.id })} onMouseEnter={() => setSel(i)} onClick={() => ir(t.id)}>
                  <Icone nome={t.icone} />
                  <span>{t.nome}</span>
                  <small>{t.grupo.nome}</small>
                </button>
              ))}
              {!achadas.length && <p className="k-vazio">Nenhuma tela com esse nome.</p>}
            </div>
          </div>
        </div>
      )}
    </>
  )
}
