# -*- coding: utf-8 -*-
"""Consultas ao banco do Manhattan — o equivalente das buscas da API REST que o Agente T3 fazia
(src/manhattan.rs: search_tasks, search_details_by_task_ids, search_activity...).

Cada função devolve uma lista de dicts com os nomes de campo da API (TaskId, SourceLocationId...), datas em
texto ISO UTC ("2026-11-06T10:41:13"), números como float. Assim a lógica de telas.py ficou igual à do agente.
"""
from datetime import datetime, timedelta
from decimal import Decimal

from sqlalchemy import and_, or_, select

from .. import config
from ..db import ler_manhattan
from ..models_manhattan import (Activity, AssignableTaskGroup, Batch, Inventory, Item, Location, Olpn,
                                OlpnDetail, Task, TaskDetail)

LOTE = 900  # itens por IN (...)

NOME_STATUS = {
    '1000': 'Created', '2000': 'Held', '3000': 'Ready For Assignment', '5000': 'Assigned',
    '7000': 'In Progress', '8000': 'Completed', '9000': 'Cancelled',
}
STATUS_EM_ABERTO = [('3000', 'Ready For Assignment'), ('5000', 'Assigned'), ('7000', 'In Progress')]


def agora_utc():
    return datetime.utcnow().replace(microsecond=0)


def agora_local():
    """Brasília (UTC-3, sem horário de verão), sem fuso."""
    return agora_utc() - timedelta(hours=3)


def iso(d):
    if d is None:
        return None
    if isinstance(d, str):
        return d
    return d.strftime('%Y-%m-%dT%H:%M:%S')


def _valor(v):
    if isinstance(v, datetime):
        return iso(v)
    if isinstance(v, Decimal):
        return float(v)
    return v


def _dict(obj, extra=None):
    d = {a.key: _valor(getattr(obj, a.key)) for a in obj.__mapper__.column_attrs}
    if 'Status' in d and d['Status'] is not None:
        d['Status'] = str(d['Status']).split('.')[0]
        d['StatusDescription'] = NOME_STATUS.get(d['Status'], d['Status'])
    if extra:
        d.update(extra)
    return d


def _lotes(ids):
    ids = [i for i in dict.fromkeys(ids) if i]
    for i in range(0, len(ids), LOTE):
        yield ids[i:i + LOTE]


def _listar(stmt):
    with ler_manhattan() as s:
        return [_dict(o) for o in s.scalars(stmt)]


def _like_prefixos(coluna, prefixos):
    return or_(*[coluna.like(p.rstrip('*').upper() + '%') for p in prefixos])


def _utc(brt):
    return brt + timedelta(hours=3)


# ---------------------------------------------------------------- Task

def tarefas(status=None, transacoes=None, dias=None, ids=None, prefixos=None, com_carrinho=False):
    """search_tasks: status (código ou lista), transação(ões), criadas nos últimos N dias, ids, prefixos (wrpick*)."""
    cond = [Task.OrgId == config.ORG]
    if status:
        cond.append(Task.Status.in_([status] if isinstance(status, str) else list(status)))
    if transacoes:
        cond.append(Task.TransactionId.in_([transacoes] if isinstance(transacoes, str) else list(transacoes)))
    if dias is not None:
        cond.append(Task.CreatedDateTime >= agora_utc() - timedelta(days=dias))
    if prefixos:
        cond.append(_like_prefixos(Task.TaskId, prefixos))
    if com_carrinho:
        cond.append(and_(Task.PickCartNumber.is_not(None), Task.PickCartNumber != ''))
    if ids is not None:
        out = []
        for lote in _lotes(ids):
            out += _listar(select(Task).where(*cond, Task.TaskId.in_(lote)))
        return out
    return _listar(select(Task).where(*cond).order_by(Task.CreatedDateTime))


def tarefas_atualizadas(status, transacao, inicio_brt, fim_brt):
    """Tarefas nesse status/transação com a última atualização (a conclusão) entre início e fim (horário local)."""
    return _listar(select(Task).where(
        Task.OrgId == config.ORG, Task.Status == status, Task.TransactionId == transacao,
        Task.UpdatedTimestamp >= _utc(inicio_brt), Task.UpdatedTimestamp <= _utc(fim_brt)))


def tarefas_por_grupos(status, grupos, dias=14):
    """search_tasks_by_groups: tarefas no status com algum desses assignable task groups."""
    sub = select(AssignableTaskGroup.TaskId).where(AssignableTaskGroup.TaskGroupId.in_(list(grupos)))
    return _listar(select(Task).where(
        Task.OrgId == config.ORG, Task.Status == status,
        Task.CreatedDateTime >= agora_utc() - timedelta(days=dias), Task.TaskId.in_(sub)))


