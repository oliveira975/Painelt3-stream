# -*- coding: utf-8 -*-
"""As "fotos" que o Agente T3 mandava pro site (t3_painel), calculadas direto do banco.

Port de E:\\webscraping\\agente-t3-rust\\src\\api.rs (para_montar, container_size, em_progresso, b2b_assigned,
b2b_prioridade, resource_batch, pick_cart, extras_ecom, totes_batch...). Mesmo JSON de saída: o front usa igual.
"""
import json
import os
import threading
from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta

from .. import config
from . import consultas as m
from .cache import guardado
from .consultas import (ANDARES, STATUS_EM_ABERTO, e_andar, f, floor_of, hora_local, iso, ler_iso, rnd, s, sv,
                        usuario, chave_usuario, agora_local)

STATUS_READY = '3000'
STATUS_HELD = '2000'
STATUS_ASSIGNED = '5000'
STATUS_IN_PROGRESS = '7000'
TRANSACOES_PICKING = ['Adidas_Pick_to_Cart', 'Adidas_Pick_Cart', 'Adidas_Pick_Cart_B2C', 'Adidas_Pick_Cart_PP']
PERSONA_TRANSACOES = ['Adidas_Pick_Cart_B2C_Per', 'Adidas_Pick_Cart_B2C_Per_M', 'Adidas_Pick_Cart_B2C_BYOrder_PER']
BYORDER_TRANSACOES = ['Adidas_Pick_Cart_B2C_BYOrder', 'Adidas_Pick_Cart_B2C_BYOrder_PP']
# carrinhos (em progresso / pick cart): as transações de picking + as do BYOrder (o carrinho pode ficar com a transação dele)
TRANSACOES_CARRINHO = TRANSACOES_PICKING + BYORDER_TRANSACOES
USUARIO_PUTWALL = 'srv_br5078mhemawmamslmp1api'


def agora_iso():
    return agora_local().strftime('%Y-%m-%dT%H:%M:%S') + '-03:00'


# (nome, transações, prefixos de id, task groups) — os filtros salvos "para montar" do Manhattan
def _t(nome, transacoes=(), prefixos=None, grupos=()):
    return {'nome': nome, 'transacoes': list(transacoes), 'prefixos': prefixos, 'grupos': list(grupos)}


PADRAO = [_t('B2B', ['Adidas_Pick_Cart']), _t('B2C', ['Adidas_Pick_Cart_B2C'], ['wrpick*']), _t('PP', ['Adidas_Pick_Cart_PP'], ['wrpick*'])]
BYORDER = [_t('BYORDER', grupos=['B2C_MZ1R_BYOrder', 'B2C_MZ2R_BYOrder', 'B2C_MZ3R_BYOrder', 'B2C_MZTR_BYOrder']),
           _t('BYORDER Multinível', grupos=['BY_ORD_M2_MULTI', 'BY_ORD_M3_MULTI', 'BY_Multi'])]
ALPAR = [_t('ALPAR', ['Adidas_Pick_Cart_PrePack', 'Adidas_Pick_Cart_Alpar'])]
B2B_GRUPO = [_t('B2B', grupos=['MZ1R', 'Pass_M1', 'MZ2R', 'MZ3R', 'Pass_M3', 'MZTR']),
             _t('ALPAR', grupos=['MZ1R_Alpar', 'Pass_M1_Alpar', 'MZ2R_Alpar', 'MZ3R_Alpar', 'Pass_M3_Alpar', 'MZTR_Alpar'])]
PERSONA = [_t('Persona', PERSONA_TRANSACOES, grupos=['PERSO']), _t('Persona Multinível', grupos=['PERSO_Multi'])]
HELD = [_t('B2B', ['Adidas_Pick_Cart']), _t('B2C', ['Adidas_Pick_Cart_B2C'], ['wrpick*']), _t('PP', ['Adidas_Pick_Cart_PP'], ['wrpick*']),
        _t('BYORDER', grupos=['B2C_MZ1R_BYOrder', 'B2C_MZ2R_BYOrder', 'B2C_MZ3R_BYOrder', 'B2C_MZTR_BYOrder',
                              'BY_ORD_M2_MULTI', 'BY_ORD_M3_MULTI', 'BY_Multi'])]
