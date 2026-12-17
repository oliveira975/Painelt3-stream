// Busca com vários códigos de uma vez: "T0001 T0002, CART12" -> ['T0001', 'T0002', 'CART12'] (espaço, vírgula ou ;)
export const termos = (s) => [...new Set(String(s || '').toUpperCase().split(/[\s,;]+/).filter(Boolean))]
// Algum dos termos está dentro do valor
export const bateAlgum = (v, lista) => {
  if (!lista.length || v == null || v === '') return false
  const u = String(v).toUpperCase()
  return lista.some((t) => u.includes(t))
}
