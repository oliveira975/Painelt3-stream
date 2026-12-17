// Site do turno, versão local: Ranking Top 10 + Análise + telas do Manhattan, lendo tudo da API local
// (FastAPI), que lê o banco (réplica do Manhattan) a cada minuto. Sem login, sem IA, sem WhatsApp,
// sem rádio e sem push. Em vez do Realtime do Supabase, relê /api/turno a cada 30 s.
import { useEffect, useMemo, useRef, useState } from 'react'
import Analysis from './components/Analysis.jsx'
import Produtividade from './components/Produtividade.jsx'
import VisaoGeral from './components/VisaoGeral.jsx'
import Caixas from './components/Caixas.jsx'
import ResourceBatch from './components/ResourceBatch.jsx'
import RastreioTote from './components/RastreioTote.jsx'
import AvisoCarrinho from './components/AvisoCarrinho.jsx'
import Batches from './components/Batches.jsx'
import WrReady from './components/WrReady.jsx'
import Notificacoes from './components/Notificacoes.jsx'
import AvisoBatch from './components/AvisoBatch.jsx'
import Enderecos from './components/Enderecos.jsx'
import BuscaContainer from './components/BuscaContainer.jsx'
import MultiB2B from './components/MultiB2B.jsx'
import PickCart from './components/PickCart.jsx'
import ByOrder from './components/ByOrder.jsx'
import EcomReady from './components/EcomReady.jsx'
import Prioridades from './components/Prioridades.jsx'
import Andares from './components/Andares.jsx'
import B2BAssigned from './components/B2BAssigned.jsx'
import Consolidacao from './components/Consolidacao.jsx'
import Icone from './components/Icone.jsx'
import Relogio from './components/Relogio.jsx'
import MenuNav from './components/MenuNav.jsx'
import { carregarPcts } from './lib/metaHora.js'
import { ESCALA, E, ESCALAS, trocarEscala, dentroDoTurno, turnoAtual, minutoBrt, AUTOMATICO, turnoDoRelogio } from './lib/escala.js'
import { metas } from './lib/t3.js'
import { producaoManh, top10Manh } from './lib/manhattan.js'
import { usarAlertas } from './lib/alertas.js'
import { useReativo } from './lib/reativo.js'
import { registrarWrNovas, drenarWrNovas, registrarCiclo } from './lib/batches.js'
import { cl } from './lib/escopo.js'
import './App.escopo.css'

const DIVS = ['FTW', 'APP/HDW', 'ECOM']
// Foto da fonte da produção da escala (T3: fonte_producao; T1: t1_fonte_producao; T2: t2_fonte_producao)
const FONTE_PRODUCAO = (ESCALA === 'T3' ? '' : E.pre) + 'fonte_producao'
const JANELA_DETALHES = new URLSearchParams(location.search).get('janela') === 'detalhes'
if (JANELA_DETALHES) document.title = 'Detalhes · janela'
const VAZIO = { turno: '', producao: {}, meta: {}, top10: {}, top10hora: {}, usersHora: {}, laborPlan: {}, laborAtualizado: null, laborHora: {}, tarefas: {}, tarefasAtualizado: null, manhattanHora: {}, meiaHora: {}, ultimoBip: {}, metaExtra: {}, ocultos: [], coletor: null }

// Sino: os avisos são calculados com o que o App tem (fontes lidas na hora)
const fontes = { current: {} }
const alertas = usarAlertas(() => fontes.current, { usaPopup: () => true, inerte: JANELA_DETALHES })

