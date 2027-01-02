# -*- coding: utf-8 -*-
"""Consolidação por resource batch: tarefas, pick carts e totes de cada batch, onde cada tote está
(picking -> FLW) e se o batch já foi para a consolidação (tarefa PACK*).

O FLW do tote é o Current Location da oLPN dele (a linha da PICK tem o tote e a oLPN). O Activity Tracking e a OBPW*
só dão o horário da chegada: o Current Location não tem horário.

Situação do batch:
  picking      ainda tem tarefa do batch em aberto (Ready / Assigned / In Progress / Held)
  a_caminho    picking acabou, mas falta tote chegar ao FLW
  pronta       todas as tarefas concluídas e todos os totes no FLW: pronta para consolidação
  consolidacao apareceu tarefa PACK* com algum tote do batch (ou na posição do FLW dele)
"""
from collections import Counter, defaultdict
from datetime import timedelta

from sqlalchemy import or_, select

from .. import config
from ..models_manhattan import Location, Olpn, Task, TaskDetail
from . import consultas as m
from .cache import guardado
from .consultas import STATUS_EM_ABERTO, _listar, _lotes, _utc, agora_local, f, floor_of, hora_local, iso, ler_iso, rnd, s, sv, usuario
from .carrinhos import _criacao_batches, _registros_dos_totes, eh_flw, eh_obpw, eh_servico

JANELA_H = 24  # batches com linhas criadas nas últimas 24 h
ABERTOS = {c for c, _ in STATUS_EM_ABERTO} | {'2000'}  # Held também ainda não terminou
STATUS_NOME = {**dict(STATUS_EM_ABERTO), '2000': 'Held'}
ORDEM = {'consolidacao': 0, 'pronta': 1, 'a_caminho': 2, 'picking': 3}


def _eh_tote(c):
    return bool(c) and c.strip().upper().startswith('T')


# Resource batches que não são de consolidação: EXMONO (mono não tem batch) e EXMULT são fixos de exceção,
# aparecem e nunca saem da tela.
BATCH_FORA = ('EXMONO', 'EXMULT')


def batch_fora(b):
    return str(b or '').strip().upper().startswith(BATCH_FORA)


def _linhas_dos_batches(desde):
    """Linhas (task detail) com resource batch criadas desde `desde` (horário local), sem os batches de exceção."""
    return [d for d in _listar(select(TaskDetail).where(
        TaskDetail.OrgId == config.ORG, TaskDetail.ResourceBatchId.is_not(None), TaskDetail.ResourceBatchId != '',
        TaskDetail.CreatedTimestamp >= _utc(desde))) if not batch_fora(sv(d, 'ResourceBatchId'))]


def _tarefas(ids):
    out = {}
    for lote in _lotes(ids):
        for t in _listar(select(Task).where(Task.OrgId == config.ORG, Task.TaskId.in_(lote))):
            out[sv(t, 'TaskId')] = t
    return out


def _packs(totes, locais, desde):
    """Linhas PACK* com esses totes (origem ou planejado) ou com origem numa dessas posições do FLW."""
    out = []
    for lote in _lotes(totes):
        out += _listar(select(TaskDetail).where(
            TaskDetail.OrgId == config.ORG, TaskDetail.TaskId.like('PACK%'), TaskDetail.CreatedTimestamp >= _utc(desde),
            or_(TaskDetail.SourceContainerId.in_(lote), TaskDetail.PlannedContainerId.in_(lote))))
    for lote in _lotes(locais):
        out += _listar(select(TaskDetail).where(
            TaskDetail.OrgId == config.ORG, TaskDetail.TaskId.like('PACK%'), TaskDetail.CreatedTimestamp >= _utc(desde),
            TaskDetail.SourceLocationId.in_(lote)))
    return out


