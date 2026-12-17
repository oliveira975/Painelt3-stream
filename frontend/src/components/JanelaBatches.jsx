// Janela à parte da tela Batches (aberta pelo botão "Abrir em janela"): 2 batches por vez, os de mais
// horas primeiro, com botões pra passar de 2 em 2. Lê os dados sozinha.
import Batches from './Batches.jsx'

const q = new URLSearchParams(location.search)
const filtro = { andar: q.get('andar') || '', situacao: q.get('situacao') || '' }

export default function JanelaBatches() {
  return <Batches janela filtro={filtro} />
}