SAC = [_t('SAC', grupos=['SAC'])]
GRUPOS = {'padrao': PADRAO, 'byorder': BYORDER, 'alpar': ALPAR, 'b2bgrupo': B2B_GRUPO, 'persona': PERSONA, 'held': HELD, 'sac': SAC}


def e_persona(transacao):
    return (transacao or '').lower() in [t.lower() for t in PERSONA_TRANSACOES]


def e_byorder_transacao(transacao):
    return 'byorder' in (transacao or '').lower() and not e_persona(transacao)


def e_byorder_grupo(grupo):
    """Task group / resource group do BYOrder: *BYOrder*, BY_ORD_* (multinível) e BY_Multi."""
    g = (grupo or '').lower()
    return 'byorder' in g or g.startswith('by_ord') or g == 'by_multi'


def lado_da_transacao(tr):
    if tr in BYORDER_TRANSACOES:
        return 'B2C'
    return {'Adidas_Pick_Cart': 'B2B', 'Adidas_Pick_Cart_B2C': 'B2C', 'Adidas_Pick_Cart_PP': 'B2C'}.get(tr)


def divisao_do_pick(container, andar):
    """Container 0000...: M2/M3 = APPAREL, M1/MT = FOOTWEAR. Container T... = ECOMMERCE."""
    c = (container or '').upper()
    if c.startswith('0000'):
        return {'M2': 'APPAREL', 'M3': 'APPAREL', 'M1': 'FOOTWEAR', 'MT': 'FOOTWEAR'}.get(andar)
    if c.startswith('T'):
        return 'ECOMMERCE'
    return None


def lado_da_linha(d, t):
    """APPAREL / FOOTWEAR / B2C de uma linha de PICK: pelo tote planejado e o andar; sem tote, pela transação."""
    andar = floor_of(s(d, 'SourceLocationId'))
    div = divisao_do_pick(s(d, 'PlannedContainerId'), andar)
    if div is None:
        lado = lado_da_transacao(sv(t, 'TransactionId'))
        if lado == 'B2C':
            div = 'ECOMMERCE'
        elif lado == 'B2B':
            div = {'M2': 'APPAREL', 'M3': 'APPAREL', 'M1': 'FOOTWEAR', 'MT': 'FOOTWEAR'}.get(andar)
    return 'B2C' if div == 'ECOMMERCE' else div


def slot_da_linha(d):
    for k in ('PlannedSlotId', 'PlannedSubSlotId'):
        v = s(d, k)
        if v and v.strip():
            return v.strip()
    return None


def criacao_da_tarefa(t):
    return s(t, 'CreatedTimestamp') or s(t, 'CreatedDateTime')


def tempo_desde(iso_utc, rotulo, titulo=None):
    t = ler_iso(iso_utc)
    if not t:
        return None
    local = t - timedelta(hours=3)
    return {'desde': t.strftime('%Y-%m-%dT%H:%M:%S+00:00'), 'legenda': f'{rotulo} {local:%d/%m %H:%M}', 'titulo': titulo}


class Soma:
    def __init__(self):
        self.pecas = 0.0
        self.bipadas = 0.0
        self.linhas = 0

    def add(self, pecas, bipadas):
        self.pecas += pecas
        self.bipadas += bipadas
        self.linhas += 1

    def fechar(self):
        p, b = rnd(self.pecas), rnd(self.bipadas)
        return {'pecas': p, 'bipadas': b, 'faltam': p - b, 'linhas': self.linhas}


# ------------------------------------------------------------------ Para montar

class ParaMontar:
    def __init__(self, tipo_da_tarefa, tasks_by_id, details, grupos):
        self.tipo_da_tarefa = tipo_da_tarefa
        self.tasks_by_id = tasks_by_id
        self.details = details
        self.grupos = grupos


