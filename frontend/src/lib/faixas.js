// Faixas de cor da produtividade por hora (Power BI "Produtividade Picking"), por divisão.
// Usadas na aba Produtividade (cartaz) e no Histórico (análise dos pickers).
// Legenda de cores de cada divisão (o texto copiado do Power BI não traz): vale a
// última lida de um print; estas são as dos prints de 01/10 (Apparel) e 19/10 (E-commerce)
// e a que o Lucas passou pro Footwear (19/10)
export const FAIXAS_PADRAO = {
  FTW: [
    { simbolo: 'losango', min: 1, max: 119 },
    { simbolo: 'triangulo', min: 120, max: 159 },
    { simbolo: 'circulo', min: 160, max: 200 },
    { simbolo: 'ponto', min: 201, max: null },
  ],
  'APP/HDW': [
    { simbolo: 'losango', min: 1, max: 169 },
    { simbolo: 'triangulo', min: 170, max: 219 },
    { simbolo: 'circulo', min: 220, max: 300 },
    { simbolo: 'ponto', min: 301, max: null },
  ],
  ECOM: [
    { simbolo: 'losango', min: 1, max: 69 },
    { simbolo: 'triangulo', min: 70, max: 109 },
    { simbolo: 'circulo', min: 110, max: 180 },
    { simbolo: 'ponto', min: 181, max: null },
  ],
}
// A aba Produtividade guarda aqui a última legenda lida de um print
export const CHAVE_FAIXAS = 'painel-t3-produtividade-faixas'

// Faixas em uso: as lidas dos prints (localStorage) ou as padrão
export function faixasDe(div) {
  try {
    const f = JSON.parse(localStorage.getItem(CHAVE_FAIXAS) || '{}')[div]
    if (Array.isArray(f) && f.length && !(div === 'FTW' && f[0].max === 129)) return f
  } catch (e) {}
  return FAIXAS_PADRAO[div] || []
}
