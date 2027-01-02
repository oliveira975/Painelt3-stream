# -*- coding: utf-8 -*-
"""Produtividade hora a hora por operador (banco), com as faixas de cor do Power BI. Colar a tabela do Power BI
acerta o Top 10 hora a hora (e guarda no histórico)."""

import streamlit as st

from painel import calculos as C
from painel import servico
from painel.turno import ESCALAS

from . import comum, produtividade_html

from painel.produtividade import ESCURO, FAIXAS  # noqa: F401


def tema_escuro():
    try:
        return st.context.theme.type == 'dark'
    except Exception:  # noqa: BLE001
        return False


def cor(div, v, escuro=False):
    if not isinstance(v, (int, float)) or v <= 0:
        return ''
    for mn, mx, c, _ in FAIXAS[div]:
        if v >= mn and (mx is None or v <= mx):
            return f'background-color: {ESCURO[c]}; color: #f1f3f6' if escuro else f'background-color: {c}; color: #1d2433'
    return ''


from painel.produtividade import (NOTA_EFET, SEM_EFET, SO_EFET, com_efetividade, efetividade, ler_power_bi,  # noqa: F401
                                   tabela_div)


@st.fragment(run_every=60)
def pagina_divisao(div, nome):
    """Uma divisão só, com a efetividade e sem a colagem do Power BI (/prod)."""
    _cartazes([div], nome, com_efet=True)


def pagina():
    turno = _cartazes(['APP/HDW', 'FTW', 'ECOM'], 'Produtividade')
    if turno:
        _power_bi(*turno)


def _cartazes(divs, nome, com_efet=False):
    """O cartaz de cada divisão. Devolve (turno, data), ou None sem turno gravado."""
    esc = comum.escala()
    st.title(nome)
    st.caption('Peças por operador em cada hora (Activity Tracking gravado pelo coletor), no cartaz do site. Símbolos pelas faixas '
               'do Power BI: ◆ abaixo · ▲ perto · ● verde na meta · ● preto acima.')
    datas = servico.turnos_gravados(esc, 30)
    atual = comum.estado().get('turno')
    if atual and atual not in datas:
        datas = [atual] + datas
    if not datas:
        st.info('Nenhum turno gravado ainda.')
        return None
    c1, c2 = st.columns([1, 2])
    data = c1.selectbox('Turno', datas, format_func=lambda d: f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == atual else ''))
    so = c2.radio('Mostrar', ['Todos', 'Top 10', 'Top 20'], horizontal=True)
    so_top = {'Todos': 0, 'Top 10': 10, 'Top 20': 20}[so]
    horas = ESCALAS[esc]['horas']
    mh = servico.manhattan_hora(esc, data)
    efet = efetividade(mh, servico.tempo_operador(esc, data), esc, data) if com_efet else {}
    prod = {}
    for r in servico.producao_hora(esc, data):
        prod.setdefault(r['divisao'], {})[r['hora']] = r['pecas']

    abas = st.tabs([C.NOME[d] for d in divs]) if len(divs) > 1 else [st.container()]
    for aba, div in zip(abas, divs):
        with aba:
            todos = com_efetividade(tabela_div(div, mh, horas), efet, SO_EFET)
            if todos is None:
                st.caption('Sem dados deste turno.')
                continue
            df = todos.head(so_top) if so_top else todos
            # cartaz como no site: resumo, legenda das faixas, ranking com medalhas e o Total em preto
            produtividade_html.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}')
            if com_efet:
                st.caption(NOTA_EFET if SO_EFET[0] in df.columns else SEM_EFET)
            tot_div = sum((prod.get(div) or {}).values())
            if tot_div:
                st.caption(f'Peças da divisão no hora a hora do turno: {C.fmt(tot_div)} (a soma dos operadores acima pode diferir).')
            comum.baixar_csv(df, f'produtividade_{div.replace("/", "-")}_{data}.csv')
    return esc, data


def _power_bi(esc, data):
    with st.expander('Colar a tabela do Power BI (acerta o Top 10 hora a hora)'):
        st.caption('No Power BI, Ctrl+C na matriz "Produtividade Picking" e cole aqui. Os 10 maiores viram o Top 10 hora a hora deste turno '
                   'e a tabela fica guardada no histórico.')
        div = st.selectbox('Divisão', ['APP/HDW', 'FTW', 'ECOM'], format_func=lambda d: C.NOME[d], key='prod_div')
        txt = st.text_area('Tabela', height=180, key='prod_txt')
        if st.button('Ajustar o Top 10', type='primary', disabled=not txt.strip()):
            lido = ler_power_bi(txt)
            if not lido:
                st.error('Não reconheci a tabela: precisa da linha de cabeçalho com as horas e a coluna Total.')
            else:
                try:
                    r = servico.sincronizar_produtividade(esc, div, data, lido['horas'], lido['linhas'])
                    msg = f'✔ Top 10 hora a hora = Top 10 da tabela ({r["ajustados"]} operadores)'
                    if r['nao_achados']:
                        msg += ' · saíram da grade: ' + ', '.join(r['nao_achados'])
                    st.success(msg)
                    comum.limpar_cache()
                except servico.ErroEntrada as e:
                    st.error(str(e))