def _buscar_para_montar(grupo):
    status = STATUS_HELD if grupo == 'held' else STATUS_READY
    tipo_da_tarefa, tasks_by_id = OrderedDict(), OrderedDict()
    for tipo in GRUPOS[grupo]:
        listas = []
        for tr in tipo['transacoes']:
            listas.append(m.tarefas(status=status, transacoes=tr, dias=14, prefixos=tipo['prefixos']))
        if tipo['grupos']:
            listas.append(m.tarefas_por_grupos(status, tipo['grupos'], 14))
        for lista in listas:
            for t in lista:
                tid = sv(t, 'TaskId')
                if grupo not in ('padrao', 'held') and tid.upper().startswith('PICK'):
                    continue  # PICK* já é o carrinho montado
                if grupo == 'byorder' and e_persona(sv(t, 'TransactionId')):
                    continue  # BYOrder_PER é Persona
                tipo_da_tarefa[tid] = tipo['nome']
                tasks_by_id[tid] = t
    extras = []
    if grupo == 'byorder':
        # também as que não estão na lista fixa de task groups: transação *BYOrder* ou grupo BYOrder com outro nome
        extras = [t for t in m.tarefas_byorder(status, 14)
                  if sv(t, 'TaskId') not in tasks_by_id and not sv(t, 'TaskId').upper().startswith('PICK')
                  and not e_persona(sv(t, 'TransactionId'))]
        for t in extras:
            tasks_by_id[sv(t, 'TaskId')] = t
    details, grupos = [], {}
    if tasks_by_id:
        ids = list(tasks_by_id)
        details = [d for d in m.detalhes(ids) if sv(d, 'TaskId') in tasks_by_id]
        por = defaultdict(set)
        for r in m.grupos_das_tarefas(ids):
            if s(r, 'TaskGroupId'):
                por[sv(r, 'TaskId')].add(s(r, 'TaskGroupId'))
        grupos = {t: ' · '.join(sorted(g)) for t, g in por.items()}
    for t in extras:
        tid = sv(t, 'TaskId')
        multi = any('multi' in g.lower() for g in grupos.get(tid, '').split(' · '))
        tipo_da_tarefa[tid] = 'BYORDER Multinível' if multi else 'BYORDER'
    return ParaMontar(tipo_da_tarefa, tasks_by_id, details, grupos)


def carregar_para_montar(grupo):
    return guardado('pm:' + grupo, lambda: _buscar_para_montar(grupo))


def enderecos_por_tarefa(details):
    """Linhas de cada tarefa juntas por endereço físico: {tarefa: [{endereco, andar, quantidade, itens, linhas}]}."""
    juntos = OrderedDict()
    for d in details:
        e = juntos.setdefault(sv(d, 'TaskId'), OrderedDict()).setdefault(s(d, 'SourceLocationId'), [0.0, [], 0])
        e[0] += f(d, 'Quantity')
        e[2] += 1
        item = s(d, 'ItemId')
        if item and item not in e[1]:
            e[1].append(item)
    return OrderedDict(
        (t, [{'endereco': loc, 'andar': floor_of(loc), 'quantidade': rnd(q), 'itens': itens, 'linhas': n}
             for loc, (q, itens, n) in es.items()])
        for t, es in juntos.items())


