# -*- coding: utf-8 -*-
"""Ranking do turno pelo Activity Tracking (Pick / Adidas_Pick_to_Cart) — port de api.rs (ranking_t3,
ranking_registros). Também a produção por hora (QUERY_HOURLY do Dashboard Produção)
e o labor plan (demanda pendente), feitos com o ORM pra rodar igual no MySQL e no SQLite do modo demo."""
import threading
import time
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta

from sqlalchemy import and_, exists, select

from .. import config
from ..db import ler_manhattan
from ..models_manhattan import Activity, Item, Order, OrderPlanRunStrategy, Task, TaskDetail
from . import consultas as m
from .consultas import agora_local, chave_usuario, floor_of, hora_local, iso, rnd, s, sv, usuario
from .telas import divisao_do_pick

DIVISOES = ['APPAREL', 'FOOTWEAR', 'ECOMMERCE']
NOME_DIV = {'APPAREL': 'APP/HDW', 'FOOTWEAR': 'FTW', 'ECOMMERCE': 'ECOM'}


@dataclass
class Registro:
    user: str
    container: str
    andar: str
    quantidade: float
    hora: datetime


def _hora(dia, h, mi=0):
    return datetime.combine(dia, datetime.min.time()).replace(hour=h, minute=mi)


def turno_t3(dia=None):
    return turno_janela(22, 6, dia, folga=8)


def turno_janela(ini_h, fim_h, dia=None, folga=0):
    """(início, fim) do turno que começa às ini_h e acaba às fim_h (passando ou não da meia-noite).
    dia = dia em que começou; sem dia, o turno atual (ou o último, fora do horário). folga: minutos depois do fim."""
    if dia is None:
        agora = agora_local()
        dia = agora.date() if agora.hour >= ini_h else (agora - timedelta(days=1)).date()
    fim_dia = dia + timedelta(days=1) if fim_h <= ini_h else dia
    return _hora(dia, ini_h), _hora(fim_dia, fim_h, folga)


def janela_dados(ini_h, fim_h, dia=None):
    """O período que conta para o turno, sem a folga da troca de tela: T1 06:00–14:59:59, T2 15:00–21:59:59,
    T3 22:00–05:59:59. O fim fica um microssegundo antes da hora cheia, para a hora do próximo turno não entrar."""
    inicio, fim = turno_janela(ini_h, fim_h, dia)
    return inicio, fim - timedelta(microseconds=1)


def horas_entre(inicio, fim):
    h, out = inicio.replace(minute=0, second=0), []
    while h < fim:
        out.append(f'{h.hour:02d}')
        h += timedelta(hours=1)
    return out


def slots_entre(inicio, fim):
    t, out = inicio.replace(minute=0 if inicio.minute < 30 else 30, second=0), []
    while t < fim:
        out.append(f'{t.hour:02d}:{t.minute:02d}')
        t += timedelta(minutes=30)
    return out


# ------------------------------------------------------------------ registros do turno (cache incremental)

_trava = threading.Lock()
_turnos = OrderedDict()  # inicio -> {'registros', 'ate', 'quando', 'final'}


def picks_do_turno(inicio, fim):
    """Bipes de Pick (Adidas_Pick_to_Cart) do período. Cada atualização só busca de novo o trecho final
    (do último lido - 2 min, os registros chegam com atraso)."""
    with _trava:
        e = _turnos.setdefault(inicio, {'registros': [], 'ate': None, 'quando': 0.0, 'final': False})
        agora = agora_local().replace(microsecond=0)
        if e['final'] or time.time() - e['quando'] < config.CACHE_S:
            return list(e['registros'])
        de = max(inicio, e['ate'] - timedelta(minutes=2)) if e['ate'] else inicio
        ate = min(fim, agora)
        if de < ate:
            rows = m.atividades('Pick', ['Adidas_Pick_to_Cart'], de, ate)
            regs = [r for r in e['registros'] if r.hora < de]
            for r in rows:
                h = hora_local(s(r, 'ActivityDateTime'))
                if h:
                    regs.append(Registro(usuario(r, 'UserId'), s(r, 'ContainerId') or '', floor_of(s(r, 'SourceLocationId')),
                                         m.f(r, 'Quantity'), h))
            e['registros'] = regs
        e['ate'] = ate
        e['quando'] = time.time()
        e['final'] = agora > fim + timedelta(minutes=5)
        while len(_turnos) > 8:
            _turnos.popitem(last=False)
        return list(e['registros'])


_andar_do_olpn = {}


