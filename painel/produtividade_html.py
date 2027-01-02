# -*- coding: utf-8 -*-
"""Cartaz "Produtividade hora a hora" de uma divisão, no visual do site (produtividade.html): resumo do turno,
legenda das faixas com os símbolos do Power BI e o ranking com medalhas, uma coluna por hora e o Total em preto. Devolve o HTML (texto): Streamlit (st.html em paginas/produtividade_html.py) e web (bloco html)."""
from html import escape

from painel import calculos as C
from painel.produtividade import COLUNAS_EFET, FAIXAS, faixa

COR_DIV = {'APP/HDW': ('#4b2a9e', '#3a1f85'), 'FTW': ('#1463c8', '#0d4fa8'), 'ECOM': ('#e8125f', '#c90d50')}
# símbolos das faixas (abaixo, perto, na meta, acima), iguais aos do Power BI e do site
SIM = ['<span class="sim losango"></span>', '<span class="sim triangulo"></span>',
       '<span class="sim circulo"></span>', '<span class="sim ponto"></span>']   # o st.html tira SVG: formas em CSS

CSS = """
<style>
.prodx { --amarelo: #ffcc00; --preto: #111; padding: 18px; border-radius: 14px; color: var(--preto); overflow-x: auto;
         font-family: 'Segoe UI', system-ui, sans-serif;
         background: radial-gradient(circle at 15% 5%, #ffd83a 0, transparent 45%), radial-gradient(circle at 85% 95%, #ffd83a 0, transparent 45%), var(--amarelo); }
.prodx .num, .prodx th, .prodx .cab h2 { font-family: Bahnschrift, 'Oswald', 'Arial Narrow', sans-serif; }
.prodx .px-coluna { min-width: 640px; border-radius: 10px; padding: 0 14px 16px; background: var(--c); box-shadow: 0 4px 0 rgba(0,0,0,.15); }
.prodx .cab { display: flex; align-items: center; justify-content: space-between; gap: 12px; margin: 0 -14px 14px; padding: 18px 18px;
              border-radius: 10px 10px 0 0; background: var(--c2); clip-path: polygon(0 8%, 12% 0, 40% 5%, 70% 0, 100% 6%, 100% 100%, 0 100%); }
.prodx .cab h2 { margin: 0; padding: 0; color: #fff; font-size: 40px; font-weight: 700; line-height: 1; letter-spacing: .5px; text-shadow: 3px 3px 0 rgba(0,0,0,.25); }
.prodx .cab small { color: #fff; font-weight: 700; font-size: 15px; opacity: .9; text-align: right; line-height: 1.2; }
.prodx .resumo { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin-bottom: 14px; }
.prodx .resumo div { background: var(--amarelo); border-radius: 10px; padding: 8px 14px; box-shadow: 0 4px 0 rgba(0,0,0,.2); }
.prodx .resumo span { display: block; font-weight: 700; font-size: 14px; }
.prodx .resumo b { font-size: 30px; line-height: 1.15; white-space: nowrap; }
.prodx .px-legenda { display: flex; flex-wrap: wrap; justify-content: center; gap: 8px 24px; background: #fff; border-radius: 10px;
                  padding: 7px 14px; margin-bottom: 12px; font-weight: 800; font-size: 15px; box-shadow: 0 4px 0 rgba(0,0,0,.2); }
.prodx .px-legenda span { display: inline-flex; align-items: center; gap: 7px; }
.prodx .sim { width: 17px; height: 17px; flex-shrink: 0; display: inline-block; vertical-align: middle; }
.prodx .sim.losango { width: 12px; height: 12px; margin: 0 2px; background: #e53935; border: 1.5px solid #9c1c1a; transform: rotate(45deg); }
.prodx .sim.triangulo { width: 16px; height: 14px; background: #a86a00; clip-path: polygon(50% 0, 100% 100%, 0 100%); position: relative; }
.prodx .sim.triangulo::after { content: ""; position: absolute; inset: 2.5px 2px 1.5px; background: #f0a020; clip-path: polygon(50% 0, 100% 100%, 0 100%); }
.prodx .sim.circulo { width: 15px; height: 15px; border-radius: 50%; background: #43a047; border: 1.5px solid #2a6b2d; }
.prodx .sim.ponto { width: 15px; height: 15px; border-radius: 50%; background: #222; border: 1.5px solid #000; }
.prodx table { width: 100%; border-collapse: separate; border-spacing: 0 5px; font-size: 15px; }
.prodx th { color: #fff; font-weight: 700; font-size: 17px; padding: 2px 6px 4px; text-align: center; border: 0; background: none; }
.prodx th.u { text-align: left; padding-left: 12px; }
.prodx th + th { border-left: 2px solid rgba(255,255,255,.4); }
.prodx td { background: #fff; padding: 0 6px; height: 40px; text-align: center; font-weight: 800; white-space: nowrap; border: 0; color: var(--preto); }
.prodx tbody tr:nth-child(even) td { background: #f1f1f1; }
.prodx td:first-child { border-radius: 10px 0 0 10px; text-align: left; padding-left: 8px; }
.prodx td:last-child { border-radius: 0 10px 10px 0; }
.prodx td + td { border-left: 2px solid #cfcfcf; }
.prodx td.v { font-family: Bahnschrift, 'Oswald', 'Arial Narrow', sans-serif; font-weight: 600; font-size: 16px; }
.prodx td.v .sim { margin-right: 5px; }
.prodx td.px-vazio { color: #c8c8c8; }
.prodx td.t, .prodx tfoot td { background: var(--preto) !important; color: #fff; font-family: Bahnschrift, 'Oswald', sans-serif; font-weight: 700; font-size: 17px; }
.prodx td.t { color: var(--amarelo); }
.prodx tfoot td + td { border-left: 2px solid #4a4a4a; }
.prodx .pos { display: inline-grid; place-items: center; width: 30px; height: 30px; margin-right: 9px; border-radius: 50%;
              background: #222; color: #fff; font-size: 14px; font-weight: 900; vertical-align: middle; }
.prodx .pos.m1 { background: radial-gradient(circle at 35% 30%, #ffe680, #f7c22c 55%, #d99a00); color: var(--preto); }
.prodx .pos.m2 { background: radial-gradient(circle at 35% 30%, #fff, #c4c8cf 55%, #8d939c); color: var(--preto); }
.prodx .pos.m3 { background: radial-gradient(circle at 35% 30%, #ffc28a, #d9823b 55%, #a4541a); color: var(--preto); }
.prodx .nome { display: inline-block; max-width: 260px; overflow: hidden; text-overflow: ellipsis; vertical-align: middle; }
.prodx .media { font-size: 12px; font-weight: 700; color: #666; margin-left: 6px; }
@media (max-width: 900px) { .prodx .resumo { grid-template-columns: repeat(2, 1fr); } }
</style>
"""


