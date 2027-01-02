# -*- coding: utf-8 -*-
"""Produtividade por transação: a mesma conta da Produtividade (peças por operador em cada hora), mas de uma TRANSACTION_ID
escolhida na tela. Consulta o Activity Tracking na hora, só leitura. Usado pelo Streamlit e pela web."""
from datetime import datetime, timedelta

from sqlalchemy import and_, func, select

from . import config
from .db import ler_manhattan
from .manhattan import ranking as R
from .manhattan.cache import guardado
from .manhattan.consultas import agora_local, chave_usuario
from .models_manhattan import Activity, Item, Order
from .turno import CLASSE_DESDE, ESCALAS, classe_do_minuto, conta_no_turno, turno_atual

PADRAO = 'Adidas_Pick_to_Cart'
TODAS = 'TODAS'   # sem separar por divisão: transação sem pedido (ex.: putaway) só aparece aqui
DIVISOES = [(TODAS, 'Todas'), ('APP/HDW', 'Apparel'), ('FTW', 'Footwear'), ('ECOM', 'E-commerce')]
HORAS = [('', 'Do turno')] + [(f'{h % 24:02d}', f'{h % 24:02d}h') for h in range(6, 30)]   # o dia vai das 06h às 06h
LIMITE = '/*+ MAX_EXECUTION_TIME(60000) */'   # nenhuma consulta desta tela passa de 1 min