def andares_dos_olpns(olpns):
    """Andar (origem da tarefa de montar, WRPICK Adidas_Pick_Cart) de cada oLPN B2B; só busca os que não conhece."""
    faltam = [o for o in olpns if o not in _andar_do_olpn]
    if faltam:
        details = m.detalhes_por_olpns(faltam)
        tasks = {sv(t, 'TaskId'): t for t in m.tarefas(ids=sorted({sv(d, 'TaskId') for d in details}))} if details else {}
        cand = defaultdict(list)
        for d in details:
            t = tasks.get(sv(d, 'TaskId'))
            if t and s(d, 'OlpnId'):
                cand[s(d, 'OlpnId')].append(t)
        for o in faltam:
            ts = sorted(cand.get(o, []), key=lambda t: (sv(t, 'TransactionId') != 'Adidas_Pick_Cart',
                                                        sv(t, 'TaskId').startswith('PICK'), sv(t, 'TaskId')))
            a = floor_of(s(ts[0], 'SourceLocationId')) if ts else None
            _andar_do_olpn[o] = a if a in ('M1', 'M2', 'M3', 'MT') else None
    return {o: _andar_do_olpn.get(o) for o in olpns}


def ranking_registros(registros, inicio, fim):
    horas = horas_entre(inicio, fim)
    primeiro_andar = OrderedDict()
    for r in sorted(registros, key=lambda r: r.hora):
        c = (r.container or '').upper()
        if c.startswith('0000'):
            primeiro_andar.setdefault(c, r.andar)
    andar_tarefa = andares_dos_olpns(list(primeiro_andar))
    andar_do_olpn = {c: andar_tarefa.get(c) or a for c, a in primeiro_andar.items()}
    pecas = {d: OrderedDict() for d in DIVISOES}
    por_hora = {d: defaultdict(float) for d in DIVISOES}
    user_hora = {d: defaultdict(lambda: defaultdict(float)) for d in DIVISOES}
    user_slot = defaultdict(lambda: defaultdict(float))
    user_ultimo = {}
    fora = 0.0
    for r in registros:
        if r.quantidade == 0:
            continue  # shortage
        c = (r.container or '').upper()
        andar = andar_do_olpn.get(c, r.andar)
        div = divisao_do_pick(r.container, andar)
        if not div or not r.user:
            fora += r.quantidade
            continue
        pecas[div][r.user] = pecas[div].get(r.user, 0) + r.quantidade
        h = f'{r.hora.hour:02d}'
        por_hora[div][h] += r.quantidade
        user_hora[div][r.user][h] += r.quantidade
        user_slot[(r.user, f"{r.hora.hour:02d}:{0 if r.hora.minute < 30 else 30:02d}")][div] += r.quantidade
        andar_bip = r.andar or andar
        u = user_ultimo.get((div, r.user))
        if u is None or r.hora >= u[0]:
            user_ultimo[(div, r.user)] = (r.hora, andar_bip)
    slots = slots_entre(inicio, fim)
    ops_slot = {d: defaultdict(int) for d in DIVISOES}
    pecas_slot = {d: defaultdict(float) for d in DIVISOES}
    for (_, slot), por_div in user_slot.items():
        for d, q in por_div.items():
            pecas_slot[d][slot] += q
        d = max(por_div.items(), key=lambda kv: (kv[1], [-ord(ch) for ch in kv[0]]))[0]
        ops_slot[d][slot] += 1
    agora = agora_local()
    divisoes = {}
    for d in DIVISOES:
        ops = sorted(pecas[d].items(), key=lambda kv: (-kv[1], kv[0]))
        divisoes[d] = {
            'total': rnd(sum(pecas[d].values())),
            'operadores': [{
                'user': u, 'pecas': rnd(q),
                'ultimo': iso(user_ultimo[(d, u)][0]) + '-03:00' if (d, u) in user_ultimo else None,
                'andar_ultimo': (user_ultimo.get((d, u)) or (None, None))[1] or None,
                'por_hora': {h: rnd(user_hora[d][u].get(h, 0)) for h in horas}} for u, q in ops],
            'por_hora': {h: rnd(por_hora[d].get(h, 0)) for h in horas},
        }
    return {
        'turno': {'inicio': iso(inicio), 'fim': iso(fim), 'em_andamento': inicio <= agora < fim},
        'divisoes': divisoes, 'horas': horas,
        'meia_hora': {d: [{'slot': sl, 'operadores': ops_slot[d].get(sl, 0), 'pecas': rnd(pecas_slot[d].get(sl, 0))} for sl in slots]
                      for d in DIVISOES},
        'sem_divisao': rnd(fora), 'olpns_b2b': len(primeiro_andar),
        'olpns_pela_tarefa': sum(1 for a in andar_tarefa.values() if a), 'registros': len(registros),
        'shortages': sum(1 for r in registros if r.quantidade == 0),
    }


