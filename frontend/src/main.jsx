// Entrada do site local. ?janela=batches / ?janela=produtividade: só a janela à parte daquela tela
// (botão Abrir em janela); senão, o site inteiro. Sem service worker (sem push na versão local).
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import JanelaBatches from './components/JanelaBatches.jsx'
import JanelaProdutividade from './components/JanelaProdutividade.jsx'
import './style.css'
import './manhattan.css'
import { iniciarCartoes } from './lib/cartoes.js'

const janela = new URLSearchParams(location.search).get('janela')
const raiz = createRoot(document.getElementById('app'))
if (janela === 'batches') raiz.render(<JanelaBatches />)
else if (janela === 'produtividade') raiz.render(<JanelaProdutividade />)
else {
  raiz.render(<App />)
  iniciarCartoes()
}
