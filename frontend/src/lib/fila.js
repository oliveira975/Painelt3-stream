// Busca sob demanda (aba Ferramentas). No site-v2 ia pra fila do Agente T3; aqui a API local consulta o banco
// na hora e já devolve a resposta no POST (o GET /api/busca?id= continua, pra quem quiser rever).
//   const { resposta } = await pedirBusca({ tipo: 'container', container: 'T00006767', status: '3000' })
export async function pedirBusca(corpo) {
  const r = await fetch('/api/busca', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
  if (j.status === 'erro') throw new Error(j.erro || 'erro na consulta')
  return { resposta: j.resposta, respondidoEm: j.respondido_em }
}

export function horaCurta(iso, segundos = false) {
  if (!iso) return ''
  const opcoes = { timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit' }
  if (segundos) opcoes.second = '2-digit'
  return new Date(iso).toLocaleTimeString('pt-BR', opcoes)
}
