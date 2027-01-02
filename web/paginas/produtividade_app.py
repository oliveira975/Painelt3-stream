# -*- coding: utf-8 -*-
"""App só de Produtividade: as divisões do picking e as transações de painel/produtividade_app.py, uma tela para cada."""
from painel import produtividade as PD
from painel import produtividade_app as PA
from painel import produtividade_html as PH
from painel import produtividade_transacao as PT

from .. import blocos as B
from . import tela
from .analise import MOSTRAR, linhas_cores, tela_produtividade


def _transacao(p, pg):
    datas = PT.datas(p.esc)
    ops_data = [(d, f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == datas[0] else '')) for d in datas]
    data = B.escolha(p.q, 'data', ops_data, datas[0])
    divs = PA.divisoes(pg)
    div = B.escolha(p.q, 'div', divs, divs[0][0])
    so = B.escolha(p.q, 'top', MOSTRAR, 'Todos')
    filtros = [B.f_select('data', ops_data, data, 'Turno')] + ([B.f_seg('div', divs, div)] if len(divs) > 1 else []) + \
        [B.f_seg('top', MOSTRAR, so)]
    blocos = [B.nota(PA.nota(pg))]
    try:
        linhas, horas = PA.operador_hora(pg, p.esc, data)
    except Exception as e:  # noqa: BLE001
        return {'filtros': filtros, 'blocos': blocos + [B.aviso(f'Erro ao consultar o banco: {e}', 'ruim')]}
    todos = PD.tabela_div(div, linhas, horas)
    if todos is None:
        blocos.append(B.aviso('Nenhum registro desta transaction neste turno.'))
    else:
        df = todos if so == 'Todos' else todos.head(int(so))
        csv = f'{pg.chave}_{dict(divs)[div].lower()}_{data}' if pg.pecas else f'{pg.chave}_{data}'
        blocos += [B.html(PH.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}', **PA.cartaz_kw(pg, div))),
                   B.detalhes('Tabela (exportar CSV)', B.tabela(linhas_cores(div, df), csv=csv, compacta=True), id='pa_tabela')]
    fora = PA.sem_categoria(linhas)
    if fora:
        blocos.append(B.nota(f'{fora} peças sem categoria (item misto ou sem tipo no cadastro) não entram em Apparel, Footwear nem no Total.'))
    return {'filtros': filtros, 'blocos': blocos}


for _chave, _nome, _div, _, _ in PA.PICKING:
    tela(_chave, _nome, cada=60)(lambda p, d=_div: tela_produtividade(p, d))
for _pg in PA.PAGINAS:
    tela(_pg.chave, _pg.nome, cada=60, coletor=False)(lambda p, pg=_pg: _transacao(p, pg))
