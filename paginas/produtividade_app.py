# -*- coding: utf-8 -*-
"""App só de Produtividade: as páginas do menu (divisões do picking e transações de painel/produtividade_app.py)."""
import streamlit as st

from painel import produtividade_app as PA
from painel import produtividade_transacao as PT
from painel.produtividade import tabela_div

from . import comum, produtividade, produtividade_html


@st.fragment(run_every=60)
def _transacao(pg):
    esc = comum.escala()
    st.title(pg.nome)
    st.caption(PA.nota(pg))
    datas = PT.datas(esc)
    c1, c2 = st.columns([1, 2])
    data = c1.selectbox('Turno', datas, format_func=lambda d: f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == datas[0] else ''),
                        key=f'pa_data_{pg.chave}_{esc}')
    so = c2.radio('Mostrar', ['Todos', 'Top 10', 'Top 20'], horizontal=True, key=f'pa_top_{pg.chave}')
    try:
        with st.spinner('Lendo o banco…'):
            linhas, horas = PA.operador_hora(pg, esc, data)
    except Exception as e:  # noqa: BLE001
        st.error(f'Erro ao consultar o banco: {e}')
        return
    divs = PA.divisoes(pg)
    for aba, (div, nome) in zip(st.tabs([n for _, n in divs]) if len(divs) > 1 else [st.container()], divs):
        with aba:
            todos = tabela_div(div, linhas, horas)
            if todos is None:
                st.info('Nenhum registro desta transaction neste turno.')
                continue
            df = todos if so == 'Todos' else todos.head(int(so[4:]))
            produtividade_html.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}', **PA.cartaz_kw(pg, div))
            comum.baixar_csv(df, f'{pg.chave}_{nome.lower()}_{data}' if pg.pecas else f'{pg.chave}_{data}')
    fora = PA.sem_categoria(linhas)
    if fora:
        st.caption(f'{fora} peças sem categoria (item misto ou sem tipo no cadastro) não entram em Apparel, Footwear nem no Total.')


def paginas(inicio):
    """O menu: {'PRODUTIVIDADE': [st.Page, ...]}. inicio: a página do endereço sem rota (a do painel), escondida, para
    Apparel ter endereço próprio e recarregar a tela não sair da Produtividade."""
    def picking(div, nome):
        return lambda: produtividade.pagina_divisao(div, nome)

    def transacao(pg):
        return lambda: _transacao(pg)
    itens = [st.Page(picking(div, nome), title=nome, icon=emoji, url_path=chave) for chave, nome, div, _, emoji in PA.PICKING]
    itens += [st.Page(transacao(pg), title=pg.nome, icon=pg.emoji, url_path=pg.chave) for pg in PA.PAGINAS]
    primeira = itens[0]
    rota = st.Page(lambda: st.switch_page(primeira), title=PA.TITULO, url_path=PA.ROTA, visibility='hidden')
    return {'PRODUTIVIDADE': itens + [rota, inicio]}