def para_montar(grupo):
    pm = carregar_para_montar(grupo)
    por_tarefa = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    quantidades = defaultdict(lambda: OrderedDict())
    for task_id, enderecos in enderecos_por_tarefa(pm.details).items():
        for e in enderecos:
            linha = por_tarefa[task_id][e['andar']]
            linha[0] += 1
            linha[1] += e['quantidade']
            q = quantidades[(pm.tipo_da_tarefa[task_id], e['andar'])]
            q[str(e['quantidade'])] = q.get(str(e['quantidade']), 0) + 1

    tipos = OrderedDict((t['nome'], OrderedDict((a, [0, 0, 0]) for a in ANDARES)) for t in GRUPOS[grupo])
    multinivel, lista_tarefas = [], []
    com_lista = grupo in ('byorder', 'persona')
    por_grupo = {}
    for task_id, t in pm.tasks_by_id.items():
        tipo = pm.tipo_da_tarefa[task_id]
        g = pm.grupos.get(task_id, '(sem grupo)')
        lg = por_grupo.setdefault(g, OrderedDict((a, [0, 0, 0]) for a in ANDARES))
        andar_origem = floor_of(s(t, 'SourceLocationId'))
        if andar_origem in tipos.get(tipo, {}):
            tipos[tipo][andar_origem][0] += 1
        if andar_origem in lg:
            lg[andar_origem][0] += 1
        at = dict(sorted(por_tarefa.get(task_id, {}).items()))
        for andar, (end, pecas) in at.items():
            if andar in tipos.get(tipo, {}):
                tipos[tipo][andar][1] += end
                tipos[tipo][andar][2] += pecas
            if andar in lg:
                lg[andar][1] += end
                lg[andar][2] += pecas
        andares_json = {a: {'enderecos': e, 'pecas': p} for a, (e, p) in at.items()}
        if com_lista:
            lista_tarefas.append({'tarefa': task_id, 'grupo': g, 'andar_origem': andar_origem, 'andares': andares_json})
        if len(at) > 1:
            multinivel.append({'tarefa': task_id, 'tipo': tipo, 'grupo': g, 'origem': t.get('SourceLocationId'),
                               'andar_origem': andar_origem, 'andares': andares_json})
    multinivel.sort(key=lambda x: (x['tipo'], x['andar_origem'], x['tarefa']))
    prefixos = OrderedDict()
    for task_id in pm.tasks_by_id:
        p = prefixos.setdefault(pm.tipo_da_tarefa[task_id], OrderedDict())
        k = m.prefixo(task_id)
        p[k] = p.get(k, 0) + 1
    v = {
        'tipos': {tipo: {a: {'tarefas': t_, 'enderecos': e, 'pecas': p, 'quantidades': dict(quantidades.get((tipo, a), {}))}
                         for a, (t_, e, p) in andares.items()} for tipo, andares in tipos.items()},
        'grupos': {g: {a: {'tarefas': t_, 'enderecos': e, 'pecas': p} for a, (t_, e, p) in andares.items()}
                   for g, andares in sorted(por_grupo.items())},
        'multinivel': multinivel,
        'prefixos': prefixos,
    }
    if com_lista:
        v['tarefas'] = lista_tarefas
    if grupo == 'padrao':
        # WRPICK Ready do E-commerce: [tarefa, andar, atualizada_em, pecas, tipo, criada_em] (ecom_ready)
        v['ecom'] = [[tid, floor_of(s(t, 'SourceLocationId')), s(t, 'UpdatedTimestamp') or criacao_da_tarefa(t),
                      sum(x[1] for x in por_tarefa.get(tid, {}).values()), pm.tipo_da_tarefa[tid], criacao_da_tarefa(t)]
                     for tid, t in pm.tasks_by_id.items() if pm.tipo_da_tarefa[tid] in ('B2C', 'PP')]
    if grupo == 'held':
        v['wrpick'] = [[tid, floor_of(s(t, 'SourceLocationId')), s(t, 'UpdatedTimestamp'), pm.tipo_da_tarefa[tid]]
                       for tid, t in pm.tasks_by_id.items() if tid.upper().startswith('WRPICK')]
    return v


def por_quantidade(minimo=1, maximo=None, tipo=None, andar=None):
    tipo = tipo.upper() if tipo else None
    andar = andar.upper() if andar else None
    pm = carregar_para_montar('padrao')
    tarefas = []
    for task_id, enderecos in enderecos_por_tarefa(pm.details).items():
        if tipo and pm.tipo_da_tarefa[task_id] != tipo:
            continue
        na_faixa = [e for e in enderecos if e['quantidade'] >= minimo and (maximo is None or e['quantidade'] <= maximo)
                    and (not andar or e['andar'] == andar)]
        if not na_faixa:
            continue
        na_faixa.sort(key=lambda e: (-e['quantidade'], e['endereco'] or ''))
        tarefas.append({
            'tarefa': task_id, 'tipo': pm.tipo_da_tarefa[task_id],
            'andar_origem': floor_of(s(pm.tasks_by_id[task_id], 'SourceLocationId')),
            'enderecos_na_faixa': len(na_faixa), 'pecas_na_faixa': sum(e['quantidade'] for e in na_faixa),
            'enderecos_total': len(enderecos), 'linhas': na_faixa,
        })
    tarefas.sort(key=lambda x: (-x['pecas_na_faixa'], x['tarefa']))
    return {'filtro': {'minimo': minimo, 'maximo': maximo, 'tipo': tipo, 'andar': andar},
            'total_tarefas': len(tarefas), 'total_enderecos': sum(x['enderecos_na_faixa'] for x in tarefas),
            'total_pecas': sum(x['pecas_na_faixa'] for x in tarefas), 'tarefas': tarefas}


# ------------------------------------------------------------------ Container size

def _info_olpns(ids):
    """OlpnId -> dict do oLPN (tamanho, tipo, criação, cross reference). Guardado 1 intervalo."""
    if not ids:
        return {}
    chave = 'olpns'
    conhecido = guardado(chave, dict)
    faltam = [o for o in set(ids) if o not in conhecido]
    if faltam:
        for o in m.olpns(faltam):
            conhecido[sv(o, 'OlpnId')] = o
        for o in faltam:
            conhecido.setdefault(o, None)
    return {i: conhecido.get(i) for i in ids if conhecido.get(i)}