const ABAS = {
  inicio: 'Visão geral',
  ranking: 'Ranking Top 10',
  analise: 'Análise',
  notificacoes: 'Notificações',
  produtividade: 'Produtividade',
  caixas: 'Caixas',
  batch: 'Resource batch',
  wrready: 'WRPICK Ready',
  batches: 'Batchs',
  consolidacao: 'Consolidação',
  rastreio: 'Rastreio de tote',
  b2bassigned: 'B2B Assigned',
  enderecos: 'Endereços',
  buscacont: 'Container',
  pickcart: 'Pick cart',
  andares: 'Pickers por andar',
  multinivel: 'Multinível',
  byorder: 'BY ORDER',
  persona: 'Persona',
  liberadas: 'Liberadas E-com',
  prioridades: 'Prioridades',
}
const GRUPOS_MENU = [
  { id: 'painel', nome: 'Painel', icone: 'home', abas: ['notificacoes', 'inicio'] },
  { id: 'analise', nome: 'Análise', icone: 'grafico', abas: ['ranking', 'analise', 'produtividade', 'andares', 'prioridades'] },
  { id: 'ferramentas', nome: 'Ferramentas', curto: 'Ferram.', icone: 'ferramenta', abas: ['buscacont', 'multinivel', 'enderecos', 'caixas'] },
  { id: 'monitor', nome: 'Monitoramento', curto: 'Monitor', icone: 'olho', abas: ['liberadas', 'pickcart', 'byorder', 'persona', 'b2bassigned'] },
  { id: 'putwall', nome: 'Putwall', icone: 'putwall', abas: ['batch', 'batches', 'consolidacao', 'wrready', 'rastreio'] },
]
const DESC_ABA = {
  notificacoes: 'Todos os avisos do turno',
  inicio: 'Produção x meta e disponível por divisão',
  ranking: 'Os 10 que mais bipam por divisão',
  analise: 'Hora a hora, sem tela e projeção',
  produtividade: 'Cartaz de produtividade do turno',
  buscacont: 'Buscar container, oLPN e tote',
  multinivel: 'Carrinhos com coleta em mais de um andar',
  enderecos: 'Atividade e ocorrências por endereço',
  caixas: 'Estoque de caixas por andar',
  prioridades: 'Lista de prioridades por andar e status',
  liberadas: 'Tarefas do E-commerce liberadas por andar e hora',
  pickcart: 'Carrinhos em progresso e parados',
  andares: 'Quem está coletando em cada andar, por divisão',
  byorder: 'Tarefas BY ORDER para montar',
  persona: 'Tarefas Persona para montar',
  b2bassigned: 'Tarefas B2B atribuídas (Assigned)',
  batch: 'Tarefas com batch e tempo de cada uma',
  batches: 'Um card por batch, com WRPICK e totes',
  wrready: 'WRPICK em Ready: Ready → Held → Ready',
  rastreio: 'Do picking até o putwall',
}
const DESC_CONS = 'Batches: tarefas, totes, pick cart e FLW até a consolidação (PACK)'
const TIPOS_ABA = { batches: ['batch'], consolidacao: ['cons'], pickcart: ['cart', 'parado'], prioridades: ['prio'], liberadas: ['ecomlib'], caixas: ['caixa'], multinivel: ['multi'] }
const CURTO_ABA = {
  notificacoes: 'Avisos', inicio: 'Geral', ranking: 'Top 10', analise: 'Análise', produtividade: 'Produt.', caixas: 'Caixas', batch: 'R. batch', batches: 'Batchs',
  wrready: 'WR Ready', rastreio: 'Rastreio', b2bassigned: 'Assigned', enderecos: 'Endereço', prioridades: 'Priorid.', liberadas: 'Liberadas',
  buscacont: 'Container', pickcart: 'Pick cart', andares: 'Andares', multinivel: 'Multinív.', byorder: 'BY ORDER', persona: 'Persona',   }
const ICONE_ABA = {
  notificacoes: 'sino', inicio: 'home', ranking: 'trofeu', analise: 'grafico', caixas: 'caixa', batch: 'camadas', batches: 'blocos', wrready: 'relogio', rastreio: 'busca',   b2bassigned: 'pessoa', prioridades: 'estrela', liberadas: 'camadas', enderecos: 'busca', buscacont: 'etiqueta', pickcart: 'carrinho', andares: 'pessoas',
  multinivel: 'blocos', byorder: 'lista', persona: 'pessoa', produtividade: 'pessoas', }
const TEMAS = [
  { id: 'system', nome: 'Sistema', icone: 'sistema' },
  { id: 'light', nome: 'Claro', icone: 'sol' },
  { id: 'dark', nome: 'Escuro', icone: 'lua' },
  { id: 'moderno', nome: 'Moderno', icone: 'camadas' },
]
const NOMES_DIV = { FTW: 'Footwear (FTW)', 'APP/HDW': 'Apparel (APP/HDW)', ECOM: 'E-commerce (ECOM)' }
const ROT_PRIO = { ready: 'Ready', assigned: 'Assigned', prog: 'In Progress', feita: 'Completed', cancelada: 'Cancelada', nao: 'Não achada' }
const mqEscuro = matchMedia('(prefers-color-scheme: dark)')
const dadosDe = async (chave) => {
  const r = await fetch('/api/painel?chave=' + chave)
  return r.ok ? ((await r.json()) || {}).dados || null : null
}
// Turno em que a meta vale: durante o turno, o que está rodando; fora dele, o próximo (hoje, ou amanhã se o de hoje já passou)
function turnoDaMeta() {
  if (dentroDoTurno()) return turnoAtual()
  const agora = new Date()
  const depois = minutoBrt(agora) >= E.inicio * 60
  return new Date(agora.getTime() + (depois ? 86400000 : 0)).toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' })
}

function abaInicial() {
  let a = 'inicio'
  try {
    a = localStorage.getItem('painel-t3-aba') || 'inicio'
  } catch (e) {}
  const url = new URLSearchParams(location.search).get('aba')
  if (url) {
    a = url
    history.replaceState(null, '', '/')
  }
  return ABAS[a] ? a : 'inicio'
}

