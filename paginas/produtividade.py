# -*- coding: utf-8 -*-
"""Produtividade hora a hora por operador (banco), com as faixas de cor do Power BI. Colar a tabela do Power BI
acerta o Top 10 hora a hora (e guarda no histórico)."""
import re

import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.turno import ESCALAS

from . import comum

# Faixas de cor da produtividade por hora (Power BI "Produtividade Picking")
FAIXAS = {
    'FTW': [(1, 119, '#f8d7da', '◆'), (120, 159, '#fff3cd', '▲'), (160, 200, '#d1e7dd', '●'), (201, None, '#a3cfbb', '•')],
    'APP/HDW': [(1, 169, '#f8d7da', '◆'), (170, 219, '#fff3cd', '▲'), (220, 300, '#d1e7dd', '●'), (301, None, '#a3cfbb', '•')],
    'ECOM': [(1, 69, '#f8d7da', '◆'), (70, 109, '#fff3cd', '▲'), (110, 180, '#d1e7dd', '●'), (181, None, '#a3cfbb', '•')],
}


# no tema escuro, as mesmas faixas em tons fechados (o pastel com letra clara não dá pra ler)
ESCURO = {'#f8d7da': '#5c2328', '#fff3cd': '#5a4a14', '#d1e7dd': '#1f4d36', '#a3cfbb': '#17663f'}


def tema_escuro():
    try:
        return st.context.theme.type == 'dark'
    except Exception:  # noqa: BLE001
        return False


def cor(div, v, escuro=False):
    if not isinstance(v, (int, float)) or v <= 0:
        return ''
    for mn, mx, c, _ in FAIXAS[div]:
        if v >= mn and (mx is None or v <= mx):
            return f'background-color: {ESCURO[c]}; color: #f1f3f6' if escuro else f'background-color: {c}; color: #1d2433'
    return ''


def ler_power_bi(txt):
    """Tabela copiada do Power BI (Ctrl+C na matriz): colunas separadas por TAB (ou 4 espaços)."""
    linhas = [l for l in str(txt or '').splitlines() if l.strip()]
    if len(linhas) < 2:
        return None
    sep = '\t' if any('\t' in l for l in linhas) else ' ' * 4
    cel = lambda l: [c.strip() for c in l.split(sep)]  # noqa: E731
    cab = cel(linhas[0])
    i_horas = [i for i, c in enumerate(cab) if i > 0 and re.fullmatch(r'\d{1,2}', c)]
    if not i_horas or not any(re.fullmatch(r'total', c, re.I) for c in cab):
        return None
    horas = [cab[i].zfill(2) for i in i_horas]
    n = lambda c: int(re.sub(r'[.,\s]', '', c)) if c and re.sub(r'[.,\s]', '', c).isdigit() else None  # noqa: E731
    out = []
    for l in linhas[1:]:
        c = cel(l)
        nome = c[0] if c else ''
        if not nome or re.fullmatch(r'user|total', nome, re.I):
            continue
        valores = {h: n(c[i]) for h, i in zip(horas, i_horas) if i < len(c) and n(c[i]) is not None}
        out.append({'user': nome, 'valores': valores})
    return {'horas': horas, 'linhas': out} if out else None


def tabela_div(div, linhas_mh, horas, so_top=0):
    ops = {}
    for r in linhas_mh:
        if r['divisao'] == div:
            ops.setdefault(r['operador'], {})[r['hora']] = ops.setdefault(r['operador'], {}).get(r['hora'], 0) + r['pecas']
    if not ops:
        return None
    df = pd.DataFrame([{'Operador': o, **{h + 'h': v.get(h) for h in horas}} for o, v in ops.items()])
    cols = [h + 'h' for h in horas]
    df[cols] = df[cols].astype(float)
    df['Total'] = df[cols].fillna(0).sum(axis=1).astype(int)
    trabalhadas = (df[cols].fillna(0) > 0).sum(axis=1)
    df['Média/h'] = (df['Total'] / trabalhadas.where(trabalhadas > 0)).round(0)
    df = df.sort_values('Total', ascending=False).reset_index(drop=True)
    if so_top:
        df = df.head(so_top)
    df = df.dropna(axis=1, how='all')
    return df


