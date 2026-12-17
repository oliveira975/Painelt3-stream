// Turno (escala) dos dados que o site mostra. Regra do turno do Dashboard Produção: T1 06h–15h (almoço 11h),
// T2 15h–22h (almoço 19h), T3 22h–06h. fim = hora em que o turno acaba.
// Automático (padrão): segue o relógio, e o turno que acabou fica na tela até 8 min depois do fim
// (06h08, 15h08, 22h08), como o fechamento do Dashboard; aí troca (e zera) para o próximo.
// Lido antes de qualquer tela (as horas do turno em t3.js vêm daqui). Quem não é o dono vê o turno
// dele (Usuários → Turno); o dono escolhe no seletor do topo. O App confere com o /api/papel e, se
// mudou, grava e recarrega a página. O cookie "escala" diz ao Worker qual turno o dono está vendo.
const CHAVE = 'painel-t3-escala'

const hs = (de, n) => Array.from({ length: n }, (_, i) => String((de + i) % 24).padStart(2, '0'))
export const ESCALAS = {
  T1: {
    id: 'T1',
    nome: 'T1',
    inicio: 6,
    fim: 15,
    horas: hs(6, 9),
    pre: 't1_',
    janta: 11, // almoço (11h–12h): tempo sem bipar nele não conta como parado
    jantaHora: '11',
    rotulo: '06h → 15h',
    faixa: '06h–15h',
    // como no Dashboard: a hora do almoço sem meta, as outras dividem a meta por igual
    pctsPadrao: { '11': 0 },
  },
  T2: {
    id: 'T2',
    nome: 'T2',
    inicio: 15,
    fim: 22,
    horas: hs(15, 7),
    pre: 't2_',
    janta: 19,
    jantaHora: '19',
    rotulo: '15h → 22h',
    faixa: '15h–22h',
    pctsPadrao: { '19': 0 },
  },
  T3: {
    id: 'T3',
    nome: 'T3',
    inicio: 22,
    fim: 6,
    horas: ['22', '23', '00', '01', '02', '03', '04', '05'],
    pre: 't3_',
    janta: 0, // hora da janta (00h–01h): tempo sem bipar nela não conta como parado
    jantaHora: '00',
    rotulo: '22h → 06h',
    faixa: '22h–06h',
    // padrão do ⚙ "Meta por hora": 1ª hora, Janta, volta da Janta e última hora com 50%
    pctsPadrao: { '22': 50, '00': 50, '01': 50, '05': 50 },
  },
}

export const FOLGA_TROCA = 8 // minutos depois do fim em que o turno que acabou ainda fica na tela
function lida() {
  try {
    const s = localStorage.getItem(CHAVE)
    if (ESCALAS[s]) return s
  } catch {
    // sem localStorage: automático
  }
  return turnoDoRelogio()
}
// Modo automático (nada escolhido): o site troca de turno sozinho
export const AUTOMATICO = (() => {
  try {
    return !ESCALAS[localStorage.getItem(CHAVE)]
  } catch {
    return true
  }
})()
// Turno da tela agora pela regra do Dashboard, com a folga: T1 06h08–15h08, T2 15h08–22h08, T3 22h08–06h08
export function turnoDoRelogio(agora = new Date()) {
  try {
    const [h, m] = agora.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':').map(Number)
    const min = (h * 60 + m - FOLGA_TROCA + 1440) % 1440
    return min >= 6 * 60 && min < 15 * 60 ? 'T1' : min >= 15 * 60 && min < 22 * 60 ? 'T2' : 'T3'
  } catch {
    return 'T3'
  }
}

export const ESCALA = lida()
export const E = ESCALAS[ESCALA]

try {
  document.cookie = `escala=${ESCALA}; path=/; max-age=31536000; samesite=lax`
} catch {
  // sem cookie: o Worker usa o T3 pro dono
}

// Hora de Brasília em minutos desde 0h
export function minutoBrt(agora = new Date()) {
  const [h, m] = agora.toLocaleTimeString('pt-BR', { timeZone: 'America/Sao_Paulo', hour12: false }).split(':').map(Number)
  return h * 60 + m
}
// min (minutos desde 0h) entre ini e fim (em minutos), passando ou não da meia-noite
export function naFaixa(min, ini, fim) {
  return ini < fim ? min >= ini && min < fim : min >= ini || min < fim
}
// Dentro do turno: do começo até 30 min depois do fim (06h30, 15h30, 22h30)
export function dentroDoTurno(agora = new Date()) {
  return naFaixa(minutoBrt(agora), E.inicio * 60, E.fim * 60 + 30)
}
// No horário do turno (sem a folga do fim)
export function noHorario(agora = new Date()) {
  return naFaixa(minutoBrt(agora), E.inicio * 60, E.fim * 60)
}
// Minutos que o turno dura e quantos já passaram (0 fora dele)
export const duracaoTurno = () => (((E.fim - E.inicio + 24) % 24) || 24) * 60
export function minutosNoTurno(agora = new Date()) {
  return (minutoBrt(agora) - E.inicio * 60 + 1440) % 1440
}
// Turno = dia em que começou: agora - hora do começo, em São Paulo
export function turnoAtual(agora = new Date()) {
  return new Date(agora.getTime() - E.inicio * 3600 * 1000).toLocaleDateString('sv-SE', { timeZone: 'America/Sao_Paulo' })
}

// Troca o turno mostrado (grava e recarrega). 'AUTO' = automático. false = já é esse.
export function trocarEscala(nova) {
  if (nova === 'AUTO') {
    if (AUTOMATICO) return false
    try {
      localStorage.removeItem(CHAVE)
    } catch {
      return false
    }
    nova = turnoDoRelogio()
  } else {
    if (!ESCALAS[nova] || (nova === ESCALA && !AUTOMATICO)) return false
    try {
      localStorage.setItem(CHAVE, nova)
    } catch {
      return false
    }
  }
  document.cookie = `escala=${nova}; path=/; max-age=31536000; samesite=lax`
  location.reload()
  return true
}
