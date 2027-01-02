// Painel T3 web: o servidor monta o HTML; aqui só se relê o miolo das telas, se guardam as escolhas (turno, tema,
// filtros) e se chamam as ações (ler o banco agora, intervalo do coletor). Sem biblioteca e sem build.
;(function () {
  'use strict'

  // ---------- miolo que se atualiza sozinho: <div data-parcial="/parcial/x" data-cada="30">
  const params = () => new URLSearchParams(location.search)

  async function atualizar(el) {
    const u = new URL(el.dataset.parcial, location.origin)
    params().forEach((v, k) => u.searchParams.set(k, v))
    try {
      const r = await fetch(u, { headers: { 'X-Parcial': '1' }, cache: 'no-store' })
      const html = await r.text()
      // <details> abertos continuam abertos depois da troca
      const abertos = new Set([...el.querySelectorAll('details[open][data-id]')].map((d) => d.dataset.id))
      el.innerHTML = html
      el.querySelectorAll('details[data-id]').forEach((d) => {
        if (abertos.has(d.dataset.id)) d.open = true
      })
      el.classList.toggle('falhou', !r.ok)
      document.dispatchEvent(new Event('miolo'))
    } catch (e) {
      el.classList.add('falhou')
    }
  }

  const parciais = () => [...document.querySelectorAll('[data-parcial]')]
  const atualizarTudo = () => parciais().forEach(atualizar)

  for (const el of parciais()) {
    if (el.dataset.cada === '0') continue // só relê quando muda um filtro
    const cada = (Number(el.dataset.cada) || 30) * 1000
    setInterval(() => {
      if (!document.hidden) atualizar(el)
    }, cada)
  }
  // Voltou para a aba depois de um tempo: atualiza na hora
  let escondidoEm = 0
  document.addEventListener('visibilitychange', () => {
    if (document.hidden) escondidoEm = Date.now()
    else if (Date.now() - escondidoEm > 20000) parciais().filter((el) => el.dataset.cada !== '0').forEach(atualizar)
  })

  // ---------- aviso rápido
  const toastEl = document.querySelector('[data-toast]')
  let toastT = 0
  function toast(txt, ruim) {
    if (!toastEl) return
    toastEl.textContent = txt
    toastEl.className = 'toast visivel' + (ruim ? ' ruim' : '')
    clearTimeout(toastT)
    toastT = setTimeout(() => (toastEl.className = 'toast'), 4500)
  }

  // ---------- filtros da tela (andar, situação, busca): vão para o endereço e relêem o miolo na hora
  for (const form of document.querySelectorAll('[data-filtros]')) {
    const alvo = document.getElementById(form.dataset.alvo)
    let t = 0
    const aplicar = () => {
      const p = new URLSearchParams()
      new FormData(form).forEach((v, k) => {
        if (String(v).trim() && v !== 'Todos') p.set(k, String(v).trim())
      })
      if (params().get('janela')) p.set('janela', '1')
      const url = location.pathname + (p.toString() ? '?' + p : '')
      if (recarregar) return location.assign(url)
      history.replaceState(null, '', url)
      if (alvo) atualizar(alvo)
    }
    let recarregar = false
    form.addEventListener('change', (e) => {
      recarregar = !!e.target.closest('[data-recarrega]')
      aplicar()
      recarregar = false
    })
    form.addEventListener('input', (e) => {
      if (e.target.type !== 'search') return
      clearTimeout(t)
      t = setTimeout(aplicar, 350)
    })
  }

  // ---------- exportar a tabela em CSV (Excel em português: ponto e vírgula, com BOM)
  document.addEventListener('click', (e) => {
    const b = e.target.closest('[data-csv]')
    if (b) {
      const t = b.closest('.bloco-tabela').querySelector('table')
      const cel = (c) => '"' + c.textContent.trim().replace(/\s+/g, ' ').replace(/"/g, '""') + '"'
      const linhas = [...t.rows].map((r) => [...r.cells].map(cel).join(';'))
      const blob = new Blob(['\ufeff' + linhas.join('\r\n')], { type: 'text/csv;charset=utf-8' })
      const a = document.createElement('a')
      const agora = new Date()
      const dois = (n) => String(n).padStart(2, '0')
      a.href = URL.createObjectURL(blob)
      a.download = `${b.dataset.csv}_${agora.getFullYear()}-${dois(agora.getMonth() + 1)}-${dois(agora.getDate())}_${dois(agora.getHours())}-${dois(agora.getMinutes())}.csv`
      a.click()
      setTimeout(() => URL.revokeObjectURL(a.href), 1000)
      return
    }
    const c = e.target.closest('[data-copiar]')
    if (c) {
      const txt = c.parentElement.querySelector('code').textContent
      navigator.clipboard.writeText(txt).then(() => toast('Copiado.'), () => toast('Não consegui copiar.', true))
    }
  })

  // ---------- formulários que salvam: trava o botão até a resposta
  document.addEventListener('submit', (e) => {
    const f = e.target
    if (!f.matches('[data-envia]')) return
    setTimeout(() => f.querySelectorAll('button').forEach((b) => (b.disabled = true)), 0)
  })

  // ---------- cartaz do Ranking: recarrega sozinho
  for (const fr of document.querySelectorAll('iframe[data-recarrega]'))
    setInterval(() => {
      if (!document.hidden) fr.contentWindow.location.reload()
    }, Number(fr.dataset.recarrega) * 1000)

  // ---------- turno escolhido (cookie, vale para todas as telas)
  for (const turno of document.querySelectorAll('[data-turno]'))
    turno.addEventListener('change', () => {
      document.cookie = document.body.dataset.cookieTurno + '=' + encodeURIComponent(turno.value) + '; path=/; max-age=' + 3600 * 24 * 365 + '; samesite=lax'
      location.reload()
    })

  // ---------- intervalo do coletor (vale para todos)
  const intervalo = document.querySelector('[data-intervalo]')
  if (intervalo)
    intervalo.addEventListener('change', async () => {
      const r = await fetch('/acoes/intervalo', { method: 'POST', body: new URLSearchParams({ minutos: intervalo.value }) })
      toast(r.ok ? `O coletor vai ler o banco a cada ${intervalo.value} min.` : 'Não consegui trocar o intervalo.', !r.ok)
    })

  // ---------- ler o banco agora
  const ler = document.querySelector('[data-ler-agora]')
  if (ler)
    ler.addEventListener('click', async () => {
      if (ler.disabled) return
      ler.disabled = true
      ler.classList.add('lendo')
      const txt = ler.querySelector('.botao-txt')
      const antes = txt.textContent
      txt.textContent = 'Lendo o banco…'
      try {
        const r = await fetch('/acoes/ler-agora', { method: 'POST' })
        const j = await r.json()
        const erros = Object.entries(j.erros || {})
        toast(erros.length ? 'Leitura com erro: ' + erros.map(([k, v]) => `${k}: ${v}`).join('; ').slice(0, 300) : 'Banco lido agora.', erros.length > 0)
        atualizarTudo()
      } catch (e) {
        toast('Não consegui ler o banco agora.', true)
      } finally {
        ler.disabled = false
        ler.classList.remove('lendo')
        txt.textContent = antes
      }
    })

  // ---------- tema claro/escuro (sem escolha: segue o Windows/celular)
  const temaBotao = document.querySelector('[data-tema-botao]')
  if (temaBotao)
    temaBotao.addEventListener('click', () => {
      const html = document.documentElement
      const escuroAgora = html.dataset.tema ? html.dataset.tema === 'escuro' : matchMedia('(prefers-color-scheme: dark)').matches
      html.dataset.tema = escuroAgora ? 'claro' : 'escuro'
      localStorage.setItem('painel_tema', html.dataset.tema)
    })

  // ---------- menu no celular e no tablet
  const abre = document.querySelector('[data-abre-menu]')
  const menu = (aberto) => {
    document.body.classList.toggle('menu-aberto', aberto)
    if (abre) abre.setAttribute('aria-expanded', aberto)
  }
  if (abre) abre.addEventListener('click', () => menu(!document.body.classList.contains('menu-aberto')))
  const veu = document.querySelector('[data-fecha-menu]')
  if (veu) veu.addEventListener('click', () => menu(false))
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') menu(false)
  })

  // ---------- relógio do topo (horário de Brasília)
  const relogio = document.querySelector('[data-relogio]')
  if (relogio) {
    const fmt = new Intl.DateTimeFormat('pt-BR', { timeZone: 'America/Sao_Paulo', day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })
    setInterval(() => (relogio.textContent = fmt.format(new Date()).replace(',', '')), 15000)
  }
})()