export default function App() {
  useReativo(alertas.lista, alertas.toasts, alertas.popups, metas)
  const [est, setEst] = useState(VAZIO)
  const [fotos, setFotos] = useState({})
  const [estoque, setEstoque] = useState({ meu: null, todos: [] })
  const [aoVivo, setAoVivo] = useState(false)
  const [erro, setErro] = useState('')
  const [ultimaMudanca, setUltimaMudanca] = useState('—')
  const [atualizando, setAtualizando] = useState(false)
  const [aba, setAba] = useState(abaInicial)
  const [tema, setTemaS0] = useState(() => {
    try {
      const t = localStorage.getItem('painel-t3-tema')
      return TEMAS.some((x) => x.id === t) ? t : 'system'
    } catch (e) {
      return 'system'
    }
  })
  const setTemaS = (t) => {
    setTemaS0(t)
    try {
      localStorage.setItem('painel-t3-tema', t)
    } catch (e) {}
  }
  const [, setTick] = useState(0)
  const [menuTema, setMenuTema] = useState(false)
  const [menuSino, setMenuSino] = useState(false)
  const [sinoTopo, setSinoTopo] = useState(0)
  const [config, setConfig] = useState(null)
  const [cartazAltura, setCartazAltura] = useState(800)
  const menuNav = useRef(null)
  const cartaz = useRef(null)
  const cartazPronto = useRef(false)
  const ultimoJson = useRef('')

  // ---------- Tema ----------
  const escuro = tema === 'dark' || (tema === 'system' && mqEscuro.matches)
  useEffect(() => {
    const raiz = document.documentElement
    if (tema === 'moderno') raiz.dataset.theme = 'moderno'
    else if (escuro) raiz.dataset.theme = 'dark'
    else delete raiz.dataset.theme
    raiz.classList.toggle('escuro', escuro)
  }, [tema, escuro])
  useEffect(() => {
    const f = () => setTick((x) => x + 1)
    mqEscuro.addEventListener('change', f)
    return () => mqEscuro.removeEventListener('change', f)
  }, [])
  const iconeTema = tema === 'system' ? 'sistema' : tema === 'moderno' ? 'camadas' : escuro ? 'lua' : 'sol'

  // ---------- Dados: /api/turno (o estado do turno) e as fotos do coletor ----------
  async function carregarTurno() {
    try {
      const r = await fetch('/api/turno?escala=' + ESCALA)
      const j = await r.json()
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      const { coletor, ...resto } = j
      const json = JSON.stringify(resto)
      if (json !== ultimoJson.current) {
        ultimoJson.current = json
        setUltimaMudanca(new Date().toLocaleTimeString('pt-BR'))
        for (const d of Object.keys(metas)) if (!(d in (j.meta || {}))) delete metas[d]
        for (const [d, v] of Object.entries(j.meta || {})) if (metas[d] !== v) metas[d] = v
      }
      setEst({ ...VAZIO, ...j })
      setAoVivo(true)
      setErro('')
    } catch (e) {
      setAoVivo(false)
      setErro('Servidor local sem resposta: ' + (e.message || e))
    }
  }
  async function carregarFotos() {
    const chaves = ['em_progresso', 'container_size', 'para_montar_held', 'extras_ecom', 'para_montar_byorder', 'para_montar_persona', FONTE_PRODUCAO, 'para_montar_alpar', 'para_montar', 'ecom_ready', 'pick_cart', 'resource_batch', 'consolidacao']
    const vals = await Promise.all(chaves.map((c) => dadosDe(c).catch(() => null)))
    const f = Object.fromEntries(chaves.map((c, i) => [c === FONTE_PRODUCAO ? 'fonte_producao' : c, vals[i]]))
    avisoLiberacaoEcom(f.ecom_ready)
    avisoConsolidacao(f.consolidacao)
    registrarWrNovas(f.resource_batch)
    registrarCiclo(f.resource_batch, f.para_montar_held)
    const novas = drenarWrNovas()
    if (novas.length) {
      const porBatch = {}
      for (const n of novas) (porBatch[n.batch] = porBatch[n.batch] || []).push(`${n.tarefa}${n.tipo ? ' (' + n.tipo + ')' : ''}${n.andar ? ' no ' + n.andar : ''}`)
      alertas.registrar({
        chave: 'wrnovas-' + novas.map((n) => n.batch + ':' + n.tarefa).sort().join(','),
        tipo: 'batch',
        titulo: `${novas.length} tarefa${novas.length === 1 ? '' : 's'} nova${novas.length === 1 ? '' : 's'} nos batches`,
        texto: Object.entries(porBatch)
          .map(([b, l]) => `Batch ${b}: ${l.join(', ')}`)
          .join(' · '),
      })
    }
    setFotos(f)
    await carregarEstoque()
  }
  async function carregarEstoque() {
    const r = await fetch('/api/estoque').catch(() => null)
    if (r && r.ok) setEstoque(await r.json())
  }
  function avisoLiberacaoEcom(d) {
    for (const l of (d && d.liberacoes) || []) {
      if (!l || !l.chave || Date.now() - Date.parse(l.em) > 30 * 60 * 1000 || alertas.lista.value.some((a) => a.chave === l.chave)) continue
      const n = (v) => Math.round(Number(v) || 0).toLocaleString('pt-BR')
      const hora = new Date(l.em).toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' })
      alertas.registrar({
        chave: l.chave,
        tipo: 'ecomlib',
        titulo: `E-commerce ${l.andar}: liberadas ${n(l.tarefas)} tarefas para montar`,
        texto: `${n(l.pecas)} peças (Regular e PP) caíram no ${l.andar} às ${hora}.` + (l.texto ? ' ' + l.texto : ''),
      })
    }
  }
  // Batch que ficou pronto para consolidação (tarefas concluídas e todos os totes no FLW): um aviso por batch
  function avisoConsolidacao(d) {
    for (const b of (d && d.batches) || []) {
      if (b.situacao !== 'pronta' || !b.pronta_em) continue
      const chave = 'cons-pronta-' + b.batch
      if (Date.now() - Date.parse(b.pronta_em + '-03:00') > 30 * 60 * 1000 || alertas.lista.value.some((a) => a.chave === chave)) continue
      alertas.registrar({
        chave,
        tipo: 'cons',
        titulo: `Batch ${b.batch} pronto para consolidação`,
        texto: `${b.totes} tote${b.totes === 1 ? '' : 's'} no FLW desde ${b.pronta_em.slice(11, 16)} · ${b.tarefas} tarefa${b.tarefas === 1 ? '' : 's'} concluída${b.tarefas === 1 ? '' : 's'}` + ((b.flws || []).length ? ` · ${b.flws.map((x) => (b.flws.length > 1 ? `${x.local} (${x.totes})` : x.local)).join(', ')}` : ''),
      })
    }
  }
  async function atualizarTudo(lerBanco = false) {
    if (atualizando) return
    setAtualizando(true)
    try {
      if (lerBanco) {
        await fetch('/api/painel/atualizar', { method: 'POST' }).catch(() => {})
        await new Promise((r) => setTimeout(r, 2500))
      }
      await Promise.all([carregarTurno(), carregarFotos().catch(() => {})])
    } finally {
      setAtualizando(false)
    }
  }
  const fn = useRef({})
  fn.current = { carregarTurno, carregarFotos, atualizarTudo }
  useEffect(() => {
    fn.current.carregarTurno()
    fn.current.carregarFotos().catch(() => {})
    carregarPcts(ESCALA)
    const visivel = () => document.visibilityState === 'visible'
    const tTurno = setInterval(() => visivel() && fn.current.carregarTurno(), 30 * 1000)
    const tFotos = setInterval(() => visivel() && fn.current.carregarFotos().catch(() => {}), 60 * 1000)
    const tPcts = setInterval(() => visivel() && carregarPcts(ESCALA), 5 * 60 * 1000)
    const aoVoltar = () => visivel() && fn.current.atualizarTudo()
    // Automático: virou o turno (06h08, 15h08, 22h08) -> recarrega no próximo, que começa zerado
    const tTroca = setInterval(() => AUTOMATICO && turnoDoRelogio() !== ESCALA && location.reload(), 20 * 1000)
    const recarregar = () => fn.current.carregarTurno()
    document.addEventListener('visibilitychange', aoVoltar)
    addEventListener('t3-recarregar', recarregar)
    return () => {
      clearInterval(tTurno)
      clearInterval(tFotos)
      clearInterval(tPcts)
      clearInterval(tTroca)
      document.removeEventListener('visibilitychange', aoVoltar)
      removeEventListener('t3-recarregar', recarregar)
      alertas.parar()
    }
  }, [])

  // ---------- Produção ----------
  const turno = est.turno
  const fonteProducao = fotos.fonte_producao
  const doDashboard = !!fonteProducao && fonteProducao.fonte === 'dashboard' && fonteProducao.data_turno === turno
  const extrasTurno = fotos.extras_ecom && fotos.extras_ecom.data_turno === turno ? fotos.extras_ecom : null
  const producao = useMemo(() => {
    function somarExtrasEcom(p) {
      const x = extrasTurno || {}
      const somar = [x.bulk && x.bulk.por_hora, x.persona && x.persona.por_hora_fora].filter(Boolean)
      if (somar.length && p.ECOM) {
        const e = { ...p.ECOM }
        for (const ph of somar) for (const [h, v] of Object.entries(ph)) e[h] = (Number(e[h]) || 0) + (Number(v) || 0)
        p.ECOM = e
      }
      return p
    }
    if (doDashboard) return Object.fromEntries(DIVS.map((d) => [d, { ...(est.producao[d] || {}) }]))
    return somarExtrasEcom(producaoManh(est.manhattanHora, DIVS))
  }, [est, doDashboard, extrasTurno])
  const top10M = useMemo(() => top10Manh(est.manhattanHora, DIVS), [est.manhattanHora])
  const ocultos = useMemo(() => {
    const o = {}
    for (const r of est.ocultos || []) (o[r.divisao] ||= new Set()).add(r.operador)
    return o
  }, [est.ocultos])
  const multiB2b = ((fotos.para_montar && fotos.para_montar.multinivel) || []).filter((m) => m.tipo === 'B2B')
  const metaByorder = Number((est.metaExtra || {}).BYORDER) || 0

  // ---------- Coletor (no lugar do aviso do Agente T3) ----------
  const col = est.coletor
  const coletorInfo = (() => {
    if (!col) return null
    const quando = col.ultimo_ciclo ? Date.parse(col.ultimo_ciclo) : 0
    const min = quando ? Math.floor((Date.now() - quando) / 60000) : null
    const erros = Object.keys(col.erros || {})
    if (min == null) return { ok: false, texto: 'Ainda não leu o banco', aviso: '' }
    const hora = new Date(quando).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' })
    if (min >= 2 * (col.intervalo_min || 1) + 1) return { ok: false, texto: `Parado desde ${hora}`, aviso: `O coletor do banco está parado há ${min} min (última leitura às ${hora}): as telas param de atualizar.` }
    if (erros.length) return { ok: false, texto: `Leu às ${hora} com erro em: ${erros.join(', ')}`, aviso: `O coletor leu o banco às ${hora}, mas deu erro em: ${erros.join(', ')}. Confira o log do servidor.` }
    return { ok: true, texto: `Leu o banco às ${hora} (${col.duracao_s ?? '—'} s)`, aviso: '' }
  })()
  const agenteAviso = coletorInfo ? coletorInfo.aviso : ''

  // ---------- Sino ----------
  fontes.current = {
    turno,
    tarefas: est.tarefas,
    byorder: fotos.para_montar_byorder || null,
    alpar: fotos.para_montar_alpar || null,
    held: fotos.para_montar_held || null,
    tarefasAtualizado: est.tarefasAtualizado,
    emProgresso: fotos.em_progresso || null,
    pickCart: fotos.pick_cart || null,
    resourceBatch: fotos.resource_batch || null,
    manhattanHora: est.manhattanHora,
    meiaHora: est.meiaHora,
    ultimoBip: est.ultimoBip,
    producao,
    metas: { ...metas },
    agenteAviso,
    parado: '',
    containerSize: fotos.container_size || null,
    estoque: estoque.meu,
  }
  useEffect(() => {
    if (!JANELA_DETALHES) alertas.avaliar()
  }, [est, fotos, estoque, agenteAviso])
  const avisosSistema = [erro && { tipo: 'bad', texto: erro }].filter(Boolean)
  const nAvisos = avisosSistema.length + alertas.naoLidos.value
  function abrirSino(ev) {
    if (ev && ev.currentTarget) setSinoTopo(Math.round(ev.currentTarget.getBoundingClientRect().bottom + 6))
    if (menuSino) alertas.marcarLidos()
    setMenuSino(!menuSino)
  }
  function fecharSino() {
    if (!menuSino) return
    setMenuSino(false)
    alertas.marcarLidos()
  }

  function avisoPrioridade(a) {
    const conta = {}
    for (const m of a.mudancas) conta[m.status] = (conta[m.status] || 0) + 1
    const resumo = Object.entries(conta)
      .map(([s, n]) => `${n} → ${ROT_PRIO[s] || s}`)
      .join(', ')
    const ex = a.mudancas
      .slice(0, 5)
      .map((m) => '…' + m.t.slice(-6) + (m.carrinho ? ' (' + m.carrinho + ')' : ''))
      .join(', ')
    alertas.registrar({
      chave: 'prio-' + a.andar + '-' + Date.now(),
      tipo: 'prio',
      titulo: `Prioridades ${a.andar}: ${resumo}`,
      texto: (a.restam ? `Faltam ${a.restam} no ${a.andar}. ` : `Todas as prioridades do ${a.andar} saíram. `) + ex + (a.mudancas.length > 5 ? ' e mais ' + (a.mudancas.length - 5) : ''),
    })
  }
  const avisoAcomp = (a) => alertas.registrar({ ...a, tipo: 'acomp' }, { toast: false })

  // ---------- Menu ----------
  function trocarAba(a) {
    setAba(a)
    if (TIPOS_ABA[a]) alertas.marcarTipos(TIPOS_ABA[a])
    scrollTo({ top: 0 })
    try {
      localStorage.setItem('painel-t3-aba', a)
    } catch (e) {}
  }
  const nAba = (a) => (a === 'notificacoes' ? nAvisos : alertas.lista.value.filter((x) => !x.lido && (TIPOS_ABA[a] || []).includes(x.tipo)).length)
  const vistas = Object.keys(ABAS)
  const grupos = GRUPOS_MENU
  const nas = new Set(grupos.flatMap((g) => g.abas))
  const soltas = vistas.filter((a) => !nas.has(a))
  const menuGrupos = grupos
    .map((g) => ({
      id: g.id,
      nome: g.nome,
      curto: g.curto,
      icone: g.icone,
      telas: (g.id === 'painel' ? [...g.abas, ...soltas] : g.abas)
        .filter((a) => vistas.includes(a))
        .map((a) => ({ id: a, nome: ABAS[a], curto: CURTO_ABA[a] || ABAS[a], icone: ICONE_ABA[a] || 'lista', desc: (a === 'consolidacao' ? DESC_CONS : DESC_ABA[a]) || '', n: nAba(a) })),
    }))
    .filter((g) => g.telas.length)
  const menuExtras = [{ id: 'meta', nome: 'Configurar meta', curto: 'Meta', icone: 'config' }]
  const turnoTexto = (() => {
    if (!turno) return '—'
    const [, m, d] = turno.split('-')
    return `${d}/${m} ${E.nome} ${E.rotulo}`
  })()

  // ---------- Configurar meta ----------
  async function abrirConfig() {
    const t = turnoDaMeta()
    const c = { turno: t, valores: { ...Object.fromEntries(DIVS.map((d) => [d, ''])), BYORDER: '' }, salvando: false, msg: '', erro: '' }
    setConfig(c)
    try {
      const r = await fetch(`/api/turno?escala=${ESCALA}&turno=${t}`)
      const j = await r.json()
      if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
      const v = { ...c.valores }
      for (const d of DIVS) if (j.meta && j.meta[d]) v[d] = j.meta[d]
      if (j.metaExtra && j.metaExtra.BYORDER) v.BYORDER = j.metaExtra.BYORDER
      setConfig((x) => (x && x.turno === t ? { ...x, valores: v } : x))
    } catch (e) {
      setConfig((x) => (x ? { ...x, erro: 'Não consegui ler a meta atual: ' + (e.message || e) } : x))
    }
  }
  async function salvarConfig(ev) {
    ev.preventDefault()
    const c = config
    setConfig({ ...c, salvando: true, erro: '', msg: '' })
    try {
      const meta = Object.fromEntries(DIVS.map((d) => [d, Math.max(0, Math.round(Number(c.valores[d]) || 0))]))
      meta.BYORDER = Math.max(0, Math.round(Number(c.valores.BYORDER) || 0))
      const resp = await fetch('/api/meta?escala=' + ESCALA, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ meta }) })
      const j = await resp.json().catch(() => ({}))
      if (!resp.ok) throw new Error(j.erro || 'erro ' + resp.status)
      setConfig((x) => x && { ...x, salvando: false, msg: '✔ Meta salva' })
      carregarTurno()
      setTimeout(() => setConfig((x) => (x && x.turno === c.turno ? null : x)), 900)
    } catch (e) {
      setConfig((x) => x && { ...x, salvando: false, erro: 'Não salvou: ' + (e.message || e) })
    }
  }
  const turnoMetaTexto = (() => {
    if (!config) return ''
    const [, m, d] = config.turno.split('-')
    return `${d}/${m} (${E.nome} ${E.rotulo})`
  })()

  // ---------- Cartaz do ranking (iframe) ----------
  function enviarCartaz() {
    if (!cartazPronto.current || !cartaz.current) return
    const visiveis = Object.fromEntries(DIVS.map((d) => [d, (top10M[d] || []).filter((r) => !(ocultos[d] && ocultos[d].has(r.user)))]))
    cartaz.current.contentWindow.postMessage({ cartaz: JSON.parse(JSON.stringify({ producao, top10: visiveis })) }, '*')
  }
  const enviarRef = useRef(enviarCartaz)
  enviarRef.current = enviarCartaz
  useEffect(() => {
    enviarCartaz()
  }, [producao, top10M, ocultos]) // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    function aoMensagem(e) {
      if (!cartaz.current || e.source !== cartaz.current.contentWindow || !e.data) return
      if (e.data.cartazPronto) {
        cartazPronto.current = true
        enviarRef.current()
      }
      if (e.data.cartazAltura) setCartazAltura(e.data.cartazAltura)
    }
    addEventListener('message', aoMensagem)
    return () => removeEventListener('message', aoMensagem)
  }, [])

  const dadosVisao = {
    divs: DIVS,
    hourly: producao,
    tarefas: est.tarefas,
    tarefasAtualizado: est.tarefasAtualizado,
    emProgresso: fotos.em_progresso || null,
    held: fotos.para_montar_held || null,
    byorder: fotos.para_montar_byorder || null,
    alpar: fotos.para_montar_alpar || null,
    multiB2b,
    persona: fotos.para_montar_persona || null,
    metaByorder,
    extras: extrasTurno,
    containerSize: fotos.container_size || null,
    laborHora: est.laborHora,
    meiaHora: est.meiaHora,
    escuro,
    aoVivo,
    ultimaMudanca,
    turnoTexto,
  }
  if (JANELA_DETALHES) return <VisaoGeral soDetalhes {...dadosVisao} />

  const titulo = ABAS[aba] || ''
  const seletorEscala = (
    <select className="escala-sel" value={AUTOMATICO ? 'AUTO' : ESCALA} aria-label="Turno mostrado" onChange={(ev) => trocarEscala(ev.target.value)}>
      <option value="AUTO">Automático ({ESCALA})</option>
      {Object.values(ESCALAS).map((x) => (
        <option key={x.id} value={x.id}>
          {x.nome} · {x.faixa}
        </option>
      ))}
    </select>
  )
  // Sub-abas dos turnos (regra do Dashboard): Automático segue o relógio e troca 8 min depois do fim
  const abasTurno = (
    <div className="turnos-abas" role="tablist" aria-label="Turno mostrado">
      <button type="button" role="tab" aria-selected={AUTOMATICO} className={cl({ on: AUTOMATICO })} title="Segue o turno do relógio; o que acabou fica na tela até 8 min depois do fim" onClick={() => trocarEscala('AUTO')}>
        Automático
      </button>
      {Object.values(ESCALAS).map((x) => (
        <button key={x.id} type="button" role="tab" aria-selected={!AUTOMATICO && ESCALA === x.id} className={cl({ on: !AUTOMATICO && ESCALA === x.id, atual: ESCALA === x.id })} onClick={() => trocarEscala(x.id)}>
          <b>{x.nome}</b> {x.faixa}
        </button>
      ))}
    </div>
  )
  const popup = alertas.popups.value[0]

  return (
    <div className="layout compacto">
      <MenuNav ref={menuNav} grupos={menuGrupos} aba={aba} extras={menuExtras} aoVivo={aoVivo} ultimaMudanca={ultimaMudanca} turno={turnoTexto} onIr={trocarAba} onAcao={(id) => id === 'meta' && abrirConfig()} />

      <div className="main">
        <header className="appbar so-cel">
          <button type="button" className="icon-btn" aria-label="Abrir menu" onClick={() => menuNav.current && menuNav.current.abrirMais()}>
            <Icone nome="menu" />
          </button>
          <span className="logo pequeno">DHL</span>
          <b className="appbar-tit">{titulo}</b>
          {seletorEscala}
          <button type="button" className="icon-btn" disabled={atualizando} aria-label="Atualizar" onClick={() => atualizarTudo(true)}>
            <Icone nome="atualizar" className={cl({ gira: atualizando })} />
          </button>
        </header>

        <header className="header">
          <nav className="migalhas" aria-label="Você está em">
            <span>Picking T3 · local</span>
            <Icone nome="seta" tam={16} />
            <b>{titulo}</b>
          </nav>
          <div className="header-dir">
            <span className="pill">
              <Icone nome="relogio" tam={16} />
              <Relogio />
            </span>
            <span className="pill" title={coletorInfo ? 'Coletor: ' + coletorInfo.texto : ''}>
              <span className={cl('dot', { live: aoVivo && (!coletorInfo || coletorInfo.ok) })}></span>
              {aoVivo ? 'Ao vivo' : 'Conectando…'}
            </span>
            <select className="pill" title="De quanto em quanto tempo o coletor lê o banco (vale para todos). Maior = menos peso no banco."
              value={(col && col.intervalo_min) || 1}
              onChange={async (ev) => {
                await fetch('/api/intervalo', { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ min: Number(ev.target.value) }) }).catch(() => {})
                atualizarTudo(false)
              }}>
              {[1, 5, 10].map((m) => <option key={m} value={m}>Banco a cada {m} min</option>)}
            </select>
            <button type="button" className="icon-btn borda" disabled={atualizando} title="Ler o banco de novo agora" onClick={() => atualizarTudo(true)}>
              <Icone nome="atualizar" tam={18} className={cl({ gira: atualizando })} />
            </button>
            <span className="tema-wrap">
              <button type="button" className="icon-btn borda" title={nAvisos ? nAvisos + ' aviso(s)' : 'Sem avisos'} aria-expanded={menuSino} onClick={abrirSino}>
                <Icone nome="sino" tam={18} />
                {nAvisos > 0 && <span className="badge">{nAvisos}</span>}
              </button>
              {menuSino && (
                <div className="sino-menu" role="dialog" aria-label="Avisos" style={{ '--sino-topo': sinoTopo + 'px' }}>
                  <div className="sino-topo">
                    <b>Avisos do turno</b>
                    <button
                      type="button"
                      className="link"
                      onClick={() => {
                        trocarAba('notificacoes')
                        fecharSino()
                      }}
                    >
                      Ver todas
                    </button>
                    {alertas.lista.value.length > 0 && (
                      <button type="button" className="link" onClick={() => alertas.limpar()}>
                        Limpar
                      </button>
                    )}
                  </div>
                  {avisosSistema.map((a, i) => (
                    <button
                      key={'s' + i}
                      type="button"
                      className={cl('sino-item sistema', a.tipo)}
                      onClick={() => {
                        scrollTo({ top: 0, behavior: 'smooth' })
                        fecharSino()
                      }}
                    >
                      <Icone nome="alerta" tam={16} />
                      <span>{a.texto}</span>
                    </button>
                  ))}
                  {alertas.lista.value.map((a) => (
                    <div key={a.id} className={cl('sino-item', a.tipo, { novo: !a.lido, encerrado: a.encerrado })}>
                      <span className="sino-hora">{a.hora}</span>
                      <span className="sino-corpo">
                        <b>{a.titulo}</b>
                        <span>{a.texto}</span>
                        {a.encerrado && <small>Normalizou às {a.encerrado}</small>}
                      </span>
                    </div>
                  ))}
                  {!avisosSistema.length && !alertas.lista.value.length && (
                    <p className="sino-vazio">
                      Nenhum aviso neste turno. Avisa quando: um andar fica sem tarefa para montar (B2B, B2C e PP); a tela vai acabar em menos de 30 min ou acabou; a projeção fica abaixo de 95% da
                      meta (a partir das 02h); uma hora fecha abaixo da meta ajustada; um picker abaixo do padrão está com pick cart há mais de 1 h ou está parado há 20 min; o coletor para; muda o
                      andar ou o carrinho com o batch mais antigo (Resource batch).
                    </p>
                  )}
                </div>
              )}
            </span>
            <span className="tema-wrap">
              <button type="button" className="icon-btn borda" title="Tema" onClick={() => setMenuTema(!menuTema)}>
                <Icone nome={iconeTema} tam={18} />
              </button>
              {menuTema && (
                <span className="tema-menu">
                  {TEMAS.map((t) => (
                    <button
                      key={t.id}
                      type="button"
                      className={cl({ on: tema === t.id })}
                      onClick={() => {
                        setTemaS(t.id)
                        setMenuTema(false)
                      }}
                    >
                      <Icone nome={t.icone} tam={18} />
                      {t.nome}
                    </button>
                  ))}
                </span>
              )}
            </span>
          </div>
        </header>

        <main className="conteudo">
          <h1 className="titulo">{titulo}</h1>
          {abasTurno}

          <div className="toasts" aria-live="polite">
            {alertas.toasts.value.map((a) => (
              <div key={a.id} className={cl('toast', a.tipo)}>
                <span className="sino-corpo">
                  <b>{a.titulo}</b>
                  <span>{a.texto}</span>
                </span>
                <button type="button" className="toast-x" aria-label="Fechar" onClick={() => alertas.fecharToast(a.id)}>
                  <Icone nome="fechar" tam={16} />
                </button>
              </div>
            ))}
          </div>

          {erro && (
            <div className="alerta bad" role="alert">
              <Icone nome="alerta" tam={18} />
              {erro}
            </div>
          )}
          {agenteAviso && (
            <div className="alerta warn" role="alert">
              <Icone nome="alerta" tam={18} />
              {agenteAviso}
            </div>
          )}

          {aba === 'inicio' && (
            <VisaoGeral {...dadosVisao} ultimoBip={est.ultimoBip} coletor={coletorInfo} verPrioridades abrePrioridades onIr={trocarAba} />
          )}
          {aba === 'caixas' && <Caixas containerSize={fotos.container_size || null} estoque={estoque} podeEditar onMudou={carregarEstoque} />}

          {/* escondido (não desmontado): o cartaz continua carregado e recebendo dados */}
          <section className="cartaz-wrap" style={aba === 'ranking' ? undefined : { display: 'none' }}>
            <iframe ref={cartaz} src="cartaz.html" title="Ranking Top 10 Picking" style={{ height: cartazAltura + 'px' }}></iframe>
          </section>

          {aba === 'analise' && (
            <Analysis
              divs={DIVS}
              turno={turno}
              hourly={producao}
              top10={top10M}
              meiaHora={est.meiaHora}
              emProgresso={fotos.em_progresso || null}
              extras={extrasTurno}
              byorder={fotos.para_montar_byorder || null}
              alpar={fotos.para_montar_alpar || null}
              multiB2b={multiB2b}
              laborHora={est.laborHora}
              tarefas={est.tarefas}
              tarefasAtualizado={est.tarefasAtualizado}
              containerSize={fotos.container_size || null}
            />
          )}

          <Produtividade style={aba === 'produtividade' ? undefined : { display: 'none' }} manhattanHora={est.manhattanHora} producao={producao} turno={turno} />

          {aba === 'batch' && <ResourceBatch />}
          {aba === 'batches' && <Batches />}
          {aba === 'consolidacao' && <Consolidacao />}
          {aba === 'wrready' && <WrReady />}
          {aba === 'notificacoes' && <Notificacoes lista={alertas.lista.value} sistema={avisosSistema} veFerramentas onMarcarLidos={() => alertas.marcarLidos()} onLimpar={() => alertas.limpar()} />}
          {aba === 'rastreio' && <RastreioTote />}
          {aba === 'b2bassigned' && <B2BAssigned />}
          {aba === 'enderecos' && <Enderecos />}
          {aba === 'buscacont' && <BuscaContainer />}
          {aba === 'pickcart' && <PickCart key="pickcart" />}
          {aba === 'andares' && <Andares ultimoBip={est.ultimoBip} />}
          {aba === 'multinivel' && (
            <>
              <PickCart key="multinivel" multinivel />
              <MultiB2B />
            </>
          )}
          {aba === 'liberadas' && <EcomReady key="liberadas" parte="liberadas" />}
          {aba === 'byorder' && <ByOrder key="byorder" />}
          {aba === 'persona' && <ByOrder key="persona" persona />}
          {/* Prioridades fica montado pra seguir verificando em outra aba */}
          <Prioridades
            style={aba === 'prioridades' ? undefined : { display: 'none' }}
            ultimoBip={est.ultimoBip}
            onAviso={avisoPrioridade}
            onAlerta={(a) => alertas.registrar({ ...a, tipo: 'prio' })}
          />
        </main>
      </div>

      {popup && (
        <div className="modal-fundo" role="alertdialog" aria-modal="true" aria-labelledby="popup-tit">
          <div className={cl('modal popup-aviso', popup.tipo)}>
            <h2 id="popup-tit">
              <Icone nome="alerta" tam={20} />
              {popup.titulo}
            </h2>
            <p className="modal-sub">{popup.texto}</p>
            <p className="modal-sub popup-hora">
              {popup.hora}
              {alertas.popups.value.length > 1 && ` · mais ${alertas.popups.value.length - 1} aviso(s) depois deste`}
            </p>
            <div className="modal-botoes">
              <button type="button" className="btn-pri" onClick={() => alertas.fecharPopup()}>
                Entendi
              </button>
            </div>
          </div>
        </div>
      )}

      {config && (
        <div className="modal-fundo" onClick={(e) => e.target === e.currentTarget && setConfig(null)}>
          <form className="modal" onSubmit={salvarConfig}>
            <h2>Meta do turno</h2>
            <p className="modal-sub">Turno de {turnoMetaTexto} — quantidade de peças de cada divisão.</p>
            {DIVS.map((d) => (
              <label key={d} className="campo">
                <span>{NOMES_DIV[d]}</span>
                <input
                  value={config.valores[d]}
                  onChange={(e) => setConfig({ ...config, valores: { ...config.valores, [d]: e.target.value } })}
                  type="number"
                  min="0"
                  step="1"
                  inputMode="numeric"
                  placeholder="0"
                />
              </label>
            ))}
            <label className="campo">
              <span>
                BY ORDER <small className="dim-meta">(controle, não soma no E-commerce)</small>
              </span>
              <input
                value={config.valores.BYORDER}
                onChange={(e) => setConfig({ ...config, valores: { ...config.valores, BYORDER: e.target.value } })}
                type="number"
                min="0"
                step="1"
                inputMode="numeric"
                placeholder="0"
              />
            </label>
            {config.erro && <p className="modal-erro">{config.erro}</p>}
            {config.msg && <p className="modal-ok">{config.msg}</p>}
            <div className="modal-botoes">
              <button type="button" className="btn-sec" onClick={() => setConfig(null)}>
                Cancelar
              </button>
              <button type="submit" className="btn-pri" disabled={config.salvando}>
                {config.salvando ? 'Salvando…' : 'Salvar'}
              </button>
            </div>
          </form>
        </div>
      )}
      <AvisoCarrinho pickCart={fotos.pick_cart || null} onAviso={avisoAcomp} />
      <AvisoBatch resourceBatch={fotos.resource_batch || null} pickCart={fotos.pick_cart || null} onAviso={avisoAcomp} />
    </div>
  )
}