def datas(esc, n=30):
    """O turno atual (ou o último) e os n anteriores."""
    d = datetime.strptime(turno_atual(esc), '%Y-%m-%d')
    return [(d - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(n + 1)]


def _janela(esc, data):
    e = ESCALAS[esc]
    return R.janela_dados(e['inicio'], e['fim'], datetime.strptime(data, '%Y-%m-%d').date(), e.get('ini_min', 0))


def periodo(esc, data, das='', ate=''):
    """(início, fim, livre). Sem horário escolhido é o turno, com a separação de pessoas dele. Com horário (livre), ele
    vale no lugar do turno e conta todo mundo. Antes das 06h é a madrugada do dia seguinte: 19 até 06, 00 até 06."""
    inicio, fim = _janela(esc, data)
    if not das and not ate:
        return inicio, fim, False
    if das:
        h = int(das)
        inicio = datetime.strptime(data, '%Y-%m-%d') + timedelta(hours=h if h >= 6 else h + 24)
    h = int(ate) if ate else ESCALAS[esc]['fim']
    fim = inicio.replace(hour=h, minute=0, second=0, microsecond=0)
    if fim <= inicio:
        fim += timedelta(days=1)
    return inicio, fim - timedelta(microseconds=1), True


def rotulo(inicio, fim):
    """'19:00–06:00'."""
    return f'{inicio:%H:%M}–{fim + timedelta(microseconds=1):%H:%M}'


def sem_pecas(inicio):
    if inicio > agora_local():
        return 'Este horário ainda não começou nesse dia. Escolha o dia anterior.'
    return 'Esta transaction não teve peças neste período.'


def _ttl(fim):
    return 900 if fim < agora_local() - timedelta(hours=1) else None   # turno encerrado não muda mais


def _filtros(inicio, fim):
    return (Activity.OrgId == config.ORG, Activity.Quantity > 0, Activity.ItemId != 'MIXED', Activity.UserId.is_not(None),
            Activity.UserId != '', Activity.ActivityDateTime >= inicio + timedelta(hours=3),
            Activity.ActivityDateTime <= fim + timedelta(hours=3))


def transacoes(data):
    """Todas as transações do dia em qualquer turno (06h às 06h: T1, T2, T3 e Marshall), com ou sem peças; as com mais
    peças primeiro."""
    inicio = datetime.strptime(data, '%Y-%m-%d') + timedelta(hours=6)
    fim = inicio + timedelta(days=1)

    def ler():
        stmt = (select(Activity.TransactionId).prefix_with(LIMITE)
                .where(Activity.OrgId == config.ORG, Activity.TransactionId.is_not(None), Activity.TransactionId != '',
                       Activity.ActivityDateTime >= inicio + timedelta(hours=3), Activity.ActivityDateTime < fim + timedelta(hours=3))
                .group_by(Activity.TransactionId)
                .order_by(func.sum(func.coalesce(Activity.Quantity, 0)).desc(), Activity.TransactionId))
        with ler_manhattan() as s:
            return list(s.scalars(stmt))
    return guardado(f'prod_transacoes:{data}', ler, _ttl(fim))


def opcoes(lista, escolhida=''):
    """(opções, valor): a escolhida continua na lista mesmo se não teve no dia; sem escolha, a do picking ou a maior."""
    if escolhida:
        return (lista if escolhida in lista else [escolhida] + lista), escolhida
    return lista, PADRAO if PADRAO in lista else (lista[0] if lista else '')


def operador_hora(esc, data, transacao, das='', ate=''):
    """[{divisao, operador, hora, pecas}] no formato de servico.manhattan_hora; cada peça entra em TODAS e, quando o
    item e o pedido dizem qual é, na divisão dela."""
    inicio, fim, livre = periodo(esc, data, das, ate)
    quem = 'todos' if livre else esc
    return guardado(f'prod_transacao:{quem}:{inicio}:{fim}:{transacao}', lambda: _ler(quem, inicio, fim, transacao), _ttl(fim))


def _separa(esc):
    return esc in ('T2', 'T3', 'MARSHALL')


def desde(esc, inicio):
    """De quando ler: para saber de qual turno é cada pessoa, precisa da primeira coleta dela desde as 15h."""
    base = datetime.combine(inicio.date(), datetime.min.time())
    return min(inicio, base + timedelta(minutes=CLASSE_DESDE)) if _separa(esc) else inicio


def _ler(esc, inicio, fim, transacao):
    de = desde(esc, inicio)
    stmt = (select(Activity.UserId, Activity.ActivityDateTime, Activity.Quantity, Item.MerchandizingType, Order.OrderType)
            .prefix_with(LIMITE).select_from(Activity)
            .outerjoin(Item, and_(Item.ItemId == Activity.ItemId, Item.ProfileId == R.PERFIL_ITEM))
            .outerjoin(Order, Order.OrderId == Activity.OrderId)
            .where(*_filtros(de, fim), Activity.TransactionId == transacao))
    linhas = []
    with ler_manhattan() as s:
        for user, quando, q, merch, otype in s.execute(stmt):
            u, quando = chave_usuario(user), R._como_data(quando)
            if u and quando:
                div = R._divisao_producao('', merch, otype, False)
                linhas.append((u, quando - timedelta(hours=3), float(q or 0), (TODAS, div) if div else (TODAS,)))
    return somar(do_turno(linhas, esc, inicio))


def do_turno(linhas, esc, inicio):
    """Só as linhas que contam para o turno. linhas: [(operador, hora local, ...)], lidas a partir de desde()."""
    base = datetime.combine(inicio.date(), datetime.min.time())
    separa = _separa(esc)
    minuto = lambda h: int((h - base).total_seconds() // 60)  # noqa: E731
    classes = {}
    if separa:
        for u, h, *_ in sorted(linhas, key=lambda x: x[1]):
            classes.setdefault(u, classe_do_minuto(minuto(h)))
        classes.update(R.classes_operadores(inicio.date()))   # quem também separou: vale a regra da Produtividade
    return [x for x in linhas if x[1] >= inicio and (not separa or conta_no_turno(esc, classes[x[0]], minuto(x[1])))]


def somar(linhas):
    """Soma por divisão, operador e hora. linhas: [(operador, hora local, quantidade, divisões)]."""
    soma = {}
    for u, h, q, divs in linhas:
        for d in divs:
            k = (d, u, f'{h.hour:02d}')
            soma[k] = soma.get(k, 0) + q
    return [{'divisao': d, 'operador': u, 'hora': h, 'pecas': q} for (d, u, h), q in soma.items()]
