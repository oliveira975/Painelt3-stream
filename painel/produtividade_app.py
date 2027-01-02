# -*- coding: utf-8 -*-
"""Produtividade separada do painel: abre em /prod, com o menu reduzido às divisões do picking e às transações abaixo. Usado pelo Streamlit, pela web e pelo Flask.

Para acrescentar uma página, basta uma linha em PAGINAS."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, func, select

from . import config
from . import produtividade_transacao as PT
from .db import ler_manhattan
from .manhattan import ranking as R
from .manhattan.cache import guardado
from .manhattan.consultas import chave_usuario
from .models_manhattan import Activity, Item
from .produtividade_html import COR_DIV

TITULO = 'Produtividade'
# divisões do picking: (chave, nome, divisão, ícone da web, ícone do Streamlit)
PICKING = [('apparel', 'Apparel', 'APP/HDW', 'pessoas', '👕'), ('footwear', 'Footwear', 'FTW', 'pessoas', '👟'),
           ('ecommerce', 'E-commerce', 'ECOM', 'pessoas', '🛒')]


@dataclass(frozen=True)
class Pagina:
    chave: str
    nome: str
    transacao: str
    icone: str
    emoji: str
    pecas: bool = False   # True: soma a Quantity, separada em Apparel e Footwear (e o Total dos dois); False: conta as LPNs (CONTAINER_ID), cada uma uma vez


PAGINAS = [
    Pagina('ressuprimento-operador', 'Ressuprimento operador', 'Adidas_Replen_LPN', 'atualizar', '🔄'),
    Pagina('ressuprimento-mezanino', 'Ressuprimento Mezanino', 'Adidas_Putaway_LPN', 'camadas', '🏗️'),
    Pagina('auditoria', 'Auditoria', 'Adidas_Pack_oLPN', 'check', '🔍', pecas=True),
    Pagina('reversa-mezanino', 'Reversa guarda mezanino', 'Adidas_Cart_Putaway_REV_Mezz', 'carrinho', '🛻'),
    Pagina('reversa-hs', 'Reversa guarda HS', 'Putaway_MIX', 'caixa', '📦'),
]

ROTA = 'prod'   # /prod abre a primeira página
CHAVES = {ROTA} | {p[0] for p in PICKING} | {pg.chave for pg in PAGINAS}

TOTAL, APP, FTW, SEM = 'TOTAL', 'AUD_APP', 'AUD_FTW', 'SEM_CATEGORIA'
CATEGORIAS = [(TOTAL, 'Total'), (APP, 'Apparel'), (FTW, 'Footwear')]
CORES = {APP: COR_DIV['APP/HDW'], FTW: COR_DIV['FTW'], TOTAL: ('#1463c8', '#0d4fa8')}


def divisoes(pg):
    """[(chave, nome)] das divisões da página; só a Auditoria separa por categoria."""
    return CATEGORIAS if pg.pecas else [(TOTAL, pg.nome)]


def nota(pg):
    if pg.pecas:
        return (f'Soma da Quantity por operador em cada hora na transaction {pg.transacao}, separada pelo tipo do item; o Total junta Apparel e Footwear '
                '(o E-commerce entra na categoria do item).')
    return (f'LPNs por operador em cada hora na transaction {pg.transacao}. Cada LPN conta uma vez no turno, para quem bipou primeiro.')


def cartaz_kw(pg, div):
    """Os textos e a cor do cartaz desta página."""
    nome = dict(divisoes(pg))[div]
    return {'titulo': f'{pg.nome} · {nome}' if pg.pecas else pg.nome, 'sub': pg.transacao, 'cor': CORES[div],
            'unidade': 'Peças' if pg.pecas else 'LPNs', 'pessoas': 'Operadores'}


def sem_categoria(linhas):
    """Peças que não entraram em Apparel, Footwear nem no Total (item misto, vazio ou de outro tipo)."""
    return int(sum(r['pecas'] for r in linhas if r['divisao'] == SEM))


def _categoria(merch):
    return APP if merch in ('02', '03') else FTW if merch == '01' else SEM


def _divs(merch):
    """Onde a peça entra: na categoria dela e no Total (Apparel + Footwear)."""
    c = _categoria(merch)
    return (c,) if c == SEM else (TOTAL, c)


def operador_hora(pg, esc, data):
    """([{divisao, operador, hora, pecas}], horas) do turno, no formato de produtividade.tabela_div."""
    inicio, fim, _ = PT.periodo(esc, data)
    linhas = guardado(f'prod_app:{esc}:{inicio}:{pg.chave}', lambda: _ler(pg, esc, inicio, fim), PT._ttl(fim))
    return linhas, R.horas_entre(inicio, fim)


def _ler(pg, esc, inicio, fim):
    de = PT.desde(esc, inicio)
    onde = (Activity.OrgId == config.ORG, Activity.TransactionId == pg.transacao, Activity.UserId.is_not(None), Activity.UserId != '',
            Activity.ActivityDateTime >= de + timedelta(hours=3), Activity.ActivityDateTime <= fim + timedelta(hours=3))
    if pg.pecas:
        # o tipo vem de uma subconsulta (um por item), para um cadastro repetido não dobrar as peças
        tipo = (select(func.max(Item.MerchandizingType)).where(and_(Item.ItemId == Activity.ItemId, Item.ProfileId == R.PERFIL_ITEM))
                .scalar_subquery())
        stmt = select(Activity.UserId, Activity.ActivityDateTime, Activity.Quantity, tipo).where(*onde, Activity.Quantity > 0)
    else:
        stmt = select(Activity.UserId, Activity.ActivityDateTime, Activity.ContainerId).where(*onde)
    linhas = []
    with ler_manhattan() as s:
        for user, quando, *resto in s.execute(stmt.prefix_with(PT.LIMITE)):
            u, quando = chave_usuario(user), R._como_data(quando)
            if u and isinstance(quando, datetime):
                linhas.append((u, quando - timedelta(hours=3), *resto))
    linhas = PT.do_turno(linhas, esc, inicio)
    if pg.pecas:
        return PT.somar([(u, h, float(q), _divs(merch)) for u, h, q, merch in linhas])
    return PT.somar([(u, h, 1, (TOTAL,)) for u, h in _lpns_unicas(linhas)])


def _lpns_unicas(linhas):
    """[(operador, hora)] do primeiro registro de cada LPN. Registro sem LPN não dá para juntar: conta um a um."""
    vistas, out = set(), []
    for u, h, lpn in sorted(linhas, key=lambda x: (x[1], x[0])):
        lpn = (lpn or '').strip().upper()
        if lpn and lpn in vistas:
            continue
        vistas.add(lpn)
        out.append((u, h))
    return out