def _flw_dos_totes(linhas, desde):
    """({tote: FLW}, {tote: [oLPNs]}) pelo Current Location das oLPNs do tote. Fora do FLW (ou sem local), não tem FLW."""
    olpns_do = defaultdict(set)
    for d in linhas:
        c = sv(d, 'PlannedContainerId').strip().upper()
        if _eh_tote(c):
            olpns_do[c].update({sv(d, 'OlpnId')} - {''})
    info = {sv(o, 'OlpnId'): o for o in m.olpns(sorted({o for ids in olpns_do.values() for o in ids}))}
    achadas = {t: [info[i] for i in ids if i in info] for t, ids in olpns_do.items()}
    # Linha sem oLPN: procura a oLPN com o código do tote. O tote é reutilizado: vale só a mais nova, e recente
    for lote in _lotes(sorted(t for t, ids in olpns_do.items() if not ids)):
        for o in _listar(select(Olpn).where(
                Olpn.OrgId == config.ORG, Olpn.CreatedTimestamp >= _utc(desde - timedelta(hours=48)),
                or_(Olpn.CrossReferenceLpnId.in_(lote), Olpn.OlpnId.in_(lote))).order_by(Olpn.CreatedTimestamp)):
            for c in (sv(o, 'CrossReferenceLpnId').strip().upper(), sv(o, 'OlpnId').strip().upper()):
                if c in achadas and not olpns_do[c]:
                    achadas[c] = [o]
    out = {}
    for t, lista in achadas.items():
        locais = Counter(loc for loc in (sv(o, 'CurrentLocationId').strip().upper() for o in lista) if loc.startswith('FLW'))
        if locais:
            out[t] = min(locais, key=lambda loc: (-locais[loc], loc))   # mais de uma oLPN: o FLW com mais delas
    return out, achadas


