# -*- coding: utf-8 -*-
"""Faixas de cor da produtividade por hora (Power BI "Produtividade Picking"). Usado pelo Streamlit e pela web."""
import re

import pandas as pd

# Faixas de cor da produtividade por hora (Power BI "Produtividade Picking")
FAIXAS = {
    'FTW': [(1, 119, '#f8d7da', '◆'), (120, 159, '#fff3cd', '▲'), (160, 200, '#d1e7dd', '●'), (201, None, '#a3cfbb', '•')],
    'APP/HDW': [(1, 169, '#f8d7da', '◆'), (170, 219, '#fff3cd', '▲'), (220, 300, '#d1e7dd', '●'), (301, None, '#a3cfbb', '•')],
    'ECOM': [(1, 69, '#f8d7da', '◆'), (70, 109, '#fff3cd', '▲'), (110, 180, '#d1e7dd', '●'), (181, None, '#a3cfbb', '•')],
}


# no tema escuro, as mesmas faixas em tons fechados (o pastel com letra clara não dá pra ler)
ESCURO = {'#f8d7da': '#5c2328', '#fff3cd': '#5a4a14', '#d1e7dd': '#1f4d36', '#a3cfbb': '#17663f'}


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


def faixa(div, v):
    """Índice da faixa (0 abaixo, 1 perto, 2 na meta, 3 acima) das peças/hora, ou None."""
    if not isinstance(v, (int, float)) or v <= 0 or div not in FAIXAS:
        return None
    for i, (mn, mx, _, _) in enumerate(FAIXAS[div]):
        if v >= mn and (mx is None or v <= mx):
            return i
    return None
