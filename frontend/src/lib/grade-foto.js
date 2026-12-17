// Acha, no print do Power BI, onde estão os símbolos coloridos de cada célula
// (losango vermelho, triângulo laranja, círculo verde, círculo preto) e usa isso
// pra pôr os números lidos pela IA na coluna certa.
//
// Por quê: a IA lê os números certos e na ordem certa, mas erra a COLUNA quando a
// linha tem células vazias (empurra tudo pra esquerda). Toda célula preenchida tem
// um símbolo do lado do número, então a posição dos símbolos diz exatamente quais
// colunas de cada linha estão ocupadas.

// Cor de cada símbolo (o fundo amarelo #ffcc00 e o texto amarelo ficam de fora)
function corDoPixel(r, g, b) {
  if (r > 170 && g < 120 && b < 120 && r - g > 90) return 'losango'
  if (r > 180 && g >= 120 && g < 188 && b < 110 && r - b > 110) return 'triangulo'
  if (g > 120 && r < 140 && b < 140 && g - r > 30 && g - b > 30) return 'circulo'
  if (r < 70 && g < 70 && b < 70) return 'ponto'
  return null
}

// Manchas (componentes conectados) de cada cor. Devolve {simbolo, x, y, w, h}.
function manchas(img) {
  const { width: W, height: H, data } = img
  const tipo = new Uint8Array(W * H) // 0 = nada, 1..4 = cor
  const CORES = ['losango', 'triangulo', 'circulo', 'ponto']
  for (let i = 0, p = 0; i < W * H; i++, p += 4) {
    const c = corDoPixel(data[p], data[p + 1], data[p + 2])
    if (c) tipo[i] = CORES.indexOf(c) + 1
  }
  const visto = new Uint8Array(W * H)
  const out = []
  const pilha = []
  for (let i = 0; i < W * H; i++) {
    if (!tipo[i] || visto[i]) continue
    const t = tipo[i]
    let x0 = W, y0 = H, x1 = 0, y1 = 0, n = 0
    pilha.push(i)
    visto[i] = 1
    while (pilha.length) {
      const k = pilha.pop()
      const x = k % W, y = (k - x) / W
      n++
      if (x < x0) x0 = x
      if (x > x1) x1 = x
      if (y < y0) y0 = y
      if (y > y1) y1 = y
      if (n > 5000) continue // mancha enorme (fundo escuro): nem precisa terminar
      for (const v of [k - 1, k + 1, k - W, k + W]) {
        if (v < 0 || v >= W * H || visto[v] || tipo[v] !== t) continue
        if ((v === k - 1 && x === 0) || (v === k + 1 && x === W - 1)) continue
        visto[v] = 1
        pilha.push(v)
      }
    }
    out.push({ simbolo: CORES[t - 1], x: (x0 + x1) / 2, y: (y0 + y1) / 2, w: x1 - x0 + 1, h: y1 - y0 + 1, n })
  }
  return out
}

// Agrupa valores próximos (ordenados) em grupos; devolve os centros
function agrupar(vals, folga) {
  const s = [...vals].sort((a, b) => a - b)
  const grupos = []
  for (const v of s) {
    const g = grupos[grupos.length - 1]
    if (g && v - g.ult <= folga) {
      g.soma += v
      g.n++
      g.ult = v
    } else grupos.push({ soma: v, n: 1, ult: v })
  }
  return grupos.map((g) => g.soma / g.n)
}
const maisPerto = (centros, v) => centros.reduce((m, c, i) => (Math.abs(c - v) < Math.abs(centros[m] - v) ? i : m), 0)
const mediana = (a) => {
  const s = [...a].sort((x, y) => x - y)
  return s.length ? s[Math.floor(s.length / 2)] : 0
}

// Símbolos das células: manchas do tamanho de um símbolo, mais ou menos quadradas.
// O tamanho de referência é a mediana das manchas coloridas (os prints variam de zoom).
export function acharSimbolos(img) {
  const todas = manchas(img).filter((m) => m.w >= 6 && m.h >= 6 && m.w <= 40 && m.h <= 40)
  const coloridas = todas.filter((m) => m.simbolo !== 'ponto')
  if (!coloridas.length) return []
  const tam = mediana(coloridas.map((m) => Math.max(m.w, m.h)))
  return todas.filter((m) => {
    const lado = Math.max(m.w, m.h)
    if (lado < tam * 0.6 || lado > tam * 1.6 || m.w / m.h < 0.6 || m.w / m.h > 1.6) return false
    // círculo preto: do tamanho dos outros símbolos, redondo e cheio (um disco
    // preenche ~78% do quadrado); letras em negrito são menores ou vazadas
    if (m.simbolo === 'ponto')
      return lado >= tam * 0.85 && lado <= tam * 1.25 && m.w / m.h > 0.8 && m.w / m.h < 1.25 && m.n / (m.w * m.h) > 0.68
    return m.n / (m.w * m.h) > 0.3
  })
}