def _montar(linhas, desde, agora):
    """Os batches dessas linhas, com a situação, as tarefas e os totes de cada um."""
    tarefas = _tarefas({sv(d, 'TaskId') for d in linhas})
    por_batch = defaultdict(list)
    for d in linhas:
        por_batch[sv(d, 'ResourceBatchId')].append(d)

    totes = sorted({sv(d, 'PlannedContainerId').upper() for d in linhas if _eh_tote(sv(d, 'PlannedContainerId'))})
    regs, obpw = _registros_dos_totes(totes, desde - timedelta(hours=6), agora) if totes else ({}, {})

    flw_atual, olpns = _flw_dos_totes(linhas, desde)

    # Onde cada tote está: o FLW vem da oLPN; daqui sai o último pick e o horário da chegada ao FLW depois dele
    onde, posicao = {}, {}
    for t in totes:
        rs = regs.get(t, [])
        picks = [h for h, r in rs if not eh_servico(r) and sv(r, 'TransactionTypeId') in ('Pick', 'MakePickCart')]
        ult = picks[-1] if picks else None
        flw = None
        for h, r in rs:
            if (ult is None or h >= ult) and (eh_servico(r) or eh_obpw(r)):
                flw = (h, sv(r, 'TargetLocationId'), sv(r, 'TaskId'))
                break
        if not flw:
            for h, d in obpw.get(t, []):
                if (ult is None or h >= ult) and eh_flw(d):
                    flw = (h, sv(d, 'TargetLocationId'), sv(d, 'TaskId'))
                    break
        onde[t] = {'picks': len(picks), 'ultimo_pick': iso(ult) if ult else None,
                   'flw_em': iso(flw[0]) if flw else None, 'flw_local': flw_atual.get(t), 'obpw': flw[2] if flw else None,
                   'chegada_local': flw[1] if flw else None,
                   'olpns': [{'olpn': sv(o, 'OlpnId'), 'status': sv(o, 'Status'), 'local': sv(o, 'CurrentLocationId').strip()} for o in olpns.get(t, [])]}
        # Para achar a PACK pela posição: a oLPN pode já ter saído do FLW, aí vale a posição da chegada
        posicao[t] = flw_atual.get(t) or (flw[1] if flw else None)

    locais = sorted({p for p in posicao.values() if p})
    pack_tote = defaultdict(list)
    for d in _packs(totes, locais, desde):
        alvo = {sv(d, 'SourceContainerId').upper(), sv(d, 'PlannedContainerId').upper()}
        em = iso(hora_local(s(d, 'CreatedTimestamp')))
        for t in totes:
            o = onde[t]
            # pela posição do FLW só depois que o tote chegou nela (a posição é reaproveitada por outros batches)
            na_posicao = posicao[t] and posicao[t] == sv(d, 'SourceLocationId') and em and o['flw_em'] and em >= o['flw_em']
            if t in alvo or na_posicao:
                pack_tote[t].append({'tarefa': sv(d, 'TaskId'), 'status': sv(d, 'Status'), 'em': em})

    saida = []
    criacao = _criacao_batches(sorted(por_batch))
    for b, ls in por_batch.items():
        ids = sorted({sv(d, 'TaskId') for d in ls})
        tks = [tarefas.get(i) for i in ids if tarefas.get(i)]
        abertas = [t for t in tks if sv(t, 'Status') in ABERTOS]
        lista_tarefas = [{'tarefa': sv(t, 'TaskId'), 'status': STATUS_NOME.get(sv(t, 'Status'), f"Fechada ({sv(t, 'Status')})"),
                          'aberta': sv(t, 'Status') in ABERTOS, 'carrinho': s(t, 'PickCartNumber'),
                          'usuario': usuario(t, 'CurrentUserId'), 'andar': floor_of(s(t, 'SourceLocationId'))} for t in tks]
        tote_tarefa = {}
        for d in ls:
            c = sv(d, 'PlannedContainerId').upper()
            if _eh_tote(c):
                tote_tarefa.setdefault(c, set()).add(sv(d, 'TaskId'))
        lista_totes = []
        for t, tids in sorted(tote_tarefa.items()):
            aberto = any(sv(tarefas.get(i), 'Status') in ABERTOS for i in tids if tarefas.get(i))
            o = onde.get(t, {})
            packs = pack_tote.get(t, [])
            estado = 'consolidacao' if packs else ('picking' if aberto else ('flw' if o.get('flw_local') else 'a_caminho'))
            cars = sorted({s(tarefas[i], 'PickCartNumber') for i in tids if i in tarefas and s(tarefas[i], 'PickCartNumber')})
            lista_totes.append({'tote': t, 'tarefas': sorted(tids), 'carrinhos': cars, 'estado': estado, **o,
                                'pack': packs[0]['tarefa'] if packs else None, 'pack_em': min(p['em'] for p in packs) if packs else None})
        n = len(lista_totes)
        no_flw = sum(1 for x in lista_totes if x['estado'] in ('flw', 'consolidacao'))
        if any(x['estado'] == 'consolidacao' for x in lista_totes):
            sit = 'consolidacao'
        elif abertas:
            sit = 'picking'
        elif n and no_flw == n:
            sit = 'pronta'
        else:
            sit = 'a_caminho'
        criado = min((s(d, 'CreatedTimestamp') for d in ls if s(d, 'CreatedTimestamp')), default=None)
        # Mesmo horário da tela Batches: criação do wr_batch (UTC); sem ele, a linha mais antiga do batch
        desde = criacao.get(b) or criado
        pronta_em = max((x['flw_em'] for x in lista_totes if x['flw_em']), default=None) if sit in ('pronta', 'consolidacao') else None
        saida.append({
            'batch': b, 'situacao': sit, 'criado_em': iso(hora_local(criado)) if criado else None, 'pronta_em': pronta_em,
            'batch_desde': ler_iso(desde).strftime('%Y-%m-%dT%H:%M:%S+00:00') if ler_iso(desde) else None,
            'consolidacao_em': min((x['pack_em'] for x in lista_totes if x['pack_em']), default=None),
            'tarefas': len(tks), 'tarefas_abertas': len(abertas), 'totes': n, 'no_flw': no_flw,
            'em_separacao': sum(1 for x in lista_totes if x['estado'] == 'picking'),
            'a_caminho': sum(1 for x in lista_totes if x['estado'] == 'a_caminho'),
            'carrinhos': sorted({x['carrinho'] for x in lista_tarefas if x['carrinho']}),
            'andares': sorted({x['andar'] for x in lista_tarefas if x['andar']}),
            # Um batch pode ter totes em mais de um FLW: cada posição com quantos totes estão nela
            'flws': [{'local': loc, 'totes': q} for loc, q in sorted(Counter(x['flw_local'] for x in lista_totes if x['flw_local']).items())],
            'pecas': rnd(sum(f(d, 'Quantity') for d in ls)),
            'lista_tarefas': lista_tarefas, 'lista_totes': lista_totes,
        })
    return saida