def container_size():
    b2b, alpar = carregar_para_montar('padrao'), carregar_para_montar('alpar')
    tipo_da_tarefa = OrderedDict((k, v) for k, v in b2b.tipo_da_tarefa.items() if v == 'B2B')
    tipo_da_tarefa.update(alpar.tipo_da_tarefa)
    tasks_by_id = OrderedDict()
    for t, v in list(b2b.tasks_by_id.items()) + list(alpar.tasks_by_id.items()):
        if t in tipo_da_tarefa:
            tasks_by_id[t] = v
    olpns_da = defaultdict(set)
    pecas_da = defaultdict(float)
    for d in b2b.details + alpar.details:
        t = sv(d, 'TaskId')
        if t not in tipo_da_tarefa:
            continue
        if s(d, 'OlpnId'):
            olpns_da[t].add(s(d, 'OlpnId'))
        pecas_da[t] += f(d, 'Quantity')
    info = _info_olpns([o for v in olpns_da.values() for o in v])
    tam = {o: (s(x, 'ContainerSizeId') or 'SEM TAMANHO', s(x, 'ContainerTypeId')) for o, x in info.items()}
    tarefas, caixas, pecas = defaultdict(OrderedDict), defaultdict(OrderedDict), defaultdict(OrderedDict)
    tipos = defaultdict(lambda: defaultdict(int))
    sem_olpn = 0
    for task_id, t in tasks_by_id.items():
        chave = (tipo_da_tarefa[task_id], floor_of(s(t, 'SourceLocationId')))
        ids = sorted(olpns_da.get(task_id, ()))
        if not ids:
            sem_olpn += 1
            continue
        tamanhos = [tam.get(o, ('NÃO ACHADO', None)) for o in ids]
        for tamanho, tp in tamanhos:
            caixas[chave][tamanho] = caixas[chave].get(tamanho, 0) + 1
            if tp:
                tipos[tamanho][tp] += 1
        principal = tamanhos[0][0]
        tarefas[chave][principal] = tarefas[chave].get(principal, 0) + 1
        pecas[chave][principal] = pecas[chave].get(principal, 0) + pecas_da.get(task_id, 0)
    todos = sorted({k for c in caixas.values() for k in c})
    inteiro = lambda c: {k: rnd(v) for k, v in (c or {}).items()}  # noqa: E731
    andares = [{'tipo': tp, 'andar': a, 'olpns': inteiro(caixas.get((tp, a))), 'tarefas': inteiro(tarefas.get((tp, a))),
                'pecas': inteiro(pecas.get((tp, a)))}
               for tp in ('B2B', 'ALPAR') for a in ANDARES if (tp, a) in caixas]
    return {
        'atualizado_em': agora_iso(), 'tamanhos': todos,
        'tipos': {x: [k for k, _ in sorted(tipos.get(x, {}).items(), key=lambda kv: -kv[1])] for x in todos},
        'total': {x: rnd(sum(c.get(x, 0) for c in caixas.values())) for x in todos},
        'andares': andares, 'sem_olpn': sem_olpn,
    }


# ------------------------------------------------------------------ Em progresso

def _grupo_por_linhas(details, tasks=None):
    g = {}
    for d in details:
        tid = sv(d, 'TaskId')
        rg = sv(d, 'ResourceGroupId').lower()
        persona = 'perso' in rg or rg.endswith('_per') or (s(d, 'PlannedContainerId') or '').upper().startswith('P')
        if tasks is not None:
            persona = persona or e_persona(sv(tasks.get(tid, {}), 'TransactionId'))
        if persona:
            g[tid] = 'persona'
        elif e_byorder_grupo(rg) or (tasks is not None and e_byorder_transacao(sv(tasks.get(tid, {}), 'TransactionId'))):
            g.setdefault(tid, 'byorder')
    return g


def em_progresso():
    return guardado('em_progresso', _em_progresso)


