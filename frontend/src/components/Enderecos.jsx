// Aba "Endereços": busca de endereço no banco. Para cada endereço: o estoque (item, tamanho, Count,
// To Be Filled, To Be Picked, iLPN e condições) e o Activity Tracking desde o último reab (quem tirou
// ou pôs, quando, quanto). Botão pra registrar ocorrência de posição com o print do card.
import { useRef, useState } from 'react'
import { toBlob } from 'html-to-image'
import { pedirBusca } from '../lib/busca.js'
import { herda, cl } from '../lib/escopo.js'
import './Enderecos.escopo.css'

const ANDARES = ['MT', 'M1', 'M2', 'M3']
const CHAVE_ANDAR = 'v2_enderecos_andar'
const OBS = ['Posição vazia', 'Sem cabeceira', 'Peça errada na posição', 'Outros']
const agoraTexto = () => new Date().toLocaleString('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' })
const fmt = (n) => (n == null || isNaN(n) ? '—' : Math.round(Number(n)).toLocaleString('pt-BR'))
const txt = (v) => (v == null || v === '' ? '—' : String(v))
// O banco manda a hora em UTC sem fuso
function quandoDe(iso) {
  if (!iso) return '—'
  const d = new Date(/[zZ]|[+-]\d\d:?\d\d$/.test(iso) ? iso : iso + 'Z')
  if (isNaN(d)) return '—'
  const o = { timeZone: 'America/Sao_Paulo' }
  return d.toLocaleDateString('pt-BR', { ...o, day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('pt-BR', { ...o, hour: '2-digit', minute: '2-digit' })
}
function estoque(loc) {
  const linhas = []
  for (const it of loc.Items || [])
    for (const inv of it.Inventories || [])
      linhas.push({
        item: it.ItemId,
        desc: it.ItemDescription,
        tam: inv.SizeDescription,
        count: inv.OnHand,
        encher: Number(inv.ToBeFilled) || 0,
        alocado: Number(inv.Allocated) || 0,
        ilpn: inv.IlpnId,
        condicoes: [...(inv.InventoryConditionCodeList || []), ...(inv.IlpnConditionCodeList || [])].map((c) => [c.ConditionCodeId, c.Description].filter(Boolean).join(' ')),
      })
  return linhas
}
const totalCount = (loc) => estoque(loc).reduce((s, l) => s + (Number(l.count) || 0), 0)
function atividades(loc) {
  const at = loc.Atividades || {}
  const local = String(loc.DisplayLocation || '').trim().toUpperCase()
  const lista = at.lista || []
  return lista.map((a, i) => {
    const de = String(a.SourceLocationId || '').trim().toUpperCase() === local
    const para = String(a.TargetLocationId || '').trim().toUpperCase() === local
    let sentido = ''
    if (de && !para) sentido = 'saiu'
    else if (para && !de) sentido = at.reab && i === lista.length - 1 && !at.cortado ? 'reab' : 'entrou'
    return {
      quando: quandoDe(a.ActivityDateTime),
      sentido,
      tipo: [a.TransactionTypeId, a.TransactionId].filter(Boolean).join(' · '),
      usuario: String(a.UserId || '').split('@')[0],
      item: a.ItemId,
      qtd: a.Quantity,
      container: a.ContainerId,
      rota: `${txt(a.SourceLocationId)} → ${txt(a.TargetLocationId)}`,
    }
  })
}
async function gerarPrint(el) {
  const fundo = getComputedStyle(document.body).backgroundColor || '#fff'
  el.classList.add('capturando')
  try {
    return await toBlob(el, {
      pixelRatio: 1.5,
      backgroundColor: fundo,
      cacheBust: true,
      width: el.scrollWidth,
      filter: (n) => !(n.classList && n.classList.contains('nao-print')),
      style: { margin: '0' },
    })
  } finally {
    el.classList.remove('capturando')
  }
}

export default function Enderecos(props) {
  const [campo, setCampo] = useState('')
  const [andar, setAndarS] = useState(() => {
    try {
      const a = localStorage.getItem(CHAVE_ANDAR) || ''
      return ANDARES.includes(a) ? a : ''
    } catch {
      return ''
    }
  })
  const setAndar = (a) => {
    setAndarS(a)
    try {
      localStorage.setItem(CHAVE_ANDAR, a)
    } catch {}
  }
  const [buscando, setBuscando] = useState(false)
  const [erro, setErro] = useState('')
  const [resposta, setResposta] = useState(null)
  const [quando, setQuando] = useState('')
  const [lidoEm, setLidoEm] = useState('')
  const cards = useRef({})
  const [pickers, setPickers] = useState(null)
  const [responsavel, setResponsavel] = useState({ nome: '', naLista: true })
  const [oc, setOc] = useState(null)
  const mudaOc = (x) => setOc((o) => (o ? { ...o, ...(typeof x === 'function' ? x(o) : x) } : o))
  const [novoColab, setNovoColab] = useState(null)
  const mudaNovo = (x) => setNovoColab((n) => (n ? { ...n, ...x } : n))

  // "M3 101-01-a-1 102-01-b-2" -> M3-101-01-A-1, M3-102-01-B-2 (o andar no meio vale para os seguintes;
  // sem andar digitado, vale o andar escolhido nos botões)
  const previa = (() => {
    const l = []
    let pref = andar
    for (let a of campo.toUpperCase().split(/[\s,;]+/)) {
      a = a.trim()
      if (!a) continue
      if (ANDARES.includes(a)) {
        pref = a
        continue
      }
      if (pref && /^\d/.test(a)) a = pref + '-' + a
      if (!l.includes(a)) l.push(a)
    }
    return l
  })()

  async function buscar(ev) {
    ev.preventDefault()
    if (!previa.length || buscando) return
    setBuscando(true)
    setErro('')
    try {
      const r = await pedirBusca({ tipo: 'endereco', locais: previa.join(','), andar })
      setResposta(r.resposta)
      setQuando(r.quando)
      setLidoEm(agoraTexto())
    } catch (e) {
      setErro(e.message || String(e))
    } finally {
      setBuscando(false)
    }
  }
  const locais = (resposta && resposta.locais) || []
  const achou = new Set(locais.map((l) => String(l.DisplayLocation || '').trim().toUpperCase()))
  const naoAchados = ((resposta && resposta.busca) || []).filter((b) => !achou.has(String(b).toUpperCase()))

  async function carregarPickers() {
    if (pickers) return pickers
    const r = await fetch('/api/ocorr-pos/pickers')
    const j = await r.json().catch(() => ({}))
    if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
    setPickers(j.pickers || [])
    setResponsavel({ nome: j.responsavel || '', naLista: !!j.naLista })
    return j.pickers || []
  }
  async function abrirOcorrencia(loc) {
    const nome = loc.DisplayLocation
    setNovoColab(null)
    setOc({ loc: nome, picker: '', obs: [], outros: '', blob: null, url: '', gerando: true, salvando: false, erro: '', ok: '' })
    let erroP = ''
    try {
      await carregarPickers()
    } catch (e) {
      erroP = 'Não consegui ler a lista de pickers: ' + (e.message || e)
    }
    try {
      const blob = await gerarPrint(cards.current[nome])
      if (!blob) throw new Error('imagem vazia')
      mudaOc({ blob, url: URL.createObjectURL(blob), erro: erroP, gerando: false })
    } catch (e) {
      mudaOc({ erro: (erroP ? erroP + ' · ' : '') + 'Não consegui gerar o print: ' + (e.message || e), gerando: false })
    }
  }
  function fecharOcorrencia() {
    if (oc && oc.url) URL.revokeObjectURL(oc.url)
    setOc(null)
  }
  function trocarPrint(ev) {
    const f = ev.target.files && ev.target.files[0]
    if (!f || !oc) return
    if (oc.url) URL.revokeObjectURL(oc.url)
    mudaOc({ blob: f, url: URL.createObjectURL(f) })
  }
  const pickerValido = !!(oc && pickers && pickers.some((p) => p.name === oc.picker))
  let sugestoes = []
  if (oc && pickers) {
    const t = oc.picker.trim().toLowerCase()
    if (t && !pickers.some((p) => p.name === oc.picker))
      sugestoes = pickers
        .filter((p) => (p.login || '').toLowerCase().includes(t) || p.name.toLowerCase().includes(t))
        .sort((a, b) => Number(!(a.login || '').toLowerCase().startsWith(t)) - Number(!(b.login || '').toLowerCase().startsWith(t)))
        .slice(0, 8)
  }
  function abrirNovoColab() {
    const t = (oc && oc.picker.trim()) || ''
    const ehLogin = /^[\w.-]+$/.test(t) && (t.includes('.') || t === t.toLowerCase())
    setNovoColab({ name: ehLogin ? '' : t.toUpperCase(), login: ehLogin ? t.toLowerCase() : '', salvando: false, erro: '' })
  }
  async function salvarNovoColab() {
    const n = novoColab
    if (!n || n.salvando) return
    if (n.name.trim().length < 3) return mudaNovo({ erro: 'Digite o nome completo.' })
    mudaNovo({ erro: '', salvando: true })
    try {
      const r = await fetch('/api/ocorr-pos/pickers', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ name: n.name, login: n.login }) })
      const j = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      const p = j.picker
      setPickers((l) => (!l.some((x) => x.name === p.name) ? [...l, p].sort((a, b) => a.name.localeCompare(b.name)) : l.map((x) => (x.name === p.name ? { ...x, login: x.login || p.login } : x))))
      mudaOc({ picker: p.name })
      setNovoColab(null)
    } catch (e) {
      mudaNovo({ erro: 'Não cadastrou: ' + (e.message || e), salvando: false })
    }
  }
  async function salvarOcorrencia(ev) {
    ev.preventDefault()
    const o = oc
    if (!o || o.salvando) return
    if (!pickerValido) return mudaOc({ erro: 'Escolha o picker da lista.' })
    if (!o.obs.length) return mudaOc({ erro: 'Marque ao menos uma observação.' })
    if (o.obs.includes('Outros') && !o.outros.trim()) return mudaOc({ erro: 'Descreva a observação em “Outros”.' })
    if (!o.blob) return mudaOc({ erro: 'Falta o print.' })
    mudaOc({ erro: '', salvando: true })
    try {
      const fd = new FormData()
      fd.append('picker', o.picker)
      fd.append('address', o.loc)
      for (const x of o.obs) fd.append('obs', x)
      fd.append('obs_other', o.outros)
      const tipo = o.blob.type || 'image/png'
      fd.append('photo', new File([o.blob], 'endereco.' + (tipo.split('/')[1] || 'png'), { type: tipo }))
      const r = await fetch('/api/ocorr-pos', { method: 'POST', body: fd })
      const j = await r.json().catch(() => ({}))
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      mudaOc({ ok: `✔ Ocorrência registrada (responsável: ${j.coord})`, salvando: false })
      setTimeout(() => setOc((atual) => (atual && atual.loc === o.loc ? null : atual)), 1500)
    } catch (e) {
      mudaOc({ erro: 'Não salvou: ' + (e.message || e), salvando: false })
    }
  }

  return (
    <div {...herda(props)} className="end">
      <form className="card busca" onSubmit={buscar}>
        <div className="linha">
          <div className="seg" role="group" aria-label="Andar">
            <button type="button" className={cl({ on: !andar })} onClick={() => setAndar('')}>
              Sem andar
            </button>
            {ANDARES.map((a) => (
              <button key={a} type="button" className={cl({ on: andar === a })} onClick={() => setAndar(a)}>
                {a}
              </button>
            ))}
          </div>
          <span className="hint">Escolha o andar e digite só o resto (ex.: 101-01-A-1), ou digite completo (M3-101-01-A-1).</span>
        </div>
        <div className="linha">
          <input
            value={campo}
            onChange={(e) => setCampo(e.target.value)}
            className="campo"
            type="text"
            inputMode="text"
            autoCapitalize="characters"
            spellCheck="false"
            placeholder="Endereços separados por espaço ou vírgula (até 20)"
            aria-label="Endereços"
          />
          <button type="submit" className="btn-pri" disabled={buscando || !previa.length}>
            {buscando ? 'Buscando…' : 'Buscar'}
          </button>
        </div>
        {previa.length > 0 && (
          <p className="hint">
            Vai buscar: <span className="mono">{previa.join(', ')}</span>
          </p>
        )}
        {buscando && <p className="hint">Consultando o banco…</p>}
      </form>

      {erro && <p className="erro">⚠ {erro}</p>}

      {resposta && !buscando && (
        <>
          <p className="hint">Banco lido às {quando}</p>
          {!locais.length && (
            <div className="card">
              <b>Nada encontrado.</b>
              {resposta.faltou_andar ? (
                <span className="hint"> Faltou o andar: escolha o andar ou digite completo, ex.: M3-101-01-A-1.</span>
              ) : (
                <span className="hint"> Nenhum endereço com esse Display Location ({(resposta.busca || []).join(', ')}).</span>
              )}
            </div>
          )}
          {locais.length > 0 && naoAchados.length > 0 && (
            <p className="hint">
              Não encontrado: <span className="mono">{naoAchados.join(', ')}</span>
            </p>
          )}
          {locais.map((loc) => {
            const est = estoque(loc)
            const ats = atividades(loc)
            const at = loc.Atividades || null
            return (
              <div key={loc.DisplayLocation} ref={(el) => (cards.current[loc.DisplayLocation] = el)} className="card loc">
                <div className="loc-topo">
                  <b className="mono loc-nome">{loc.DisplayLocation}</b>
                  <span className="chip">{txt(loc.LocationTypeId)}</span>
                  <span className="hint">
                    {(loc.Items || []).length} ite{(loc.Items || []).length === 1 ? 'm' : 'ns'} · {fmt(totalCount(loc))} peças
                  </span>
                  <span className="hint lido">Banco · {lidoEm}</span>
                  <button type="button" className="btn-oc nao-print" onClick={() => abrirOcorrencia(loc)}>
                    ⚑ Registrar ocorrência
                  </button>
                </div>
                {!est.length ? (
                  <p className="hint">Endereço vazio.</p>
                ) : (
                  <div className="scroll-x">
                    <table className="tbl cartoes">
                      <thead>
                        <tr>
                          <th>Item</th>
                          <th>Descrição</th>
                          <th>Tam.</th>
                          <th className="n">Count</th>
                          <th className="n">To Be Filled</th>
                          <th className="n">To Be Picked</th>
                          <th>iLPN / condição</th>
                        </tr>
                      </thead>
                      <tbody>
                        {est.map((l, k) => (
                          <tr key={k}>
                            <td className="mono forte">{txt(l.item)}</td>
                            <td className="desc">{txt(l.desc)}</td>
                            <td className="dim">{txt(l.tam)}</td>
                            <td className="n forte">{fmt(l.count)}</td>
                            <td className={cl('n', { dim: !l.encher, encher: l.encher })}>{fmt(l.encher)}</td>
                            <td className={cl('n', { dim: !l.alocado, alocado: l.alocado })}>{fmt(l.alocado)}</td>
                            <td>
                              {l.ilpn && <span className="mono dim">{l.ilpn}</span>}
                              {l.condicoes.map((c) => (
                                <span key={c} className="cond">
                                  ⚠ {c}
                                </span>
                              ))}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}
                <div className="sub-tit">
                  {at && at.reab ? 'Atividades desde o último reab' : 'Últimas atividades'} <span className="hint">· Activity Tracking, 30 dias</span>
                </div>
                {at && at.erro ? (
                  <p className="erro">Não consegui ler o Activity Tracking: {at.erro}</p>
                ) : !ats.length ? (
                  <p className="hint">Nenhuma atividade nesse endereço nos últimos 30 dias.</p>
                ) : (
                  <>
                    {at && !at.reab && <p className="hint">Nenhum reab (entrada no endereço) nos últimos 30 dias: estas são só as mais recentes.</p>}
                    <div className="scroll-x">
                      <table className="tbl cartoes">
                        <thead>
                          <tr>
                            <th>Quando</th>
                            <th></th>
                            <th>Tipo / transação</th>
                            <th>Usuário</th>
                            <th>Item</th>
                            <th className="n">Qtd</th>
                            <th>Container</th>
                            <th>Origem → destino</th>
                          </tr>
                        </thead>
                        <tbody>
                          {ats.map((a, k) => (
                            <tr key={k}>
                              <td className="mono">{a.quando}</td>
                              <td>{a.sentido && <span className={cl('sentido', a.sentido)}>{a.sentido}</span>}</td>
                              <td>{txt(a.tipo)}</td>
                              <td>{txt(a.usuario)}</td>
                              <td className="mono">{txt(a.item)}</td>
                              <td className="n forte">{fmt(a.qtd)}</td>
                              <td className="mono dim">{txt(a.container)}</td>
                              <td className="mono dim">{a.rota}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    {at && at.cortado && <p className="hint">Mostrando as 200 mais recentes.</p>}
                  </>
                )}
              </div>
            )
          })}
        </>
      )}

      {oc && (
        <div className="modal-fundo" onClick={(e) => e.target === e.currentTarget && fecharOcorrencia()}>
          <form className="modal oc" onSubmit={salvarOcorrencia}>
            <h2>
              Ocorrência · <span className="mono">{oc.loc}</span>
            </h2>
            <p className="hint">
              Responsável: <b>{responsavel.nome || '…'}</b>
              {pickers && !responsavel.naLista && <span className="aviso-nome"> (esse nome não está igual na lista de coordenadores do formulário)</span>}
            </p>
            <label className="campo-oc">
              <span>
                Picker <small className="hint">(digite o login ou o nome)</small>
              </span>
              <input value={oc.picker} onChange={(e) => mudaOc({ picker: e.target.value })} type="text" autoComplete="off" spellCheck="false" placeholder="ex.: vinicius.pereira1" />
            </label>
            {sugestoes.length ? (
              <ul className="sugestoes">
                {sugestoes.map((p) => (
                  <li key={p.name}>
                    <button type="button" onClick={() => mudaOc({ picker: p.name })}>
                      <b>{p.name}</b> {p.login && <span className="mono hint">{p.login}</span>}
                    </button>
                  </li>
                ))}
              </ul>
            ) : (
              oc.picker && pickers && !pickerValido && !novoColab && <p className="hint">Nenhum picker com esse login ou nome.</p>
            )}
            {pickers && !pickerValido && !novoColab && (
              <button type="button" className="link-novo" onClick={abrirNovoColab}>
                + Cadastrar colaborador novo
              </button>
            )}
            {novoColab && (
              <div className="novo-colab">
                <b>Colaborador novo</b>
                <label className="campo-oc">
                  <span>Nome completo</span>
                  <input
                    value={novoColab.name}
                    onChange={(e) => mudaNovo({ name: e.target.value })}
                    type="text"
                    maxLength="120"
                    autoComplete="off"
                    placeholder="ex.: VINICIUS PEREIRA"
                    onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), salvarNovoColab())}
                  />
                </label>
                <label className="campo-oc">
                  <span>
                    Login do Manhattan <small className="hint">(opcional)</small>
                  </span>
                  <input
                    value={novoColab.login}
                    onChange={(e) => mudaNovo({ login: e.target.value })}
                    type="text"
                    maxLength="60"
                    autoComplete="off"
                    spellCheck="false"
                    placeholder="ex.: vinicius.pereira1"
                    onKeyDown={(e) => e.key === 'Enter' && (e.preventDefault(), salvarNovoColab())}
                  />
                </label>
                {novoColab.erro && <p className="erro">{novoColab.erro}</p>}
                <div className="botoes">
                  <button type="button" className="btn-sec" disabled={novoColab.salvando} onClick={() => setNovoColab(null)}>
                    Cancelar
                  </button>
                  <button type="button" className="btn-sec" disabled={novoColab.salvando} onClick={salvarNovoColab}>
                    {novoColab.salvando ? 'Cadastrando…' : 'Cadastrar e escolher'}
                  </button>
                </div>
              </div>
            )}
            <fieldset className="obs">
              <legend>Observação</legend>
              {OBS.map((o) => (
                <label key={o}>
                  <input
                    type="checkbox"
                    checked={oc.obs.includes(o)}
                    onChange={(e) => mudaOc((x) => ({ obs: e.target.checked ? [...x.obs, o] : x.obs.filter((y) => y !== o) }))}
                  />{' '}
                  {o}
                </label>
              ))}
              {oc.obs.includes('Outros') && <input value={oc.outros} onChange={(e) => mudaOc({ outros: e.target.value })} type="text" maxLength="300" placeholder="Descreva" />}
            </fieldset>
            <div className="print">
              <span>Print do endereço</span>
              {oc.gerando ? (
                <p className="hint">Gerando o print…</p>
              ) : (
                oc.url && (
                  <a href={oc.url} target="_blank" rel="noopener">
                    <img src={oc.url} alt="Print do endereço" />
                  </a>
                )
              )}
              <label className="trocar">
                Trocar por outra imagem <input type="file" accept="image/png,image/jpeg,image/webp" onChange={trocarPrint} />
              </label>
            </div>
            {oc.erro && <p className="erro">{oc.erro}</p>}
            {oc.ok && <p className="ok">{oc.ok}</p>}
            <div className="botoes">
              <button type="button" className="btn-sec" onClick={fecharOcorrencia}>
                Cancelar
              </button>
              <button type="submit" className="btn-pri" disabled={oc.salvando || oc.gerando}>
                {oc.salvando ? 'Salvando…' : 'Registrar'}
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
