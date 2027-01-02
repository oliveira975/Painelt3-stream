# -*- coding: utf-8 -*-
"""Teste de consolidação de batch: o Current Location que a query volta para cada tote de um batch, lido do banco na hora."""
import streamlit as st

from painel import calculos as C
from painel import teste_consolidacao as T
from painel.manhattan.consolidacao import testar_batch

from . import comum
from .consolidacao import EST_TOTE, SIT


def pagina():
    st.title('Teste de consolidação de batch')
    st.caption(T.NOTA)
    c1, c2, c3 = st.columns([2, 2, 1], vertical_alignment='bottom')
    lista = T.batches(comum.foto('consolidacao'))
    escolhido = c1.selectbox('Batch', lista, key='tc_batch', placeholder='Nenhum batch lido ainda')
    batch = c2.text_input('Ou digite outro batch', key='tc_outro').strip().upper() or escolhido
    c3.button('Buscar de novo')
    if not batch:
        st.info('Escolha ou digite um batch.')
        return
    try:
        with st.spinner('Lendo o banco…'):
            r = testar_batch(batch)
    except Exception as e:  # noqa: BLE001
        st.error(f'Erro ao consultar o banco: {e}')
        return
    if not r:
        st.warning(T.nao_achou(batch))
        return
    nome, ic = SIT[r['batch']['situacao']]
    st.markdown(f'**`{batch}`** · {ic} {nome} · banco lido às {C.hhmm(r["lido_em"])}')
    for col, (rot, v) in zip(st.columns(4), [('Totes', r['totes']), ('No FLW pela query', r['no_flw']),
                                            ('Local trocado', r['trocados']), ('Sem Current Location', r['sem_local'])]):
        col.metric(rot, v)
    if r['codigo_interno']:
        st.warning(T.COD_INTERNO)
    linhas = T.tabela(r, EST_TOTE)
    comum.tabela(linhas)
    import pandas as pd
    comum.baixar_csv(pd.DataFrame(linhas), f'teste_consolidacao_{batch}')
