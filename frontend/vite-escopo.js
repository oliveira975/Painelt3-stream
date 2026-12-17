// CSS com escopo, como o <style scoped> do Vue no site-v2 (os estilos de cada tela foram copiados iguais):
//  - Nome.escopo.css: cada seletor ganha [data-v-<nome>] (mesmo compilador do Vue, com :deep())
//  - Nome.jsx (em src/): toda tag HTML/SVG ganha o atributo data-v-<nome>; os componentes filhos também o
//    recebem como prop e o passam pra tag de fora deles com {...herda(props)} (o Vue faz isso sozinho)
// Assim uma classe .card de uma tela não vaza pra outra.
import { compileStyle } from '@vue/compiler-sfc'
import { parse } from '@babel/parser'
import MagicString from 'magic-string'
import path from 'node:path'

const idDe = (arquivo) => 'data-v-' + path.basename(arquivo).split('.')[0].toLowerCase()

function andar(no, fn) {
  if (!no || typeof no.type !== 'string') return
  fn(no)
  for (const k of Object.keys(no)) {
    if (k === 'loc' || k === 'start' || k === 'end') continue
    const v = no[k]
    if (Array.isArray(v)) for (const x of v) x && typeof x.type === 'string' && andar(x, fn)
    else if (v && typeof v.type === 'string') andar(v, fn)
  }
}

export default function escopo() {
  return {
    name: 'painel-escopo',
    enforce: 'pre',
    transform(codigo, id) {
      const arq = id.split('?')[0]
      if (arq.endsWith('.escopo.css')) {
        const r = compileStyle({ source: codigo, filename: arq, id: idDe(arq), scoped: true })
        if (r.errors.length) this.warn(String(r.errors[0]))
        return { code: r.code, map: null }
      }
      if (arq.endsWith('.jsx') && arq.replace(/\\/g, '/').includes('/src/')) {
        const ast = parse(codigo, { sourceType: 'module', plugins: ['jsx'] })
        const s = new MagicString(codigo)
        const attr = ' ' + idDe(arq) + '=""'
        andar(ast.program, (n) => {
          if (n.type === 'JSXOpeningElement' && n.name.type === 'JSXIdentifier' && n.name.name !== 'Fragment') s.appendLeft(n.name.end, attr)
        })
        return { code: s.toString(), map: s.generateMap({ hires: true }) }
      }
    },
  }
}