def tarefas_byorder(status, dias=14):
    """Tarefas no status com transação *BYOrder* ou com task group do BYOrder (*BYOrder*, BY_ORD_*, BY_Multi)."""
    sub = select(AssignableTaskGroup.TaskId).where(or_(
        AssignableTaskGroup.TaskGroupId.like('%byorder%'), AssignableTaskGroup.TaskGroupId.like('BY!_ORD%', escape='!'),
        AssignableTaskGroup.TaskGroupId == 'BY_Multi'))
    return _listar(select(Task).where(
        Task.OrgId == config.ORG, Task.Status == status,
        Task.CreatedDateTime >= agora_utc() - timedelta(days=dias),
        or_(Task.TransactionId.like('%byorder%'), Task.TaskId.in_(sub))))


def tarefas_resource_batch(dias=14):
    """Ready / Assigned / In Progress com alguma linha num resource batch."""
    sub = select(TaskDetail.TaskId).where(TaskDetail.OrgId == config.ORG, TaskDetail.ResourceBatchId.is_not(None),
                                          TaskDetail.ResourceBatchId != '')
    return _listar(select(Task).where(
        Task.OrgId == config.ORG, Task.Status.in_([c for c, _ in STATUS_EM_ABERTO]),
        Task.CreatedDateTime >= agora_utc() - timedelta(days=dias), Task.TaskId.in_(sub)))


def grupos_das_tarefas(ids):
    """[{TaskId, TaskGroupId}] (view AssignableTaskGroup)."""
    out = []
    for lote in _lotes(ids):
        out += _listar(select(AssignableTaskGroup).where(AssignableTaskGroup.TaskId.in_(lote)))
    return out


# ---------------------------------------------------------------- TaskDetail

def detalhes(ids):
    out = []
    for lote in _lotes(ids):
        out += _listar(select(TaskDetail).where(TaskDetail.TaskId.in_(lote)).order_by(TaskDetail.CreatedTimestamp))
    return out


def detalhes_por_olpns(olpns):
    out = []
    for lote in _lotes(olpns):
        out += _listar(select(TaskDetail).where(TaskDetail.OlpnId.in_(lote)))
    return out


def detalhes_putwall_por_totes(totes, inicio_brt, fim_brt):
    """Linhas OBPW* (putwall) com esses totes como SourceContainerId."""
    out = []
    for lote in _lotes(totes):
        out += _listar(select(TaskDetail).where(
            TaskDetail.SourceContainerId.in_(lote), TaskDetail.TaskId.like('OBPW%'),
            TaskDetail.CreatedTimestamp >= _utc(inicio_brt), TaskDetail.CreatedTimestamp <= _utc(fim_brt)))
    return out


def detalhes_abertos_do_container(container):
    return _listar(select(TaskDetail).where(
        TaskDetail.PlannedContainerId == container, TaskDetail.Status.not_in(['8000', '9000'])))


def ultimas_picks_do_tote(tote, n=200):
    return _listar(select(TaskDetail).where(TaskDetail.PlannedContainerId == tote, TaskDetail.TaskId.like('PICK%'))
                   .order_by(TaskDetail.CreatedTimestamp.desc()).limit(n))


# ---------------------------------------------------------------- Activity Tracking

def atividades(tipo=None, transacoes=None, inicio_brt=None, fim_brt=None, container_prefixo=None, desde_pk=None):
    """search_activity: bipes do tipo/transações entre início e fim (horário local)."""
    cond = [Activity.OrgId == config.ORG]
    if tipo:
        cond.append(Activity.TransactionTypeId == tipo)
    if transacoes:
        cond.append(Activity.TransactionId.in_(list(transacoes)))
    if inicio_brt is not None:
        cond.append(Activity.ActivityDateTime >= _utc(inicio_brt))
    if fim_brt is not None:
        cond.append(Activity.ActivityDateTime <= _utc(fim_brt))
    if container_prefixo:
        cond.append(Activity.ContainerId.like(container_prefixo.rstrip('*') + '%'))
    return _listar(select(Activity).where(*cond).order_by(Activity.ActivityDateTime))


def atividades_das_tarefas(ids, inicio_brt, fim_brt, tipo='Pick'):
    out = []
    for lote in _lotes(ids):
        out += _listar(select(Activity).where(
            Activity.TransactionTypeId == tipo, Activity.TaskId.in_(lote),
            Activity.ActivityDateTime >= _utc(inicio_brt), Activity.ActivityDateTime <= _utc(fim_brt)))
    return out


def atividades_dos_containers(containers, inicio_brt, fim_brt):
    out = []
    for lote in _lotes(containers):
        out += _listar(select(Activity).where(
            Activity.ContainerId.in_(lote),
            Activity.ActivityDateTime >= _utc(inicio_brt), Activity.ActivityDateTime <= _utc(fim_brt)))
    return out


