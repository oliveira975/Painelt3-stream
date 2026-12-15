# -*- coding: utf-8 -*-
"""Multinível: pick carts com coleta em mais de um andar + tarefas B2B e Alpar multinível para montar."""
import pandas as pd
import streamlit as st

from painel import calculos as C

from . import comum, pick_cart


def rota(m):
    ands = [a for a in C.ANDARES if (m.get('andares') or {}).get(a)]
    return ' → '.join(x for x in [m.get('andar_origem')] + [a for a in ands if a != m.get('andar_origem')] if x)


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo():
    pick_cart.tela('multinivel')
    st.divider()
    pm, alp = comum.foto('para_montar') or {}, comum.foto('para_montar_alpar') or {}
    lista = [m for m in pm.get('multinivel') or [] if m.get('tipo') == 'B2B'] + [m for m in alp.get('multinivel') or [] if m.get('tipo') == 'ALPAR']
    linhas = []
    for m in lista:
        ands = {a: x for a, x in (m.get('andares') or {}).items() if x}
        linha = {'Tipo': 'Alpar' if m.get('tipo') == 'ALPAR' else 'B2B', 'Tarefa': m.get('tarefa'), 'Andar origem': m.get('andar_origem'),
                 'Rota': rota(m), 'Task group': m.get('grupo')}
        for a in C.ANDARES:
            linha[a] = f'{C.fmt(ands[a].get("pecas"))} pç · {ands[a].get("enderecos")} end.' if a in ands else '—'
        linha['Peças'] = sum(C.num(x.get('pecas')) for x in ands.values())
        linha['Endereços'] = sum(C.num(x.get('enderecos')) for x in ands.values())
        linhas.append(linha)
    df = pd.DataFrame(linhas)
    nb = sum(1 for m in lista if m.get('tipo') == 'B2B')
    st.subheader(f'B2B e Alpar multinível para montar ({nb} B2B · {len(lista) - nb} Alpar · {C.fmt(df["Peças"].sum() if len(df) else 0)} pç)')
    st.caption(f'Pelo task detail · lido às {C.hhmm(comum.foto_quando("para_montar")) or C.hhmm(comum.foto_quando("para_montar_alpar")) or "—"}')
    if df.empty:
        st.caption('Nenhuma tarefa B2B ou Alpar para montar com coleta em mais de um andar.')
        return
    comum.tabela(df)
    comum.baixar_csv(df, 'multinivel')


def pagina():
    st.title('Multinível')
    conteudo()
