// Janela à parte da Produtividade (/?janela=produtividade&div=FTW), aberta pelos cards da aba:
// o cartaz de uma divisão, lendo os dados sozinha a cada minuto (mesmo com a aba do site fechada).
// Só mostra (não ajusta o Top 10 nem salva).
import Produtividade from './Produtividade.jsx'

const div = new URLSearchParams(location.search).get('div') || ''

export default function JanelaProdutividade() {
  return <Produtividade janela divInicial={div} />
}