def atividades_do_endereco(local, campo, desde_brt, ate_brt, limite):
    """Activity Tracking com o endereço como origem (SourceLocationId) ou destino (TargetLocationId), mais novas primeiro."""
    coluna = Activity.SourceLocationId if campo == 'SourceLocationId' else Activity.TargetLocationId
    stmt = (select(Activity).where(coluna == local, Activity.ActivityDateTime >= _utc(desde_brt),
                                   Activity.ActivityDateTime <= _utc(ate_brt))
            .order_by(Activity.ActivityDateTime.desc()).limit(limite + 1))
    linhas = _listar(stmt)
    return linhas[:limite], len(linhas)


# ---------------------------------------------------------------- oLPN, batch, item, estoque

def olpns(ids):
    out = []
    for lote in _lotes(ids):
        out += _listar(select(Olpn).where(Olpn.OlpnId.in_(lote)))
    return out


def olpn_por_codigo(codigo):
    """oLPN pelo Cross Reference; se não achar, pelo próprio OlpnId."""
    for coluna in (Olpn.CrossReferenceLpnId, Olpn.OlpnId):
        r = _listar(select(Olpn).where(coluna == codigo).order_by(Olpn.CreatedTimestamp.desc()))
        if r:
            return r
    return []


def detalhes_do_olpn(olpn_ids):
    out = []
    for lote in _lotes(olpn_ids):
        out += _listar(select(OlpnDetail).where(OlpnDetail.OlpnId.in_(lote)))
    return out


def batches(ids):
    out = []
    for lote in _lotes(ids):
        out += _listar(select(Batch).where(Batch.BatchId.in_(lote)))
    return out


def itens(ids):
    out = []
    for lote in _lotes(ids):
        out += _listar(select(Item).where(Item.ItemId.in_(lote)))
    return out


def estoque_dos_enderecos(locais):
    """Tela Inventory por Display Location: um dict por endereço com Items[] e Inventories[] em cada item."""
    with ler_manhattan() as s:
        locs = [_dict(l) for l in s.scalars(select(Location).where(or_(Location.DisplayLocation.in_(locais), Location.LocationId.in_(locais))))]
        ids = [l['LocationId'] for l in locs]
        inv = [_dict(i) for i in s.scalars(select(Inventory).where(Inventory.LocationId.in_(ids)))] if ids else []
    por_local = {}
    for l in locs:
        por_local[l['LocationId']] = {'DisplayLocation': l['DisplayLocation'] or l['LocationId'], 'LocationId': l['LocationId'], 'Items': {}}
    for i in inv:
        loc = por_local.get(i['LocationId'])
        if not loc:
            continue
        it = loc['Items'].setdefault(i['ItemId'], {'ItemId': i['ItemId'], 'Inventories': []})
        it['Inventories'].append({
            'OnHand': i['OnHand'] or 0, 'Allocated': i['Allocated'] or 0, 'ToBeFilled': i['ToBeFilled'] or 0,
            'IlpnId': i['IlpnId'], 'InventoryTypeId': i['InventoryTypeId'], 'ProductStatusId': i['ProductStatusId'],
        })
    out = []
    for loc in por_local.values():
        loc['Items'] = list(loc['Items'].values())
        out.append(loc)
    return out


# ---------------------------------------------------------------- campos (util.rs)

def s(d, k):
    """Campo texto não vazio (None se vazio)."""
    v = d.get(k) if d else None
    if v is None:
        return None
    v = str(v) if not isinstance(v, str) else v
    return v if v != '' else None


def sv(d, k):
    v = d.get(k) if d else None
    if v is None:
        return ''
    if isinstance(v, float) and v.is_integer():
        return str(int(v))
    return str(v)


def f(d, k):
    v = d.get(k) if d else None
    try:
        return float(v) if v is not None and v != '' else 0.0
    except (TypeError, ValueError):
        return 0.0


def rnd(x):
    """round() do Python (meio pro par), igual ao agente."""
    return int(round(x))


def usuario(d, k):
    return (s(d, k) or '').split('@')[0]


def chave_usuario(u):
    return (u or '').strip().split('@')[0].lower()


ANDARES = ['MT', 'M1', 'M2', 'M3']


def e_andar(a):
    return a in ('M1', 'M2', 'M3', 'MT')


def floor_of(local):
    """'M3-104-24-B-1' -> 'M3' (PD-M3-10 também é M3); sem andar: o primeiro pedaço; vazio: SEM_LOCAL."""
    if not local:
        return 'SEM_LOCAL'
    partes = [p.strip().upper() for p in str(local).split('-')]
    for p in partes:
        if e_andar(p):
            return p
    return partes[0]


def prefixo(task_id):
    return task_id.rstrip('0123456789')


def hora_local(iso_utc):
    """'2026-11-04T01:10:05' (UTC) -> datetime em Brasília."""
    if not iso_utc:
        return None
    try:
        return datetime.strptime(str(iso_utc)[:19], '%Y-%m-%dT%H:%M:%S') - timedelta(hours=3)
    except ValueError:
        return None


def ler_iso(t):
    try:
        return datetime.strptime(str(t)[:19], '%Y-%m-%dT%H:%M:%S')
    except (TypeError, ValueError):
        return None
