// Pick carts acompanhados: as linhas (tarefas PICK*) marcadas na caixinha da esquerda da tela Pick cart,
// uma ou mais. A cada 5 min o site avisa quanto falta em cada uma (AvisoCarrinho.vue, montado no App).
// Fica salvo neste navegador.
import { ref, watch } from './reativo.js'

const CHAVE = 't3_pickcart_acompanhados'
let inicial = []
try {
  inicial = JSON.parse(localStorage.getItem(CHAVE) || '[]')
} catch {}

export const acompanhados = ref(Array.isArray(inicial) ? inicial.filter(Boolean) : [])
watch(
  acompanhados,
  (v) => {
    try {
      localStorage.setItem(CHAVE, JSON.stringify(v))
    } catch {}
  },
  { deep: true },
)

export function alternarTarefa(tarefa) {
  const l = acompanhados.value
  if (!l.includes(tarefa)) pedirPermissaoAviso()
  acompanhados.value = l.includes(tarefa) ? l.filter((x) => x !== tarefa) : [...l, tarefa]
}

// Situação da tarefa na foto pick_cart: carrinho, peças e o que falta
export function situacaoTarefa(dados, tarefa) {
  if (!dados || !tarefa) return null
  const t = ((dados && dados.lista) || []).find((x) => x.tarefa === tarefa)
  if (!t) return { achado: false, tarefa }
  const totes = t.totes || []
  const pecas = Number(t.pecas) || 0
  // Agente antigo (sem "faltam"): usa as peças em aberto da tarefa
  const exato = t.faltam != null
  return {
    achado: true,
    tarefa,
    carrinho: t.carrinho || '',
    andar: t.andar || '',
    status: t.status || '',
    usuario: t.usuario || '',
    pecas,
    faltam: exato ? Number(t.faltam) || 0 : pecas,
    exato,
    totes: totes.length,
    totesFaltam: totes.filter((c) => !c.coletado).length,
  }
}

function pedirPermissaoAviso() {
  try {
    if ('Notification' in window && Notification.permission === 'default') Notification.requestPermission()
  } catch {}
}
