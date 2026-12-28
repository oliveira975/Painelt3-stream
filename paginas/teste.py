# -*- coding: utf-8 -*-
"""Teste: a efetividade do operador, ainda em avaliação, e a conferência do ponto no banco.

Confere se o banco tem o que a visão de efetividade do colaborador precisa: o ponto do Labor (lmc_employee_day),
os eventos com tempo-padrão (lmc_event_summary_header) e as bipagens (tsk_activity_tracking). Só leitura."""

import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import config, servico
from painel.turno import ESCALAS

from . import comum, produtividade_html

from painel.efetividade import diagnostico_linhas, rodar as _rodar
from painel.produtividade import NOTA_EFET, SEM_EFET, com_efetividade, efetividade, tabela_div


def rodar(dias):
    barra = st.progress(0.0)
    r = _rodar(dias, barra.progress)
    barra.empty()
    return r


def diagnostico(d):
    return pd.DataFrame(diagnostico_linhas(d), columns=['', 'Parte da visão', 'Resultado'])


def pagina():
    esc = comum.escala()
    st.title('Teste: efetividade do operador')
    datas = servico.turnos_gravados(esc, 30)
    atual = comum.estado().get('turno')
    if atual and atual not in datas:
        datas = [atual] + datas
    if datas:
        c1, c2 = st.columns([1, 2])
        data = c1.selectbox('Turno', datas, format_func=lambda d: f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == atual else ''),
                            key=f'teste_data_{esc}')
        so = c2.radio('Mostrar', ['Todos', 'Top 10', 'Top 20'], horizontal=True, key='teste_top')
        mh = servico.manhattan_hora(esc, data)
        efet = efetividade(mh, servico.tempo_operador(esc, data), esc, data)
        divs = ['APP/HDW', 'FTW', 'ECOM']
        for aba, div in zip(st.tabs([C.NOME[d] for d in divs]), divs):
            with aba:
                todos = com_efetividade(tabela_div(div, mh, ESCALAS[esc]['horas']), efet)
                if todos is None:
                    st.caption('Sem dados deste turno.')
                    continue
                df = todos if so == 'Todos' else todos.head(int(so[4:]))
                produtividade_html.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}')
                st.caption(NOTA_EFET if 'Efetividade %' in df.columns else SEM_EFET)
                comum.baixar_csv(df, f'efetividade_{div.replace("/", "-")}_{data}')
    else:
        st.info('Nenhum turno gravado ainda.')
    st.divider()
    conferir()


def conferir():
    comum.titulo('Conferir ponto e tempo-padrão no banco',
                 'Confere se o banco tem o que a visão de efetividade do colaborador precisa: ponto, tempo-padrão e bipagens. '
                 'Só leitura; cada consulta tem limite de 1 minuto.')
    if config.DEMO:
        st.info('No modo demo não há as tabelas do Labor. Rode esta tela com o banco do Manhattan.')
        return
    c1, c2 = st.columns([1, 3], vertical_alignment='bottom')
    dias = c1.number_input('Últimos (dias)', 1, 7, value=1, help='Comece com 1 dia: a tabela de bipagens é grande.')
    if c2.button('Verificar', type='primary'):
        st.session_state['efet_res'] = rodar(int(dias))
    r = st.session_state.get('efet_res')
    if not r:
        st.caption('Clique em **Verificar**. Nada é gravado no banco.')
        return
    d = r['dados']
    st.caption(f"Verificado às {r['em']} · últimos {r['dias']} dia(s) · ORG {config.ORG} · horários em UTC, como no banco")

    st.markdown('#### Resultado')
    comum.tabela(diagnostico(d))
    st.markdown('#### Consultas')
    comum.tabela(r['tempos'])
    for k, titulo in [('ponto', 'Ponto (resumo)'), ('ponto_amostra', 'Ponto: últimos registros'), ('eventos', 'Eventos do Labor (resumo)'),
                      ('eventos_tipo', 'Eventos do Labor por tipo'), ('ativ_labor', 'Atividades do Labor'), ('bipagens', 'Bipagens por tipo de transação')]:
        if d.get(k):
            st.markdown(f'#### {titulo}')
            comum.tabela(d[k])
    st.caption('Mande uma captura desta tela (ou o CSV abaixo) para definir a visão de efetividade com o que existe no banco.')
    todas = pd.concat([pd.DataFrame(d[k]).assign(consulta=k) for k in d if d.get(k) and k not in ('u_ponto', 'u_bip')], ignore_index=True) \
        if any(d.get(k) for k in d) else None
    if todas is not None:
        comum.baixar_csv(todas, 'conferir_efetividade')