def _calcular():
    agora = agora_local()
    desde = agora - timedelta(hours=JANELA_H)
    saida = _montar(_linhas_dos_batches(desde), desde, agora)
    # Ordem da tela: primeiro as prontas para consolidação, depois as em consolidação, depois o resto;
    # em cada grupo, o batch mais antigo em cima
    topo = {'pronta': 0, 'consolidacao': 1}
    saida.sort(key=lambda x: (topo.get(x['situacao'], 2), x['batch_desde'] or '9', x['batch']))
    conta = {k: sum(1 for x in saida if x['situacao'] == k) for k in ORDEM}
    return {'batches': saida, 'contagem': conta, 'janela_h': JANELA_H, 'atualizado_em': iso(agora)}


def consolidacao():
    return guardado('consolidacao', _calcular)


# ------------------------------------------------------------------ Teste: um batch, com o Current Location que a query volta

TESTE_H = 72   # linhas do batch criadas nas últimas 72 h


def testar_batch(batch):
    """O batch lido do banco agora, na mesma regra da tela Consolidação, com o Current Location cru de cada oLPN ao lado
    do FLW da chegada (Activity Tracking / OBPW). None se o batch não tem linhas na janela. Só leitura."""
    batch = str(batch or '').strip().upper()[:60]
    return guardado(f'teste_consolidacao:{batch}', lambda: _testar(batch), 20) if batch else None


def _testar(batch):
    agora = agora_local()
    desde = agora - timedelta(hours=TESTE_H)
    linhas = _listar(select(TaskDetail).where(TaskDetail.OrgId == config.ORG, TaskDetail.ResourceBatchId == batch,
                                              TaskDetail.CreatedTimestamp >= _utc(desde)))
    if not linhas:
        return None
    b = _montar(linhas, desde, agora)[0]
    ids = sorted({o['local'] for t in b['lista_totes'] for o in t['olpns'] if o['local']})
    nomes = {}   # se o banco gravar o código interno do local, mostra também o endereço
    for lote in _lotes(ids):
        for x in _listar(select(Location).where(Location.LocationId.in_(lote))):
            nomes[sv(x, 'LocationId')] = sv(x, 'DisplayLocation')
    linhas_t = []
    for t in b['lista_totes']:
        for o in t['olpns'] or [{'olpn': '', 'status': '', 'local': ''}]:
            antes, atual = (t['chegada_local'] or '').strip().upper(), o['local'].upper()
            linhas_t.append({'tote': t['tote'], **o, 'endereco': nomes.get(o['local'], ''), 'antes': t['chegada_local'] or '',
                             'no_flw': atual.startswith('FLW'), 'mudou': atual != antes, 'estado': t['estado']})
    return {'batch': b, 'linhas': linhas_t, 'lido_em': iso(agora), 'totes': b['totes'], 'no_flw': sum(1 for t in b['lista_totes'] if t['flw_local']),
            'sem_local': sum(1 for x in linhas_t if not x['local']), 'trocados': sum(1 for x in linhas_t if x['local'] and x['mudou']),
            'codigo_interno': any(not x['no_flw'] and x['endereco'].upper().startswith('FLW') for x in linhas_t)}
