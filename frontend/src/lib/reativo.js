// Reatividade global mínima (o que os módulos do site-v2 usavam do Vue: ref, reactive, watch, computed),
// ligada ao React pelo useReativo(). Assim a lógica dos módulos ficou igual à do site-v2.
//   const x = ref(1); x.value = 2            // avisa quem usa
//   const o = reactive({}); o.a = 1          // idem, por propriedade
//   watch(x, (novo, antigo) => ...)          // chamado a cada mudança
//   useReativo(x, o)                         // no componente: redesenha quando mudar
import { useSyncExternalStore } from 'react'

const NOS = new WeakMap()

function no() {
  const ouvintes = new Set()
  return {
    versao: 0,
    ouvintes,
    avisar() {
      this.versao++
      for (const f of [...ouvintes]) f()
    },
  }
}

export function ref(inicial) {
  const n = no()
  let valor = inicial
  const r = {
    get value() {
      return valor
    },
    set value(v) {
      valor = v
      n.avisar()
    },
  }
  n.ehRef = true
  NOS.set(r, n)
  return r
}

export function reactive(obj = {}) {
  const n = no()
  const p = new Proxy(obj, {
    set(t, k, v) {
      t[k] = v
      n.avisar()
      return true
    },
    deleteProperty(t, k) {
      delete t[k]
      n.avisar()
      return true
    },
  })
  NOS.set(p, n)
  return p
}

// computed(fn): só um getter (recalcula a cada leitura)
export function computed(fn) {
  return {
    get value() {
      return fn()
    },
  }
}

export function watch(fonte, fn) {
  const n = NOS.get(fonte)
  if (!n) return () => {}
  // ref: o valor; reactive: o próprio objeto. Função (getter do Vue) não é observada: quem usa chama sozinho.
  const ler = () => (n.ehRef ? fonte.value : fonte)
  let antigo = ler()
  const f = () => {
    const novo = ler()
    fn(novo, antigo)
    antigo = novo
  }
  n.ouvintes.add(f)
  return () => n.ouvintes.delete(f)
}

const ASSINATURAS = new WeakMap()
function assinar(fonte) {
  if (ASSINATURAS.has(fonte)) return ASSINATURAS.get(fonte)
  const n = NOS.get(fonte)
  const a = {
    sub: (cb) => {
      if (!n) return () => {}
      n.ouvintes.add(cb)
      return () => n.ouvintes.delete(cb)
    },
    ver: () => (n ? n.versao : 0),
  }
  ASSINATURAS.set(fonte, a)
  return a
}

// Redesenha o componente quando qualquer uma das fontes mudar (número fixo de fontes por componente)
export function useReativo(...fontes) {
  for (const f of fontes) {
    const a = assinar(f)
    // eslint-disable-next-line react-hooks/rules-of-hooks
    useSyncExternalStore(a.sub, a.ver)
  }
}
