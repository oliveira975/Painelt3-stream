# -*- coding: utf-8 -*-
"""B2B Assigned: tarefas B2B (Adidas_Pick_Cart) em Assigned, por andar onde a tarefa começa."""
import pandas as pd
import streamlit as st

from painel import calculos as C

from . import comum


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo():
    dados = comum.foto('b2b_assigned')
    if comum.aguardando(dados):
        return
    andares = dados.get('andares') or []
    st.caption(f'Banco lido às {C.hhmm(comum.foto_quando("b2b_assigned")) or "—"} (atualiza a cada 1 min) · '
               'B2B (Adidas_Pick_Cart) em Assigned, últimos 14 dias')
    if not andares:
        st.info('Nenhuma tarefa B2B em Assigned agora.')
        return
    for col, a in zip(st.columns(len(andares)), andares):
        with col, st.container(border=True):
            st.metric(f'{a["andar"]} · {a.get("operadores", 0)} operador(es)', a.get('tarefas', 0), 'tarefas em Assigned', delta_color='off')
            st.caption(f'Endereços {C.fmt(a.get("enderecos"))} · Peças {C.fmt(a.get("pecas"))} · Pç/end. '
                       + (f'{a["pecas"] / a["enderecos"]:.1f}'.replace('.', ',') if a.get('enderecos') else '—'))
    filtro = st.segmented_control('Andar', ['Todos'] + [a['andar'] for a in andares], default='Todos', key='b2b_andar') or 'Todos'
    grupos = [a for a in andares if filtro == 'Todos' or a['andar'] == filtro]
    linhas = []
    for g in grupos:
        for t in g.get('lista') or []:
            linhas.append({'Andar': g['andar'], 'Tarefa': t.get('tarefa'), 'Origem': t.get('origem') or '—', 'Operador': t.get('usuario') or '—',
                           'Atribuída em': C.dia_hora(C.ler_utc(t.get('atribuida_em'))),
                           'Andares do picking': ', '.join(t.get('andares_picking') or []) or '—',
                           'Endereços': t.get('enderecos'), 'Peças': t.get('pecas')})
    df = pd.DataFrame(linhas)
    st.markdown(f'**{len(df)} tarefa(s) · {C.fmt(df["Endereços"].sum() if len(df) else 0)} endereços · {C.fmt(df["Peças"].sum() if len(df) else 0)} pç**')
    comum.tabela(df)
    comum.baixar_csv(df, 'b2b_assigned')
    st.caption('Endereços = paradas físicas (várias linhas no mesmo endereço contam uma vez). Andar da tarefa = onde ela começa.')


def pagina():
    st.title('B2B Assigned')
    conteudo()
