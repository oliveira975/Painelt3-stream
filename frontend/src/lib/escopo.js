// Atributos de escopo do CSS (data-v-*) que o componente pai passou: vão na tag de fora do filho,
// como no Vue (o estilo do pai alcança a raiz do filho).
export function herda(props) {
  const r = {}
  for (const k in props) if (k.startsWith('data-v-')) r[k] = ''
  return r
}

// Classes como no :class do Vue: cl('a', { b: true, c: false }, ['d', x && 'e']) → "a b d e"
export function cl(...partes) {
  const r = []
  const pôr = (p) => {
    if (!p) return
    if (typeof p === 'string') r.push(p)
    else if (Array.isArray(p)) p.forEach(pôr)
    else if (typeof p === 'object') for (const k in p) if (p[k]) r.push(k)
  }
  partes.forEach(pôr)
  return r.join(' ') || undefined
}