def ranking_t3(dia=None):
    inicio, fim = turno_t3(dia)
    return ranking_registros(picks_do_turno(inicio, fim), inicio, fim)


def ranking_turno(ini_h, fim_h, dia=None):
    """Ranking do turno T1/T2/T3 pela regra do Dashboard Produção: a janela fixa do turno, e as peças de cada
    operador hora a hora vêm da regra do Top 10 (operador_hora), não dos bipes de Pick.
    Os bipes de Pick seguem para a meia hora, o último bip e o andar."""
    inicio, fim = janela_dados(ini_h, fim_h, dia)
    v = ranking_registros(picks_do_turno(inicio, fim), inicio, fim)
    oh = operador_hora(inicio, min(fim, agora_local()))
    horas = v['horas']
    for d in DIVISOES:
        x = v['divisoes'][d]
        ult = {chave_usuario(o['user']): o for o in x['operadores']}
        ops = []
        for u, ph in oh.get(NOME_DIV[d], {}).items():
            o = ult.get(u) or {}
            ops.append({'user': u, 'pecas': rnd(sum(ph.values())), 'ultimo': o.get('ultimo'), 'andar_ultimo': o.get('andar_ultimo'),
                        'por_hora': {h: rnd(ph.get(h, 0)) for h in horas}})
        x['operadores'] = sorted(ops, key=lambda o: (-o['pecas'], o['user']))
        x['total'] = rnd(sum(o['pecas'] for o in ops))
    v['fonte_operadores'] = 'top10_dashboard'
    return v


# ------------------------------------------------------------------ Produção por hora (QUERY_HOURLY)

TRANSACOES_FULL_CASE = ['Adidas_Full_Case_B2B', 'Adidas_Full_Case_Recall', 'Adidas_Full_Case_Cart', 'Adidas_Full_Pallet',
                        'Adidas_Full_Case_B2B_VAS', 'Pallet_COMPLETO', 'Pallet_COMPLETO_REG', 'Adidas_Full_Case_REG',
                        'Adidas_Full_Case_PHO', 'Pallet_COMPLETO_PHO']
TRANSACOES_PRODUCAO = [
    'Adidas_Pick_Cart_B2C_BYOrder_PER', 'Adidas_Pick_Cart_B2C_Per', 'Adidas_Pick_Cart_B2C', 'Adidas_Pick_Cart_PP',
    'Adidas_Chase_Pick', 'Pick to Cart', 'Adidas_Pick_Cart', 'Adidas_Pick_to_Cart', 'Adidas_Chase_Pick_Cart',
    'Adidas_Make_Cart_Pick', 'Adidas_Pick_Cart_Recall', 'Adidas_Pick_Cart_PrePack', 'Adidas_Pallet_Recall',
    'Adidas_Case_RF_Recall', 'Adidas_Pick_Cart_B2C_Bulk', 'Adidas_Pick_Cart_B2C_BYOrder', 'Adidas_Pick_Cart_B2C_BYOrder_PP',
] + TRANSACOES_FULL_CASE
ECOM_TIPOS = ('ZECO', 'PECO', 'PSAC', 'SAC')
PERFIL_ITEM = 'BR_CID000068'


def _divisao_producao(transacao, merch, order_type, bulk):
    if transacao in TRANSACOES_FULL_CASE:
        return 'Full Case'
    ecom = order_type in ECOM_TIPOS
    if merch in ('02', '03') and not ecom and order_type is not None:
        return 'APP/HDW'
    if merch == '01' and not ecom and order_type is not None:
        return 'FTW'
    if ecom:
        return 'ECOM'
    if bulk:
        return 'ECOM'
    return None


def producao_hora(inicio, fim):
    """{divisão: {hora: peças}} entre início e fim (horário local), na regra da QUERY_HOURLY do Dashboard Produção."""
    bulk = exists().where(and_(Task.TaskId == Activity.TaskId, OrderPlanRunStrategy.OrderPlanningRunId == Task.GenerationNumberId,
                               OrderPlanRunStrategy.PlanningStrategyId.like('%Bulk%')))
    stmt = (select(Activity.TransactionId, Activity.ActivityDateTime, Activity.Quantity, Item.MerchandizingType, Order.OrderType,
                   bulk.label('bulk'))
            .select_from(Activity)
            .outerjoin(Item, and_(Item.ItemId == Activity.ItemId, Item.ProfileId == PERFIL_ITEM))
            .outerjoin(Order, Order.OrderId == Activity.OrderId)
            .where(Activity.OrgId == config.ORG, Activity.TransactionId.in_(TRANSACOES_PRODUCAO), Activity.Quantity > 0,
                   Activity.ItemId != 'MIXED', Activity.ActivityDateTime >= inicio + timedelta(hours=3),
                   Activity.ActivityDateTime <= fim + timedelta(hours=3)))
    out = defaultdict(lambda: defaultdict(float))
    with ler_manhattan() as sess:
        for tr, quando, q, merch, otype, b in sess.execute(stmt):
            div = _divisao_producao(tr, merch, otype, b)
            if div and quando:
                out[div][f'{(quando - timedelta(hours=3)).hour:02d}'] += float(q or 0)
    return {d: {h: int(v) for h, v in sorted(hs.items())} for d, hs in out.items()}


