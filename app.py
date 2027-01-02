# -*- coding: utf-8 -*-
"""Painel T3 em Streamlit.

    streamlit run app.py                 banco do Manhattan (precisa do .env; veja o README)
    http://localhost:8501/prod           só as telas de Produtividade, com o menu delas
    set PAINEL_DEMO=1 && streamlit run app.py    dados de exemplo, sem banco

O coletor roda dentro do processo do Streamlit (uma vez só, em segundo plano): a cada minuto lê o
Manhattan e grava no SQLite local (pasta dados/). As páginas só leem o que está gravado.
"""
import os
import sys

import streamlit as st

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

try:
    from painel import config  # noqa: E402
    from painel.db import local  # noqa: E402
    from painel.models_local import BaseLocal  # noqa: E402
    from painel import produtividade_app as PA  # noqa: E402
    # o endereço que abriu a sessão decide o menu: /prod (ou uma página dela) mostra só a Produtividade
    if '_so_prod' not in st.session_state:
        st.session_state['_so_prod'] = (st.context.url or '').rstrip('/').rsplit('/', 1)[-1] in PA.CHAVES
    SO_PROD = st.session_state['_so_prod']
    st.set_page_config(page_title='Produtividade' if SO_PROD else 'Painel T3', page_icon='👷' if SO_PROD else '📦', layout='wide')
except RuntimeError as e:  # .env faltando ou incompleto
    st.error(f'Configuração do banco: {e}')
    st.info('Copie o arquivo .env.example para .env e preencha os dados do banco, ou rode em modo demo (PAINEL_DEMO=1).')
    st.stop()


@st.cache_resource(show_spinner='Preparando o painel…')
def iniciar():
    """Uma vez por processo: cria as tabelas locais, os dados de exemplo (demo) e liga o coletor."""
    BaseLocal.metadata.create_all(local)
    if config.DEMO:
        from painel.demo import semear
        semear.garantir()
    if os.environ.get('PAINEL_SEM_COLETOR') != '1':
        from painel.servicos import coletor
        coletor.iniciar()
    from painel.servicos import ciclos
    ciclos.iniciar()
    return True


iniciar()

from paginas import comum  # noqa: E402
from paginas import (analise, andares, b2b_assigned, batches, byorder, caixas, consolidacao,  # noqa: E402
                     container, enderecos, liberadas, meta, multinivel, notificacoes, pick_cart, prioridades, produtividade,
                     produtividade_app, produtividade_transacao, ranking, rastreio,
                     resource_batch, teste, visao_geral, wr_ready)

P = st.Page
paginas = st.navigation(produtividade_app.paginas(P(visao_geral.pagina, title='Visão geral', url_path='inicio', default=True, visibility='hidden')) if SO_PROD else {
    'Painel': [
        P(visao_geral.pagina, title='Visão geral', icon='🏠', url_path='inicio', default=True),
        P(notificacoes.pagina, title='Notificações', icon='🔔', url_path='notificacoes'),
    ],
    'Análise': [
        P(ranking.pagina, title='Ranking Top 10', icon='🏆', url_path='ranking'),
        P(analise.pagina, title='Análise', icon='📊', url_path='analise'),
        P(produtividade.pagina, title='Produtividade', icon='👷', url_path='produtividade'),
        P(andares.pagina, title='Pickers por andar', icon='🧭', url_path='andares'),
        P(prioridades.pagina, title='Prioridades', icon='⭐', url_path='prioridades'),
    ],
    'Ferramentas': [
        P(container.pagina, title='Container', icon='🔎', url_path='container'),
        P(multinivel.pagina, title='Multinível', icon='🪜', url_path='multinivel'),
        P(enderecos.pagina, title='Endereços', icon='📍', url_path='enderecos'),
        P(caixas.pagina, title='Caixas', icon='📦', url_path='caixas'),
    ],
    'Monitoramento': [
        P(liberadas.pagina, title='Liberadas E-com', icon='🛒', url_path='liberadas'),
        P(pick_cart.pagina, title='Pick cart', icon='🛻', url_path='pickcart'),
        P(byorder.pagina_byorder, title='BY ORDER', icon='🧾', url_path='byorder'),
        P(byorder.pagina_persona, title='Persona', icon='🎨', url_path='persona'),
        P(b2b_assigned.pagina, title='B2B Assigned', icon='📋', url_path='b2bassigned'),
    ],
    'Putwall': [
        P(resource_batch.pagina, title='Resource batch', icon='🧺', url_path='batch'),
        P(batches.pagina, title='Batchs', icon='🗂️', url_path='batches'),
        P(consolidacao.pagina, title='Consolidação', icon='🧩', url_path='consolidacao'),
        P(wr_ready.pagina, title='WRPICK Ready', icon='✅', url_path='wrready'),
        P(rastreio.pagina, title='Rastreio de tote', icon='🛰️', url_path='rastreio'),
    ],
    'Configurar': [
        P(meta.pagina, title='Meta do turno', icon='⚙️', url_path='meta'),
        P(teste.pagina, title='Teste', icon='🧪', url_path='teste'),
        P(produtividade_transacao.pagina, title='Produtividade por transação', icon='⏱️', url_path='produtividade-transacao'),
    ],
})

st.html(f'<style>{comum.css_responsivo()}</style>')  # tablet e celular
comum.barra_lateral()
paginas.run()