// Põe os números de cada linha (na ordem em que a IA leu) nas colunas ocupadas
// pelos símbolos daquela linha. Muda `lido` no lugar e devolve quantas linhas
// foram realinhadas; linhas que não deu pra conferir ficam como a IA leu.
//   lido: resposta da IA ({ horas, usuarios:[{user, celulas:[{hora,valor}], total}], faixas })
//   simbolos: acharSimbolos(...)
export function alinhar(lido, simbolos) {
  const horas = lido.horas.map((h) => String(h).replace(/\D/g, '').padStart(2, '0'))
  const N = horas.length
  const R = lido.usuarios.length
  if (!N || !R || simbolos.length < R) return { realinhadas: 0, ok: false }

  // Linhas: grupos de símbolos pela altura; a tabela são os R grupos de baixo
  // (em cima pode ter a legenda e o desenho do relatório)
  const tam = mediana(simbolos.map((s) => s.h))
  let linhasY = agrupar(simbolos.map((s) => s.y), tam * 0.6)
  if (linhasY.length < R) return { realinhadas: 0, ok: false }
  linhasY = linhasY.slice(linhasY.length - R)
  const naTabela = simbolos.filter((s) => s.y >= linhasY[0] - tam)

  // Colunas: grupos pela posição x. As colunas do Power BI não têm todas a mesma
  // largura, então: achou uma coluna por hora -> na ordem; faltou alguma (nenhum
  // símbolo nela) -> o buraco é onde a distância entre vizinhas é bem maior que a comum.
  const colX = agrupar(naTabela.map((s) => s.x), tam * 1.2)
  let rel = colX.map((_, i) => i)
  if (colX.length < N) {
    const difs = colX.slice(1).map((x, i) => x - colX[i])
    const passo = mediana(difs)
    if (!passo) return { realinhadas: 0, ok: false }
    rel = [0]
    difs.forEach((d) => rel.push(rel[rel.length - 1] + Math.max(1, Math.round(d / passo))))
  }
  const span = rel[rel.length - 1] + 1
  if (span > N) return { realinhadas: 0, ok: false }

  // Ocupação: linha -> [{ col relativa, simbolo }] da esquerda pra direita
  const ocup = Array.from({ length: R }, () => [])
  for (const s of naTabela) {
    const li = maisPerto(linhasY, s.y)
    if (Math.abs(linhasY[li] - s.y) > tam) continue
    ocup[li].push({ col: rel[maisPerto(colX, s.x)], simbolo: s.simbolo })
  }
  for (const o of ocup) o.sort((a, b) => a.col - b.col)

  // Se alguma coluna não tem nenhum símbolo nas pontas, o deslocamento (qual hora é
  // a coluna 0) fica em aberto: escolhe o que mais concorda com as horas da IA.
  let melhorDesl = 0
  let melhorNota = -1
  for (let d = 0; d + span <= N; d++) {
    let nota = 0
    lido.usuarios.forEach((u, i) => {
      const hs = new Set((u.celulas || []).map((c) => String(c.hora).replace(/\D/g, '').padStart(2, '0')))
      for (const o of ocup[i]) if (hs.has(horas[o.col + d])) nota++
    })
    if (nota > melhorNota) {
      melhorNota = nota
      melhorDesl = d
    }
  }

  const faixa = (v) => (lido.faixas || []).find((f) => (f.min == null || v >= f.min) && (f.max == null || v <= f.max))
  let realinhadas = 0
  const duvidas = []
  lido.usuarios.forEach((u, i) => {
    const nums = (u.celulas || []).filter((c) => c.valor != null)
    // a ordem em que a IA leu é a ordem das colunas no print
    nums.sort((a, b) => horas.indexOf(String(a.hora).replace(/\D/g, '').padStart(2, '0')) - horas.indexOf(String(b.hora).replace(/\D/g, '').padStart(2, '0')))
    const o = ocup[i]
    if (o.length !== nums.length) {
      duvidas.push(u.user)
      return
    }
    // cor do símbolo tem que bater com a faixa do número
    const corOk = nums.every((c, k) => {
      const f = faixa(c.valor)
      return !f || f.simbolo === o[k].simbolo
    })
    if (!corOk) duvidas.push(u.user)
    const novas = nums.map((c, k) => ({ hora: horas[o[k].col + melhorDesl], valor: c.valor }))
    if (novas.some((c, k) => c.hora !== String(nums[k].hora).replace(/\D/g, '').padStart(2, '0'))) realinhadas++
    u.celulas = novas
  })
  return { realinhadas, duvidas, ok: true }
}
