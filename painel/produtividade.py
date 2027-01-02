# -*- coding: utf-8 -*-
"""Faixas de cor da produtividade por hora (Power BI "Produtividade Picking"). Usado pelo Streamlit e pela web."""
import re
from datetime import datetime

import pandas as pd

from .calculos import TAXA_PADRAO
from .manhattan.consultas import agora_local
from .manhattan.ranking import PARADO_MIN, pausa_refeicao
from .turno import fim_do_turno, janela_refeicao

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


# ------------------------------------------------------------------ efetividade do operador

REFEICAO_MIN = 60         # a refeição desconta até 1 h
REFEICAO_APOS_MIN = 360   # sem pausa de refeição nos bipes: desconta 1 h de quem ficou mais de 6 h
MINIMO_MIN = 30           # com menos tempo que isso a porcentagem não diz nada
COLUNAS_EFET = ['Horas trab.', 'Ocupação %', 'Ritmo %', 'Efetividade %']
SO_EFET = ['Efetividade %']   # /prod: só a porcentagem final
SEM_EFET = 'Este turno não tem a efetividade: o coletor só começou a gravar os tempos depois dele.'
NOTA_EFET = ('Efetividade = ocupação × ritmo = peças ÷ (horas trabalhadas × meta por hora). Horas trabalhadas: do primeiro bipe até agora (turno '
             'encerrado: até o último bipe), menos a refeição (estimativa, sem o ponto). Refeição: a pausa de 30 min ou mais perto das 11h (T1), '
             '19h (T2) ou 00h (T3 e Marshall), até 1 h; sem essa pausa, 1 h para quem passou de 6 h. Ocupação: tempo coletando ÷ horas trabalhadas; '
             'mais de 10 min sem bipar conta como parado. Ritmo: peças por hora coletando ÷ meta (Apparel 220, Footwear 160, E-commerce 120). '
             'Quem coletou em mais de uma divisão tem a mesma efetividade em todas: cada peça conta pela meta da divisão dela.')


def _minutos(t, esc, data, ao_vivo):
    """(trabalhados, coletando) em minutos. ao_vivo: o tempo depois do último bipe também conta, até a última leitura."""
    primeiro, ultimo, lido = (datetime.fromisoformat(t[c]) for c in ('primeiro', 'ultimo', 'lido_em'))
    coletando, refeicao, fim = t['seg_coletando'] / 60, t['seg_refeicao'], ultimo
    if ao_vivo and lido > ultimo:
        fim = lido
        parado = (lido - ultimo).total_seconds() / 60
        if parado <= PARADO_MIN:
            coletando += parado
        refeicao = max(refeicao, pausa_refeicao(ultimo, lido, janela_refeicao(esc, data)))
    presente = (fim - primeiro).total_seconds() / 60
    desconto = min(refeicao / 60, REFEICAO_MIN) if refeicao else (REFEICAO_MIN if presente > REFEICAO_APOS_MIN else 0)
    return max(presente - desconto, coletando), coletando   # sem pausa nos bipes, o tempo coletando é o mínimo trabalhado


def efetividade(linhas_mh, tempos, esc, data, agora=None):
    """{operador: {coluna: valor}} da pessoa no turno inteiro, somando as divisões."""
    meta_min = {}   # minutos que as peças da pessoa levariam no ritmo da meta
    for r in linhas_mh:
        if TAXA_PADRAO.get(r['divisao']):
            meta_min[r['operador']] = meta_min.get(r['operador'], 0) + r['pecas'] / TAXA_PADRAO[r['divisao']] * 60
    ao_vivo = (agora or agora_local()) < fim_do_turno(esc, data)
    out = {}
    for u, meta in meta_min.items():
        t = tempos.get(u)
        if not t:
            continue
        trab, coletando = _minutos(t, esc, data, ao_vivo)
        if trab < MINIMO_MIN or coletando <= 0:
            continue
        out[u] = dict(zip(COLUNAS_EFET, (round(trab / 60, 1), round(coletando / trab * 100), round(meta / coletando * 100),
                                         round(meta / trab * 100))))
    return out


def com_efetividade(df, efet, colunas=COLUNAS_EFET):
    """A tabela da divisão com as colunas da efetividade pedidas (sem dados de tempo, volta igual)."""
    if df is None or not any(o in efet for o in df['Operador']):
        return df
    return df.assign(**{c: [efet.get(o, {}).get(c) for o in df['Operador']] for c in colunas})
