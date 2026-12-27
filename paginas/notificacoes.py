# -*- coding: utf-8 -*-
"""Notificações: as situações que pedem atenção agora, calculadas das fotos do coletor (as mesmas regras do sino do
painel React): coletor, andar sem tarefa, sem tela, tela acabando, picker lento com pick cart, carrinho multinível,
pick cart trocado, batch mais antigo, consolidação pronta, WRPICK parada e caixas abaixo de 50%."""
import streamlit as st

from painel import notificacoes as N

from . import comum

from painel.notificacoes import GRUPOS
ICONE = {'agente': '🛑', 'caixa': '📦', 'andar': '🚫', 'tela': '🖥️', 'acaba': '⏱️', 'cart': '🐢', 'multi': '🪜',
         'batch': '🧺', 'troca': '🔁', 'parada': '⏸', 'cons': '✅'}


def situacoes():
    return N.situacoes(comum.estado(), comum.fotos(), comum.foto_quando, comum.coletor_info())


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(grupo, q):
    lista = situacoes()
    conta = {g: sum(1 for s in lista if s['tipo'] in tipos) for g, tipos in GRUPOS.items()}
    st.caption(f'{len(lista)} situação(ões) agora · ' + ' · '.join(f'{g} **{n}**' for g, n in conta.items() if n))
    vis = [s for s in lista if (grupo == 'Todas' or s['tipo'] in GRUPOS[grupo]) and (not q or q in f'{s["titulo"]} {s["texto"]}'.lower())]
    if not vis:
        st.success('Nada pedindo atenção agora.' if not lista else 'Nenhuma situação com esse filtro.')
        return
    for s in vis:
        with st.container(border=True):
            st.markdown(f'{ICONE.get(s["tipo"], "•")} **{s["titulo"]}**' + (f'  `{s["andar"]}`' if s['andar'] else ''))
            st.caption(s['texto'])


def pagina():
    st.title('Notificações')
    st.caption('O que pede atenção agora, recalculado a cada 30 s com os dados do coletor.')
    c1, c2 = st.columns([3, 2])
    grupo = c1.segmented_control('Tipo', ['Todas'] + list(GRUPOS), default='Todas', key='not_grupo') or 'Todas'
    q = c2.text_input('Buscar', key='not_busca').strip().lower()
    conteudo(grupo, q)