def _em_progresso():
    tasks = OrderedDict(
        (sv(t, 'TaskId'), t) for t in m.tarefas(status=STATUS_IN_PROGRESS, transacoes=TRANSACOES_CARRINHO, dias=14)
        if sv(t, 'TaskId').upper().startswith('PICK') and s(t, 'PickCartNumber') and s(t, 'CurrentUserId'))
    details = [d for d in m.detalhes(list(tasks)) if sv(d, 'TaskId') in tasks] if tasks else []
    grupo_tarefa = _grupo_por_linhas(details, tasks)
    grupos = OrderedDict((('byorder', Soma()), ('persona', Soma())))

    prontas = OrderedDict(
        (sv(t, 'TaskId'), t) for t in m.tarefas(status=STATUS_READY, transacoes=TRANSACOES_CARRINHO, dias=14)
        if sv(t, 'TaskId').upper().startswith('PICK') and s(t, 'PickCartNumber'))
    montadas_lado = {}
    montadas_grupo = OrderedDict((('byorder', [Soma(), set()]), ('persona', [Soma(), set()])))
    montadas_grupo_lado = defaultdict(Soma)
    if prontas:
        dp = [d for d in m.detalhes(list(prontas)) if sv(d, 'TaskId') in prontas]
        grupo_pronta = _grupo_por_linhas(dp, prontas)
        for d in dp:
            if sv(d, 'Status') == '9000':
                continue
            t = prontas[sv(d, 'TaskId')]
            tid = sv(t, 'TaskId')
            pecas = f(d, 'Quantity')
            bip = min(f(d, 'CompletedQuantity'), pecas)
            lado = lado_da_linha(d, t)
            if lado:
                e = montadas_lado.setdefault(lado, [Soma(), set()])
                e[0].add(pecas, bip)
                e[1].add(tid)
            g = grupo_pronta.get(tid)
            if g:
                montadas_grupo[g][0].add(pecas, bip)
                montadas_grupo[g][1].add(tid)
                if lado:
                    montadas_grupo_lado[(lado, g)].add(pecas, bip)

    grupos_lado = defaultdict(Soma)
    lados = OrderedDict((l, {'total': Soma(), 'andares': OrderedDict(), 'tarefas': OrderedDict()}) for l in ('APPAREL', 'FOOTWEAR', 'B2C'))
    sem_regra = Soma()
    for d in details:
        if sv(d, 'Status') == '9000':
            continue
        t = tasks[sv(d, 'TaskId')]
        andar = floor_of(s(d, 'SourceLocationId'))
        lado = lado_da_linha(d, t)
        pecas = f(d, 'Quantity')
        bip = min(f(d, 'CompletedQuantity'), pecas)
        g = grupo_tarefa.get(sv(t, 'TaskId'))
        if g:
            grupos[g].add(pecas, bip)
            if lado:
                grupos_lado[(lado, g)].add(pecas, bip)
        if not lado:
            sem_regra.add(pecas, bip)
            continue
        l = lados[lado]
        tid = sv(t, 'TaskId')
        tp = l['tarefas'].get(tid)
        if tp is None:
            tp = l['tarefas'][tid] = {
                'info': {'tarefa': tid, 'usuario': usuario(t, 'CurrentUserId'), 'carrinho': t.get('PickCartNumber'),
                         'transacao': t.get('TransactionId'), 'origem': t.get('SourceLocationId'),
                         'atribuida_em': t.get('AssignedDateTime')},
                'andares': set(), 'soma': Soma()}
        if e_andar(andar):
            tp['andares'].add(andar)
        tp['soma'].add(pecas, bip)
        l['total'].add(pecas, bip)
        l['andares'].setdefault(andar, Soma()).add(pecas, bip)

    fechar = lambda x: x.fechar() if x else None  # noqa: E731
    lados_json = {}
    for nome, l in lados.items():
        v = l['total'].fechar()
        v['tarefas'] = len(l['tarefas'])
        v['grupos'] = {'byorder': fechar(grupos_lado.get((nome, 'byorder'))), 'persona': fechar(grupos_lado.get((nome, 'persona')))}
        ml = montadas_lado.get(nome)
        v['montadas'] = dict(ml[0].fechar(), tarefas=len(ml[1])) if ml else None
        v['grupos_montadas'] = {'byorder': fechar(montadas_grupo_lado.get((nome, 'byorder'))),
                                'persona': fechar(montadas_grupo_lado.get((nome, 'persona')))}
        v['andares'] = {a: l['andares'][a].fechar() for a in ANDARES if a in l['andares']}
        lista = []
        for x in l['tarefas'].values():
            item = dict(x['info'])
            item.update(x['soma'].fechar())
            item['andares'] = sorted(x['andares'])
            lista.append(item)
        lista.sort(key=lambda x: -x['pecas'] + x['bipadas'])
        v['lista'] = lista
        lados_json[nome] = v
    return {
        'atualizado_em': agora_iso(), 'lados': lados_json, 'sem_regra': sem_regra.fechar(),
        'grupos': {k: v.fechar() for k, v in grupos.items()},
        'grupos_montadas': {k: dict(v[0].fechar(), tarefas=len(v[1])) for k, v in montadas_grupo.items()},
    }


