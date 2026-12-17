// Busca sob demanda: a API local consulta o banco e devolve a resposta no próprio POST.
// Devolve { resposta, quando } ou lança o erro.
export async function pedirBusca(corpo) {
  const r = await fetch('/api/busca', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(corpo),
  })
  const j = await r.json().catch(() => ({}))
  if (!r.ok) throw new Error(j.erro || 'erro ' + r.status)
  if (j.status === 'erro') throw new Error(j.erro || 'erro na consulta')
  const quando = new Date(j.respondido_em).toLocaleTimeString('pt-BR', {
    timeZone: 'America/Sao_Paulo', hour: '2-digit', minute: '2-digit', second: '2-digit',
  })
  return { resposta: j.resposta, quando }
}