def nome_bonito(u):
    """bruno.vaspero -> Bruno Vaspero (como no cartaz do site)."""
    return ' '.join(p[:1].upper() + p[1:] for p in str(u).replace('_', '.').split('.') if p)


def _n(v):
    return '—' if v is None else C.fmt(int(round(v)))


def _efet(coluna, v):
    if v is None or v != v:
        return '<td class="v px-vazio">·</td>'
    txt = f'{v:.1f} h'.replace('.', ',') if coluna == 'Horas trab.' else f'{int(v)}%'
    return f'<td class="v">{"<b>" + txt + "</b>" if coluna == "Efetividade %" else txt}</td>'


def cartaz(div, df_todos, df_tela, data_txt, titulo='', sub='Produtividade hora a hora', periodo='', unidade='Peças',
           pessoas='Pickers', cor=None):
    """df_todos: todos os operadores (para os totais); df_tela: as linhas mostradas (Todos / Top 10 / Top 20)."""
    cols = [c for c in df_todos.columns if c.endswith('h') and c[:-1].isdigit()]
    tot_hora = {c: float(df_todos[c].fillna(0).sum()) for c in cols}
    total = int(df_todos['Total'].sum())
    horas_trab = int((df_todos[cols].fillna(0) > 0).sum().sum())
    media = total / horas_trab if horas_trab else None
    melhor = max(cols, key=lambda c: tot_hora[c]) if cols else None
    legenda = ''.join(f'<span>{SIM[i]}{"&gt; " + C.fmt(mn - 1) if mx is None else C.fmt(mn) + " – " + C.fmt(mx)}</span>'
                      for i, (mn, mx, _, _) in enumerate(FAIXAS.get(div, [])))

    efet = [c for c in COLUNAS_EFET if c in df_tela.columns]
    linhas = []
    for i, r in enumerate(df_tela.itertuples(index=False)):
        r = dict(zip(df_tela.columns, r))
        celulas = []
        for c in cols:
            v = r.get(c)
            if v is None or v != v or v <= 0:   # vazio ou NaN
                celulas.append('<td class="v px-vazio">·</td>')
            else:
                f = faixa(div, v)
                celulas.append(f'<td class="v">{SIM[f] if f is not None else ""}{_n(v)}</td>')
        med = r.get('Média/h')
        linhas.append(f'<tr><td><span class="pos {"m" + str(i + 1) if i < 3 else ""}">{i + 1}</span>'
                      f'<span class="nome" title="{escape(str(r["Operador"]))}">{escape(nome_bonito(r["Operador"]))}</span>'
                      + (f'<span class="media">{_n(med)}/h</span>' if med == med and med is not None else '')
                      + '</td>' + ''.join(celulas) + f'<td class="t">{_n(r["Total"])}</td>' + ''.join(_efet(c, r[c]) for c in efet) + '</tr>')
    cor, cor2 = cor or COR_DIV.get(div, ('#444', '#333'))
    return (CSS + f'<div class="prodx"><section class="px-coluna" style="--c:{cor};--c2:{cor2}">'
            f'<div class="cab"><h2>{escape((titulo or C.NOME.get(div, div)).upper())}</h2><small>{escape(sub)}<br>{escape(f'{data_txt} · {periodo}' if periodo else f'Turno de {data_txt}')}</small></div>'
            f'<div class="resumo"><div><span>{escape(unidade)} no {"período" if periodo else "turno"}</span><b class="num">{_n(total)}</b></div>'
            f'<div><span>{escape(pessoas)}</span><b class="num">{_n(len(df_todos))}</b></div>'
            f'<div><span>Média H/h</span><b class="num">{_n(media)}</b></div>'
            f'<div><span>Melhor hora</span><b class="num">{melhor or "—"}</b></div></div>'
            + (f'<div class="px-legenda">{legenda}</div>' if legenda else '')
            + f'<table><thead><tr><th class="u">{"Picker" if pessoas == "Pickers" else "Operador"}</th>' + ''.join(f'<th>{c}</th>' for c in cols) + '<th>Total</th>' + ''.join(f'<th>{c.replace(" %", "")}</th>' for c in efet) + '</tr></thead>'
            f'<tbody>{"".join(linhas)}</tbody>'
            '<tfoot><tr><td>Total</td>' + ''.join(f'<td>{_n(tot_hora[c])}</td>' for c in cols) + f'<td class="t">{_n(total)}</td>' + '<td></td>' * len(efet) + '</tr></tfoot>'
            '</table></section></div>')
