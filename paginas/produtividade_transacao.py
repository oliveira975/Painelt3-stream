# -*- coding: utf-8 -*-
"""Produtividade por transação: o cartaz da Produtividade para a transaction escolhida, lido do banco na hora."""
import streamlit as st

from painel import produtividade_transacao as PT
from painel.produtividade import tabela_div
from painel.manhattan.ranking import horas_entre

from . import comum, produtividade_html


def pagina():
    esc = comum.escala()
    st.title('Produtividade por transação')
    st.caption('Peças por operador em cada hora na transaction escolhida. Consulta o banco na hora, só leitura.')
    datas = PT.datas(esc)
    c1, c4, c5, c2, c3 = st.columns([2, 1, 1, 3, 3])
    data = c1.selectbox('Dia', datas, format_func=lambda d: f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == datas[0] else ''),
                        key=f'ptr_data_{esc}')
    nomes = dict(PT.HORAS)
    ajuda = 'Com horário, conta todo mundo que trabalhou nele, de qualquer turno. Antes das 06h é a madrugada do dia seguinte.'
    das = c4.selectbox('Das', list(nomes), format_func=nomes.get, key='ptr_das', help=ajuda)
    ate = c5.selectbox('Até', list(nomes), format_func=nomes.get, key='ptr_ate', help=ajuda)
    inicio, fim, livre = PT.periodo(esc, data, das, ate)
    try:
        with st.spinner('Lendo o banco…'):
            ops, valor = PT.opcoes(PT.transacoes(data), st.session_state.get('ptr_escolhida', ''))
        if not ops:
            st.info('Nenhuma transaction neste dia.')
            return
        tr = c2.selectbox('Transaction', ops, index=ops.index(valor))
        st.session_state['ptr_escolhida'] = tr
        so = c3.radio('Mostrar', ['Todos', 'Top 10', 'Top 20'], horizontal=True, key='ptr_top')
        with st.spinner('Lendo o banco…'):
            linhas = PT.operador_hora(esc, data, tr, das, ate)
    except Exception as e:  # noqa: BLE001
        st.error(f'Erro ao consultar o banco: {e}')
        return
    for aba, (div, nome) in zip(st.tabs([n for _, n in PT.DIVISOES]), PT.DIVISOES):
        with aba:
            todos = tabela_div(div, linhas, horas_entre(inicio, fim))
            if todos is None:
                st.caption(PT.sem_pecas(inicio))
                continue
            df = todos if so == 'Todos' else todos.head(int(so[4:]))
            produtividade_html.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}', titulo=nome, sub=tr,
                                       periodo=PT.rotulo(inicio, fim) if livre else '')
            comum.baixar_csv(df, f'produtividade_{tr}_{div.replace("/", "-")}_{data}'.replace(' ', '_'))
    st.caption('"Todas" soma tudo, inclusive peças sem pedido ou sem divisão. Os símbolos das divisões são as faixas do picking.')