def pagina():
    esc = comum.escala()
    st.title('Produtividade')
    st.caption('Peças por operador em cada hora (Activity Tracking gravado pelo coletor). Cores pelas faixas do Power BI: '
               '◆ abaixo · ▲ perto · ● na meta · • acima.')
    datas = servico.turnos_gravados(esc, 30)
    atual = comum.estado().get('turno')
    if atual and atual not in datas:
        datas = [atual] + datas
    if not datas:
        st.info('Nenhum turno gravado ainda.')
        return
    c1, c2 = st.columns([1, 2])
    data = c1.selectbox('Turno', datas, format_func=lambda d: f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == atual else ''))
    so = c2.radio('Mostrar', ['Todos', 'Top 10', 'Top 20'], horizontal=True)
    so_top = {'Todos': 0, 'Top 10': 10, 'Top 20': 20}[so]
    horas = ESCALAS[esc]['horas']
    mh = servico.manhattan_hora(esc, data)
    prod = {}
    for r in servico.producao_hora(esc, data):
        prod.setdefault(r['divisao'], {})[r['hora']] = r['pecas']

    abas = st.tabs([C.NOME[d] for d in ['APP/HDW', 'FTW', 'ECOM']])
    for aba, div in zip(abas, ['APP/HDW', 'FTW', 'ECOM']):
        with aba:
            df = tabela_div(div, mh, horas, so_top)
            if df is None:
                st.caption('Sem dados deste turno.')
                continue
            tot_div = sum((prod.get(div) or {}).values())
            a, b, c = st.columns(3)
            a.metric('Operadores', len(set(r['operador'] for r in mh if r['divisao'] == div)))
            b.metric('Peças (soma dos operadores)', C.fmt(sum(r['pecas'] for r in mh if r['divisao'] == div)))
            c.metric('Peças da divisão (hora a hora)', C.fmt(tot_div) if tot_div else '—')
            cols = [x for x in df.columns if x.endswith('h') and x[:-1].isdigit()]
            escuro = tema_escuro()
            # hora sem peça fica em branco (o st.dataframe mostra "None" em célula nula)
            tela = df.astype({c: object for c in cols + ['Média/h']})
            tela[cols + ['Média/h']] = tela[cols + ['Média/h']].where(tela[cols + ['Média/h']].notna(), '')
            num = lambda v: f'{v:.0f}' if isinstance(v, (int, float)) else ''  # noqa: E731
            sty = tela.style.map(lambda v: cor(div, v, escuro), subset=cols).format(num, subset=cols + ['Média/h'])
            st.dataframe(sty, width='stretch', hide_index=True, height=min(36 * (len(df) + 1) + 4, 720),
                         column_config={c: st.column_config.TextColumn(alignment='right') for c in cols + ['Média/h']})
            comum.baixar_csv(df, f'produtividade_{div.replace("/", "-")}_{data}.csv')

    with st.expander('Colar a tabela do Power BI (acerta o Top 10 hora a hora)'):
        st.caption('No Power BI, Ctrl+C na matriz "Produtividade Picking" e cole aqui. Os 10 maiores viram o Top 10 hora a hora deste turno '
                   'e a tabela fica guardada no histórico.')
        div = st.selectbox('Divisão', ['APP/HDW', 'FTW', 'ECOM'], format_func=lambda d: C.NOME[d], key='prod_div')
        txt = st.text_area('Tabela', height=180, key='prod_txt')
        if st.button('Ajustar o Top 10', type='primary', disabled=not txt.strip()):
            lido = ler_power_bi(txt)
            if not lido:
                st.error('Não reconheci a tabela: precisa da linha de cabeçalho com as horas e a coluna Total.')
            else:
                try:
                    r = servico.sincronizar_produtividade(esc, div, data, lido['horas'], lido['linhas'])
                    msg = f'✔ Top 10 hora a hora = Top 10 da tabela ({r["ajustados"]} operadores)'
                    if r['nao_achados']:
                        msg += ' · saíram da grade: ' + ', '.join(r['nao_achados'])
                    st.success(msg)
                    comum.limpar_cache()
                except servico.ErroEntrada as e:
                    st.error(str(e))
