# -*- coding: utf-8 -*-
"""WRPICK Ready: as WRPICK com batch em Ready e o ciclo de cada uma (Ready -> Held -> Ready). Parada = em Ready
há 30 min ou mais sem trocar de status. O histórico é gravado no servidor (painel/servicos/ciclos.py)."""
import streamlit as st

from painel import calculos as C
from painel.manhattan.consultas import agora_local
from painel.servicos import ciclos

from . import comum

FILTROS = {'Em Ready': 'ready', 'Paradas': 'paradas', 'Em Held': 'held', 'Voltaram p/ Ready': 'voltaram', 'Todas': 'todas'}
COR = {'Ready': 'blue', 'Held': 'orange', 'Assigned': 'violet', 'In Progress': 'green', 'Saiu': 'gray'}


def dur(m):
    return f'{m // 60}h{m % 60:02d}' if m >= 60 else f'{m} min'


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(filtro, andar, termo):
    rb = comum.foto('resource_batch')
    if comum.aguardando(rb):
        return
    held = comum.foto('para_montar_held')
    agora = agora_local()
    todas = []
    for tarefa, r in ciclos.wr_ciclo().items():
        d = C.ler_data(r['desde'])
        m = max(0, int((agora - d).total_seconds() // 60)) if d else 0
        todas.append({'tarefa': tarefa, **r, 'min': m, 'parada': r['status'] == 'Ready' and m >= ciclos.PARADA_MIN})
    conta = {'ready': sum(x['status'] == 'Ready' for x in todas), 'paradas': sum(x['parada'] for x in todas),
             'held': sum(x['status'] == 'Held' for x in todas), 'voltaram': sum(x['status'] == 'Ready' and x.get('voltas', 0) > 0 for x in todas),
             'todas': len(todas)}
    st.caption(' · '.join(f'{k} **{conta[v]}**' for k, v in FILTROS.items()))
    st.caption(f'Banco lido às {C.hhmm(comum.foto_quando("resource_batch")) or "—"} · parada = em Ready há {ciclos.PARADA_MIN} min ou mais sem '
               'mudar de status (aparece marcada na tela Batchs) · histórico gravado no servidor (últimas 24 h)')
    if held is not None and not isinstance(held.get('wrpick'), list):
        st.warning('A lista das WRPICK em Held não veio: uma WRPICK que some aparece como "Saiu" e, se voltar pra Ready, conta como volta.')
    f = FILTROS[filtro]
    lista = [x for x in todas if
             (f != 'ready' or x['status'] == 'Ready') and (f != 'paradas' or x['parada']) and (f != 'held' or x['status'] == 'Held') and
             (f != 'voltaram' or (x['status'] == 'Ready' and x.get('voltas', 0) > 0)) and (andar == 'Todos' or x.get('andar') == andar) and
             (not termo or C.bate(x['tarefa'], termo) or any(C.bate(b, termo) for b in x.get('batches') or []))]
    lista.sort(key=lambda x: (not x['parada'], -x['min'], x['tarefa']))
    if not lista:
        st.info('Nenhuma WRPICK com esse filtro.')
        return
    linhas = []
    for x in lista:
        ciclo = ' → '.join(f'{h["s"]} {C.hhmm(h["em"])}' for h in x.get('hist') or [])
        linhas.append({'': '⏸' if x['parada'] else '', 'Tarefa': x['tarefa'], 'Tipo': x.get('tipo') or '', 'Andar': x.get('andar') or '—',
                       'Batch': ', '.join(x.get('batches') or []) or '—', 'Status agora': f'{x["status"]} · há {dur(x["min"])}',
                       'Ciclo': ciclo + (f'  ({x["voltas"]}× voltou pra Ready)' if x.get('voltas') else '')})
    comum.tabela(linhas, column_config={'Ciclo': st.column_config.TextColumn(width='large')})


def pagina():
    st.title('WRPICK Ready')
    c1, c2 = st.columns([3, 2])
    filtro = c1.segmented_control('Situação', list(FILTROS), default='Em Ready', key='wr_filtro') or 'Em Ready'
    andar = c2.segmented_control('Andar', ['Todos'] + C.ANDARES, default='Todos', key='wr_andar') or 'Todos'
    termo = C.termos(st.text_input('Buscar WRPICK ou batch', key='wr_busca'))
    conteudo(filtro, andar, termo)