# ------------------------------------------------------------------ Operador hora a hora (QUERY_TOP10)

TRANSACOES_TOP10 = [t for t in TRANSACOES_PRODUCAO if t != 'Adidas_Full_Case_B2B']


def operador_hora(inicio, fim):
    """{divisão: {operador: {hora: peças}}} entre início e fim (horário local), na regra da QUERY_TOP10 do
    Dashboard Produção (mesmas transações, divisão pelo tipo do item e do pedido, operador = USER_ID antes do @,
    em minúsculas), mas agrupada por operador e hora em vez do total do turno. Full Case fica de fora."""
    stmt = (select(Activity.UserId, Activity.TransactionId, Activity.ActivityDateTime, Activity.Quantity, Item.MerchandizingType,
                   Order.OrderType)
            .select_from(Activity)
            .outerjoin(Item, and_(Item.ItemId == Activity.ItemId, Item.ProfileId == PERFIL_ITEM))
            .outerjoin(Order, Order.OrderId == Activity.OrderId)
            .where(Activity.OrgId == config.ORG, Activity.TransactionId.in_(TRANSACOES_TOP10), Activity.Quantity > 0,
                   Activity.ItemId != 'MIXED', Activity.UserId.is_not(None), Activity.UserId != '',
                   Activity.ActivityDateTime >= inicio + timedelta(hours=3), Activity.ActivityDateTime <= fim + timedelta(hours=3)))
    out = defaultdict(lambda: defaultdict(lambda: defaultdict(float)))
    with ler_manhattan() as sess:
        for user, tr, quando, q, merch, otype in sess.execute(stmt):
            div = _divisao_producao(tr, merch, otype, False)
            u = chave_usuario(user)
            if div in ('FTW', 'APP/HDW', 'ECOM') and quando and u:
                out[div][u][f'{(quando - timedelta(hours=3)).hour:02d}'] += float(q or 0)
    return {d: {u: dict(hs) for u, hs in us.items()} for d, us in out.items()}


# ------------------------------------------------------------------ Labor plan (demanda pendente por divisão e andar)

def labor_plan():
    stmt = (select(TaskDetail.SourceLocationId, TaskDetail.Quantity, Item.MerchandizingType, Order.OrderType)
            .select_from(TaskDetail)
            .join(Task, and_(Task.TaskId == TaskDetail.TaskId, Task.OrgId == TaskDetail.OrgId))
            .join(Item, and_(Item.ItemId == TaskDetail.ItemId, Item.ProfileId == 'BR_' + config.ORG.split('_')[-1]))
            .join(Order, Order.OrderId == TaskDetail.OrderId)
            .where(Task.OrgId == config.ORG, Task.TransactionTypeId == 'Pick', Task.Status.not_in(['8000', '9000']),
                   TaskDetail.CompletedQuantity == 0, TaskDetail.OrderId.is_not(None), TaskDetail.Status.not_in(['8000', '9000'])))
    r = {'FTW': 0, 'APP/HDW': 0, 'ECOM': 0, 'FTW_MT': 0, 'FTW_M1': 0, 'APP_M2': 0, 'APP_M3': 0,
         'ECOM_MT': 0, 'ECOM_M1': 0, 'ECOM_M2': 0, 'ECOM_M3': 0}
    with ler_manhattan() as sess:
        for loc, q, merch, otype in sess.execute(stmt):
            q = int(q or 0)
            andar = (loc or '')[:2].upper()
            if otype in ('ZECO', 'PECO'):
                r['ECOM'] += q
                if f'ECOM_{andar}' in r:
                    r[f'ECOM_{andar}'] += q
            elif merch in ('02', '03'):
                r['APP/HDW'] += q
                if f'APP_{andar}' in r:
                    r[f'APP_{andar}'] += q
            elif merch == '01':
                r['FTW'] += q
                if f'FTW_{andar}' in r:
                    r[f'FTW_{andar}'] += q
    return r
