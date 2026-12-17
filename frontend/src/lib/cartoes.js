// Celular: as tabelas com class="cartoes" viram um cartão por linha (CSS em style.css).
// Aqui cada célula ganha data-label com o nome da coluna (o texto do <th> do <thead>),
// que o CSS mostra em cima do valor. Roda sozinho quando as tabelas mudam.

function rotular(tabela) {
  const cab = tabela.tHead && tabela.tHead.rows[tabela.tHead.rows.length - 1]
  if (!cab) return
  // nome de cada coluna (conta o colspan do cabeçalho)
  const nomes = []
  for (const th of cab.cells) {
    const n = th.textContent.trim().replace(/\s+/g, ' ')
    for (let i = 0; i < (th.colSpan || 1); i++) nomes.push(n)
  }
  for (const corpo of [...tabela.tBodies, tabela.tFoot].filter(Boolean)) {
    for (const tr of corpo.rows) {
      let col = 0
      for (const cel of tr.cells) {
        const n = cel.colSpan > 1 ? '' : nomes[col] || ''
        if (cel.getAttribute('data-label') !== n) cel.setAttribute('data-label', n)
        col += cel.colSpan || 1
      }
    }
  }
}

let agendado = false
function rotularTudo() {
  agendado = false
  document.querySelectorAll('table.cartoes').forEach(rotular)
}

export function iniciarCartoes() {
  // só mudanças de conteúdo (não atributos): o data-label não dispara de novo
  new MutationObserver(() => {
    if (!agendado) {
      agendado = true
      requestAnimationFrame(rotularTudo)
    }
  }).observe(document.body, { childList: true, subtree: true, characterData: true })
  rotularTudo()
}