# ------------------------------------------------------------------ B2B Assigned / Priority

def b2b_assigned():
    return guardado('b2b_assigned', _b2b_assigned)


def _b2b_assigned():
    tasks = m.tarefas(status=STATUS_ASSIGNED, transacoes='Adidas_Pick_Cart', dias=14)
    ids = {sv(t, 'TaskId') for t in tasks}
    details = [d for d in m.detalhes(list(ids)) if sv(d, 'TaskId') in ids] if ids else []
    enderecos = enderecos_por_tarefa(details)
    andares = defaultdict(list)
    for t in tasks:
        es = enderecos.get(sv(t, 'TaskId'), [])
        andares[floor_of(s(t, 'SourceLocationId'))].append({
            'tarefa': sv(t, 'TaskId'), 'usuario': usuario(t, 'CurrentUserId'), 'origem': t.get('SourceLocationId'),
            'enderecos': len(es), 'pecas': sum(e['quantidade'] for e in es),
            'andares_picking': sorted({e['andar'] for e in es}),
            'atribuida_em': t.get('AssignedDateTime'), 'criada_em': t.get('CreatedDateTime'),
        })
    saida = []
    for andar in sorted(andares):
        lista = sorted(andares[andar], key=lambda x: (x['atribuida_em'] or '', x['tarefa']))
        saida.append({'andar': andar, 'tarefas': len(lista), 'enderecos': sum(x['enderecos'] for x in lista),
                      'pecas': sum(x['pecas'] for x in lista), 'operadores': len({x['usuario'] for x in lista if x['usuario']}),
                      'lista': lista})
    return {'atualizado_em': agora_iso(), 'total': len(tasks), 'andares': saida}


def b2b_prioridade():
    return guardado('b2b_prioridade', _b2b_prioridade)


def _b2b_prioridade():
    todas = m.tarefas(status=[STATUS_READY, STATUS_ASSIGNED, STATUS_IN_PROGRESS], transacoes='Adidas_Pick_Cart', dias=14)

    def prio(t):
        v = t.get('Priority')
        try:
            return int(float(v)) if v is not None and v != '' else None
        except (TypeError, ValueError):
            return None
    com = [t for t in todas if prio(t) is not None]
    dist = defaultdict(int)
    for t in todas:
        p = prio(t)
        dist[str(p) if p is not None else 'sem'] += 1
    ids = {sv(t, 'TaskId') for t in com}
    details = [d for d in m.detalhes(list(ids)) if sv(d, 'TaskId') in ids] if ids else []
    enderecos = enderecos_por_tarefa(details)
    lista = []
    for t in com:
        es = enderecos.get(sv(t, 'TaskId'), [])
        lista.append({
            'tarefa': sv(t, 'TaskId'), 'prioridade': prio(t), 'status': m.NOME_STATUS.get(sv(t, 'Status'), sv(t, 'Status')),
            'usuario': usuario(t, 'CurrentUserId'), 'andar': floor_of(s(t, 'SourceLocationId')), 'origem': t.get('SourceLocationId'),
            'enderecos': len(es), 'pecas': sum(e['quantidade'] for e in es), 'andares_picking': sorted({e['andar'] for e in es}),
            'criada_em': t.get('CreatedDateTime'), 'atribuida_em': t.get('AssignedDateTime'),
        })
    lista.sort(key=lambda x: (x['criada_em'] or '', x['tarefa']))
    return {'atualizado_em': agora_iso(), 'total': len(lista), 'b2b_abertas': len(todas), 'com_priority': len(com),
            'campos_priority': ['Priority'], 'por_priority': dict(sorted(dist.items())), 'lista': lista}