// Menu lateral: recolher (só os ícones) ou expandir; fica guardado no navegador
document.addEventListener('click', (e) => {
  if (!e.target.closest('[data-recolher-menu]')) return
  const recolhido = document.documentElement.dataset.menu !== 'recolhido'
  if (recolhido) document.documentElement.dataset.menu = 'recolhido'
  else delete document.documentElement.dataset.menu
  localStorage.setItem('painel_menu', recolhido ? 'recolhido' : 'aberto')
})

// Janela à parte (botão "Abrir em janela"): a mesma tela com ?janela=1, sem menu nem filtros, com 1/4 da tela no canto
// de cima à direita. O conteúdo se ajusta sozinho ao tamanho da janela; Ctrl + / Ctrl − / Ctrl 0 e Ctrl + roda mudam só
// o zoom dela (o do navegador vale para o site inteiro). Zoom guardado por tela neste navegador.
;(function () {
  const abrir = document.querySelector('[data-abrir-janela]')
  if (abrir)
    abrir.addEventListener('click', () => {
      const p = new URLSearchParams(location.search)
      for (const k of ['msg', 'tom', 'rodar']) p.delete(k)
      p.set('janela', '1')
      const w = Math.round(screen.availWidth / 2)
      const h = Math.round(screen.availHeight / 2)
      const x = (screen.availLeft || 0) + screen.availWidth - w
      // uma janela por tela e divisão: dá para deixar Apparel e Footwear abertos juntos
      const nome = 'painel' + (location.pathname + '_' + (p.get('div') || '')).replace(/\W/g, '_')
      const j = window.open(location.pathname + '?' + p, nome, `popup,width=${w},height=${h},left=${x},top=${screen.availTop || 0}`)
      if (j) j.focus()
    })

  const raiz = document.documentElement
  if (!raiz.dataset.janela) return
  const el = document.querySelector('.principal')
  const CHAVE = 'painel_janela_zoom_' + location.pathname
  const MINIMO = 0.5 // menor que isso não dá para ler: aí a janela rola
  let fator = Number(localStorage.getItem(CHAVE)) || 1

  function ajustar() {
    raiz.style.overflow = 'hidden' // mede sem a barra de rolagem
    const cabe = (z) => {
      el.style.zoom = z
      return raiz.scrollHeight <= innerHeight + 1 && raiz.scrollWidth <= innerWidth + 1 &&
        ![...el.querySelectorAll('.prodx')].some((c) => c.scrollWidth > c.clientWidth + 1)
    }
    let lo = MINIMO
    let hi = 1.6
    if (cabe(hi)) lo = hi
    else
      for (let i = 0; i < 9; i++) {
        const m = (lo + hi) / 2
        if (cabe(m)) lo = m
        else hi = m
      }
    const coube = cabe(lo)
    el.style.zoom = lo * fator
    raiz.style.overflow = coube && fator <= 1.001 ? 'hidden' : 'auto'
  }
  const depois = () => requestAnimationFrame(ajustar)
  function mudarZoom(novo) {
    fator = Math.max(0.5, Math.min(2.5, Math.round(novo * 100) / 100))
    localStorage.setItem(CHAVE, String(fator))
    ajustar()
  }
  addEventListener('resize', depois)
  addEventListener('load', depois)
  document.addEventListener('miolo', depois)
  document.addEventListener('toggle', depois, true) // abriu ou fechou um <details>
  addEventListener('wheel', (e) => {
    if (!e.ctrlKey) return
    e.preventDefault()
    mudarZoom(e.deltaY < 0 ? fator * 1.1 : fator / 1.1)
  }, { passive: false })

  // Setas: passam de divisão em divisão, nas telas que têm esse filtro
  const divisoes = [...document.querySelectorAll('[data-filtros] input[name="div"]')]
  function passo(n) {
    if (!divisoes.length) return
    const i = divisoes.findIndex((r) => r.checked)
    const r = divisoes[(i + n + divisoes.length) % divisoes.length]
    r.checked = true
    r.dispatchEvent(new Event('change', { bubbles: true }))
  }
  for (const b of document.querySelectorAll('[data-passo]')) {
    b.hidden = !divisoes.length
    b.addEventListener('click', () => passo(Number(b.dataset.passo)))
  }
  document.querySelector('[data-tela-cheia]').addEventListener('click', () => {
    if (document.fullscreenElement) document.exitFullscreen()
    else raiz.requestFullscreen().catch(() => {})
  })
  document.addEventListener('keydown', (e) => {
    if (e.ctrlKey || e.metaKey) {
      if (e.key === '+' || e.key === '=') mudarZoom(fator * 1.1)
      else if (e.key === '-' || e.key === '_') mudarZoom(fator / 1.1)
      else if (e.key === '0') mudarZoom(1)
      else return
      e.preventDefault()
    } else if (!e.target.closest('input, select, textarea')) {
      if (e.key === 'ArrowLeft') passo(-1)
      if (e.key === 'ArrowRight') passo(1)
    }
  })
  depois()
})()
