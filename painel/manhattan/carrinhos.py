# -*- coding: utf-8 -*-
"""Resource batch, Pick cart, Bulk/BY ORDER/Persona do turno (extras_ecom) e totes das tarefas com resource
batch até o putwall (totes_batch). Port de api.rs do Agente T3."""
import json
import os
import threading
import time
from collections import OrderedDict, defaultdict
from datetime import datetime, timedelta

from .. import config
from . import consultas as m
from .cache import guardado
from .consultas import STATUS_EM_ABERTO, e_andar, f, floor_of, hora_local, iso, ler_iso, rnd, s, sv, usuario, chave_usuario, agora_local
from .telas import (PERSONA_TRANSACOES, STATUS_IN_PROGRESS, STATUS_READY, TRANSACOES_PICKING, USUARIO_PUTWALL, _info_olpns,
                    agora_iso, criacao_da_tarefa, divisao_do_pick, e_persona, slot_da_linha, tempo_desde)


# ------------------------------------------------------------------ Resource batch

def _criacao_batches(ids):
    """BatchId -> criação (UTC ISO), pelo CREATED_TIMESTAMP do wr_batch. Falhou: a tela segue sem o tempo."""
    conhecido = guardado('batches', dict, ttl=3600)
    faltam = [b for b in set(ids) if b not in conhecido]
    if faltam:
        try:
            for b in m.batches(faltam):
                conhecido[sv(b, 'BatchId')] = s(b, 'CreatedTimestamp')
        except Exception as e:  # noqa: BLE001
            print('Não li os batches:', e)
        for b in faltam:
            conhecido.setdefault(b, None)
    return {b: conhecido[b] for b in ids if conhecido.get(b)}


def resource_batch():
    return guardado('resource_batch', _resource_batch)


def _resource_batch():
    tasks = m.tarefas_resource_batch(14)
    linhas = defaultdict(list)
    if tasks:
        for d in m.detalhes([sv(t, 'TaskId') for t in tasks]):
            linhas[sv(d, 'TaskId')].append(d)
    status_nome = dict(STATUS_EM_ABERTO)

    def mostra(t):  # planned container só das In Progress ou PICK* (já têm carrinho/tote)
        return sv(t, 'Status') == STATUS_IN_PROGRESS or sv(t, 'TaskId').upper().startswith('PICK')

    olpns = {s(d, 'PlannedContainerId') for t in tasks if mostra(t) for d in linhas.get(sv(t, 'TaskId'), [])
             if (s(d, 'PlannedContainerId') or '').isdigit()}
    info = _info_olpns(list(olpns))
    cross = {i: s(o, 'CrossReferenceLpnId') for i, o in info.items() if s(o, 'CrossReferenceLpnId')}
    criacao = _criacao_batches(sorted({s(d, 'ResourceBatchId') for ls in linhas.values() for d in ls if s(d, 'ResourceBatchId')}))
    andares = defaultdict(list)
    for t in tasks:
        tid = sv(t, 'TaskId')
        ls = linhas.get(tid, [])
        com_batch = [d for d in ls if s(d, 'ResourceBatchId')]
        vis = mostra(t)

        def cont(c):
            return cross.get(c, c)
        batch_tempo = {}
        for d in com_batch:
            b = s(d, 'ResourceBatchId')
            if b in criacao:
                batch_tempo[b] = tempo_desde(criacao[b], 'batch criado', f'Desde a criação do batch {b}')
        if tid.upper().startswith('PICK'):
            cands = sorted((criacao[s(d, 'ResourceBatchId')], s(d, 'ResourceBatchId')) for d in com_batch if s(d, 'ResourceBatchId') in criacao)
            tempo = tempo_desde(cands[0][0], 'batch criado', f'Desde a criação do batch {cands[0][1]} (a mais velha da tarefa)') if cands else None
        else:
            tempo = tempo_desde(criacao_da_tarefa(t), 'criada', 'Desde a criação da tarefa')
        tote_batches = defaultdict(set)
        tote_batch, slots, xref = {}, {}, {}
        # PICK*: tote finalizado = todas as linhas dele (sem as canceladas, 9000) já em 8000 -> nada mais a separar
        tote_aberto = {}
        if vis:
            for d in ls:
                c = s(d, 'PlannedContainerId')
                if not c:
                    continue
                if sv(d, 'Status') != '9000':
                    tote_aberto[cont(c)] = tote_aberto.get(cont(c), False) or sv(d, 'Status') != '8000'
                if c in cross:
                    xref[cross[c]] = c
                if s(d, 'ResourceBatchId'):
                    tote_batch[cont(c)] = s(d, 'ResourceBatchId')
                    tote_batches[cont(c)].add(s(d, 'ResourceBatchId'))
                sl = slot_da_linha(d)
                if sl:
                    slots[cont(c)] = sl
        atual = tempo_desde(s(t, 'UpdatedTimestamp'), 'atualizada')
        andares[floor_of(s(t, 'SourceLocationId'))].append({
            'tarefa': tid, 'status': status_nome.get(sv(t, 'Status'), t.get('StatusDescription')),
            'transacao': t.get('TransactionId'), 'usuario': usuario(t, 'CurrentUserId'), 'carrinho': t.get('PickCartNumber'),
            'origem': t.get('SourceLocationId'), 'batches': sorted({s(d, 'ResourceBatchId') for d in com_batch}),
            'containers': sorted({cont(s(d, 'PlannedContainerId')) for d in ls if s(d, 'PlannedContainerId')}) if vis else [],
            'xref': dict(sorted(xref.items())), 'tote_batch': dict(sorted(tote_batch.items())),
            'tote_batches': {k: sorted(v) for k, v in sorted(tote_batches.items())}, 'batch_tempo': dict(sorted(batch_tempo.items())),
            'slots': dict(sorted(slots.items())), 'linhas_batch': len(com_batch),
            'totes_fim': sorted(k for k, aberto in tote_aberto.items() if not aberto) if tid.upper().startswith('PICK') else [],
            'pecas_batch': rnd(sum(f(d, 'Quantity') for d in com_batch)), 'linhas': len(ls), 'criada_em': t.get('CreatedDateTime'),
            'atualizada_em': atual['desde'] if atual else None, 'tempo': tempo,
        })
    ordem_st = [n for _, n in STATUS_EM_ABERTO]
    saida = []
    for andar in sorted(andares):
        lista = sorted(andares[andar], key=lambda x: (ordem_st.index(x['status']) if x['status'] in ordem_st else 9, x['tarefa']))
        saida.append({'andar': andar, 'tarefas': len(lista), 'pecas_batch': sum(x['pecas_batch'] for x in lista),
                      'por_status': {n: sum(1 for x in lista if x['status'] == n) for n in ordem_st}, 'lista': lista})
    return {'atualizado_em': agora_iso(), 'total': len(tasks),
            'por_status': {n: sum(1 for t in tasks if sv(t, 'Status') == c) for c, n in STATUS_EM_ABERTO}, 'andares': saida}


# ------------------------------------------------------------------ Pick cart

def pick_cart():
    return guardado('pick_cart', _pick_cart)


def _olpn_mais_velha(ls, info):
    velhas = []
    for d in ls:
        x = info.get(s(d, 'OlpnId'))
        t = ler_iso(s(x, 'CreatedTimestamp')) if x else None
        if t:
            velhas.append((t, s(d, 'OlpnId'), s(x, 'CrossReferenceLpnId')))
    if not velhas:
        return None
    t, o, cross = min(velhas, key=lambda v: v[0])
    return {'olpn': o, 'cross': cross, 'desde': t.strftime('%Y-%m-%dT%H:%M:%S+00:00'),
            'criada': (t - timedelta(hours=3)).strftime('%d/%m %H:%M')}


def _pick_cart():
    tasks = [t for t in m.tarefas(status=[STATUS_READY, STATUS_IN_PROGRESS], dias=14, com_carrinho=True)
             if sv(t, 'TransactionId') in TRANSACOES_PICKING]
    linhas = defaultdict(list)
    if tasks:
        for d in m.detalhes([sv(t, 'TaskId') for t in tasks]):
            if sv(d, 'Status') != '9000':
                linhas[sv(d, 'TaskId')].append(d)
    status_nome = dict(STATUS_EM_ABERTO)

    def e_tote(c):  # T... (normal) ou P... (Persona)
        return bool(c) and c[0].upper() in 'TP'
    olpns = {s(d, 'OlpnId') for tid, ls in linhas.items() if not tid.upper().startswith('PICK') for d in ls if s(d, 'OlpnId')}
    olpns |= {s(d, 'PlannedContainerId') for ls in linhas.values() for d in ls
              if s(d, 'PlannedContainerId') and not e_tote(s(d, 'PlannedContainerId'))}
    info = _info_olpns(list(olpns))
    cross = {i: s(o, 'CrossReferenceLpnId') for i, o in info.items() if s(o, 'CrossReferenceLpnId')}
    ordem = ['M3', 'M2', 'M1', 'MT']
    lista = []
    for t in tasks:
        tid = sv(t, 'TaskId')
        ls = linhas.get(tid, [])
        andares = sorted({floor_of(s(d, 'SourceLocationId')) for d in ls if e_andar(floor_of(s(d, 'SourceLocationId')))})
        o = floor_of(s(t, 'SourceLocationId'))
        if e_andar(o):
            andar_tarefa = o
        else:
            n = defaultdict(int)
            for d in ls:
                a = floor_of(s(d, 'SourceLocationId'))
                if e_andar(a):
                    n[a] += 1
            andar_tarefa = max(n.items(), key=lambda kv: (kv[1], -ordem.index(kv[0])))[0] if n else o
        persona = e_persona(sv(t, 'TransactionId')) or any(
            'perso' in sv(d, 'ResourceGroupId').lower() or sv(d, 'ResourceGroupId').lower().endswith('_per')
            or (s(d, 'PlannedContainerId') or '').upper().startswith('P') for d in ls)
        totes = {}
        for d in ls:
            c = s(d, 'PlannedContainerId')
            if not c:
                continue
            if e_tote(c):
                tote, olpn = c, None
            else:
                tote, olpn = cross.get(c, c), c
            e = totes.setdefault(tote, [set(), True, olpn, None])
            a = floor_of(s(d, 'SourceLocationId'))
            if e_andar(a):
                e[0].add(a)
            e[1] = e[1] and sv(d, 'Status') == '8000'
            if e[3] is None:
                e[3] = slot_da_linha(d)
        if tid.upper().startswith('PICK'):
            tempo = tempo_desde(s(t, 'UpdatedTimestamp'), 'tarefa atualizada')
        else:
            v = _olpn_mais_velha(ls, info)
            tempo = {'desde': v['desde'], 'legenda': f"oLPN criada {v['criada']}", 'titulo': f"oLPN {v['olpn']}"} if v else None
        abertas = [d for d in ls if sv(d, 'Status') != '8000']
        lista.append({
            'tarefa': tid, 'status': status_nome.get(sv(t, 'Status'), sv(t, 'StatusDescription')), 'transacao': t.get('TransactionId'),
            'usuario': usuario(t, 'CurrentUserId'), 'montou': usuario(t, 'CreatedBy'), 'carrinho': t.get('PickCartNumber'),
            'origem': t.get('SourceLocationId'), 'andar': andar_tarefa, 'andares': andares, 'multinivel': len(andares) > 1,
            'byorder': any('byorder' in sv(d, 'ResourceGroupId').lower() for d in ls) and not persona, 'persona': persona,
            'totes': [{'tote': k, 'andares': sorted(v[0]), 'coletado': v[1], 'olpn': v[2], 'slot': v[3]} for k, v in sorted(totes.items())],
            'linhas': len(ls), 'pecas': rnd(sum(f(d, 'Quantity') for d in ls)),
            'faltam': rnd(sum(max(f(d, 'Quantity') - f(d, 'CompletedQuantity'), 0) for d in abertas)),
            'linhas_faltam': len(abertas), 'tempo': tempo,
        })
    lista.sort(key=lambda x: (x['status'] != 'In Progress', str(x['carrinho'] or ''), x['tarefa']))
    conta = lambda st: sum(1 for x in lista if x['status'] == st)  # noqa: E731
    return {'atualizado_em': agora_iso(), 'total': len(lista),
            'por_status': {'In Progress': conta('In Progress'), 'Ready For Assignment': conta('Ready For Assignment')},
            'multinivel': sum(1 for x in lista if x['multinivel']), 'lista': lista}


# ------------------------------------------------------------------ Bulk / BY ORDER / Persona do turno

def turno_t3(dia=None):
    """(início, fim) do turno T3 no horário local: 22:00 até 06:08 do dia seguinte."""
    if dia is None:
        agora = agora_local()
        dia = agora.date() if agora.hour >= 22 else (agora - timedelta(days=1)).date()
    ini = datetime.combine(dia, datetime.min.time()).replace(hour=22)
    return ini, ini + timedelta(hours=8, minutes=8)


def _concluidas(transacoes, inicio, ate):
    return [m.tarefas_atualizadas('9000', tr, inicio, ate) for tr in transacoes]


def _bipado_das_wrpick(transacoes, inicio, ate):
    """WRPICK concluídas -> oLPNs das linhas -> PICK com esses oLPNs -> bipes (Pick) dessas PICK no turno."""
    wr = _concluidas(transacoes, inicio - timedelta(hours=12), ate)
    ids = sorted({sv(t, 'TaskId') for l in wr for t in l if sv(t, 'TaskId').upper().startswith('WRPICK')})
    det = m.detalhes(ids) if ids else []
    olpns = sorted({s(d, 'OlpnId') for d in det if s(d, 'OlpnId')})
    outras = m.detalhes_por_olpns(olpns) if olpns else []
    picks = sorted({sv(d, 'TaskId') for d in outras if sv(d, 'TaskId').upper().startswith('PICK')})
    return ids, (m.atividades_das_tarefas(picks, inicio, ate) if picks else [])


def _criterios_ecom(inicio, ate):
    """Multi x Single pelas peças bipadas. O critério (…MKC_Task…_Multi/_Single) vem do CRITERIA_ID das linhas da WRPICK."""
    listas = _concluidas(['Adidas_Pick_Cart_B2C', 'Adidas_Pick_Cart_PP'], inicio - timedelta(hours=12), ate)
    wr = {sv(t, 'TaskId').upper() for l in listas for t in l if sv(t, 'TaskId').upper().startswith('WRPICK')}
    det = m.detalhes(sorted(wr)) if wr else []
    tipo_da, campo = {}, None
    for d in det:
        tid, v = sv(d, 'TaskId').upper(), s(d, 'CriteriaId')
        if tid in tipo_da or not v:
            continue
        u = v.upper()
        if not ('MKC_TASK' in u or u.endswith('_MULTI') or u.endswith('_SINGLE')):
            continue
        campo = 'CriteriaId'
        area = 'FTW' if '_FTW' in u else ('AP' if '_AP' in u else '')
        tp = 'BYOrder' if 'BYORDER' in u else ('Multi' if 'MULTI' in u else ('Single' if 'SINGLE' in u else 'Outro'))
        tipo_da[tid] = f'{area} {tp}' if area else tp
    tipo_olpn = {}
    for d in det:
        tp = tipo_da.get(sv(d, 'TaskId').upper())
        if tp and s(d, 'OlpnId'):
            tipo_olpn.setdefault(s(d, 'OlpnId'), tp)
    outras = m.detalhes_por_olpns(list(tipo_olpn)) if tipo_olpn else []
    tipo_pick_tote, tipos_pick = {}, defaultdict(set)
    for d in outras:
        p, tp = sv(d, 'TaskId').upper(), tipo_olpn.get(s(d, 'OlpnId'))
        if not p.startswith('PICK') or not tp:
            continue
        tipos_pick[p].add(tp)
        if s(d, 'PlannedContainerId'):
            tipo_pick_tote[(p, s(d, 'PlannedContainerId').upper())] = tp
    rows = m.atividades_das_tarefas(list(tipos_pick), inicio, ate) if tipos_pick else []
    linhas, sem_tipo = defaultdict(lambda: [0, 0.0]), 0.0
    for r in rows:
        q, quando = f(r, 'Quantity'), hora_local(s(r, 'ActivityDateTime'))
        if q <= 0 or not quando or quando < inicio or quando > ate:
            continue
        p = sv(r, 'TaskId').upper()
        tp = tipo_pick_tote.get((p, sv(r, 'ContainerId').upper()))
        if not tp and len(tipos_pick.get(p, ())) == 1:
            tp = next(iter(tipos_pick[p]))
        if not tp:
            sem_tipo += q
            continue
        e = linhas[(tp, floor_of(s(r, 'SourceLocationId')) if s(r, 'SourceLocationId') else '—', quando.strftime('%H'))]
        e[0] += 1
        e[1] += q
    return {'campo': campo, 'sem_criterio': len(wr - set(tipo_da)), 'pecas_sem_tipo': rnd(sem_tipo),
            'linhas': [[t, a, h, n, rnd(pc)] for (t, a, h), (n, pc) in sorted(linhas.items())], 'atualizado_em': agora_iso()}


def extras_ecom():
    return guardado('extras_ecom', _extras_ecom)


def _por_hora(rows):
    h = defaultdict(float)
    for r in rows:
        t = hora_local(s(r, 'ActivityDateTime'))
        if t:
            h[t.strftime('%H')] += f(r, 'Quantity')
    return {k: rnd(v) for k, v in sorted(h.items())}


def _por_andar_hora(rows):
    h = defaultdict(float)
    for r in rows:
        t = hora_local(s(r, 'ActivityDateTime'))
        if t:
            h[f"{floor_of(s(r, 'SourceLocationId')) if s(r, 'SourceLocationId') else '—'}|{t:%H}"] += f(r, 'Quantity')
    return {k: rnd(v) for k, v in sorted(h.items())}


def _extras_ecom():
    inicio, fim = turno_t3()
    ate = min(fim, agora_local())
    bulk = m.atividades('Pick', ['Adidas_Pick_Cart_B2C_Bulk'], inicio, ate)
    ids, byo = _bipado_das_wrpick(['Adidas_Pick_Cart_B2C_BYOrder', 'Adidas_Pick_Cart_B2C_BYOrder_PP'], inicio, ate)
    ids_per, persona = _bipado_das_wrpick(PERSONA_TRANSACOES, inicio, ate)
    carrinhos = lambda rows: len({sv(r, 'TaskId') for r in rows if f(r, 'Quantity') > 0})  # noqa: E731
    dados = {
        'data_turno': inicio.strftime('%Y-%m-%d'), 'ate': ate.strftime('%Y-%m-%dT%H:%M:%S'),
        'bulk': {'pecas': rnd(sum(f(r, 'Quantity') for r in bulk)), 'por_hora': _por_hora(bulk)},
        'byorder': {'pecas': rnd(sum(f(r, 'Quantity') for r in byo)), 'carrinhos': carrinhos(byo), 'wrpick': len(ids),
                    'por_hora': _por_hora(byo), 'por_andar_hora': _por_andar_hora(byo)},
        'persona': {'pecas': rnd(sum(f(r, 'Quantity') for r in persona)), 'carrinhos': carrinhos(persona), 'wrpick': len(ids_per),
                    'por_hora_fora': _por_hora([r for r in persona if divisao_do_pick(s(r, 'ContainerId'), 'M1') is None]),
                    'por_hora': _por_hora(persona)},
        'atualizado_em': agora_iso(),
    }
    try:
        dados['criterios'] = _criterios_ecom(inicio, ate)
    except Exception as e:  # noqa: BLE001
        print('Multi/Single do E-commerce falhou:', e)
    return dados


# ------------------------------------------------------------------ Totes das tarefas com resource batch -> putwall

ARQ_RASTREIO = os.path.join(config.PASTA_DADOS, 'rastreio_batch.json')
_trava = threading.Lock()
_estado = {'totes': None, 'atualizado': 0.0, 'atualizado_em': None, 'erro': None}


def eh_servico(r):
    return chave_usuario(usuario(r, 'UserId')) == USUARIO_PUTWALL


def eh_flw(r):
    return sv(r, 'TargetLocationId').upper().startswith('FLW')


def eh_obpw(r):
    return sv(r, 'TaskId').upper().startswith('OBPW') and eh_flw(r)


def _totes():
    if _estado['totes'] is None:
        try:
            with open(ARQ_RASTREIO, encoding='utf-8') as fh:
                _estado['totes'] = OrderedDict((f"{e['tote']}|{e['tarefa']}", e) for e in json.load(fh))
        except (OSError, ValueError):
            _estado['totes'] = OrderedDict()
    return _estado['totes']


def _novo(tote, tarefa, agora_s):
    return {'tote': tote, 'tarefa': tarefa, 'batches': [], 'andar': '', 'separador': '', 'carrinho': None, 'status_tarefa': '',
            'aberta': False, 'visto_em': agora_s, 'ultimo_visto': agora_s, 'saiu_em': None, 'estado': 'aguardando', 'picks': 0,
            'primeiro_pick': None, 'ultimo_pick': None, 'chegada': None, 'local_chegada': None, 'target': None,
            'usuario_putwall': None, 'tarefa_putwall': None, 'hora_putwall': None}


def _atualizar_rastreio():
    totes = _totes()
    dados = resource_batch()
    agora = agora_local()
    agora_s = iso(agora)
    vistos = set()
    for andar in dados['andares']:
        for x in andar['lista']:
            for tote, batch in x['tote_batch'].items():
                tote = tote.strip().upper()
                if not tote.startswith('T'):
                    continue
                k = f"{tote}|{x['tarefa']}"
                vistos.add(k)
                e = totes.setdefault(k, _novo(tote, x['tarefa'], agora_s))
                if batch:
                    e['batches'] = sorted(set(e['batches']) | {batch})
                e['andar'] = andar['andar']
                e['separador'] = x['usuario'] or e['separador']
                e['carrinho'] = x['carrinho'] or e['carrinho']
                e['status_tarefa'] = x['status'] or ''
                e['aberta'] = True
                e['saiu_em'] = None
                e['ultimo_visto'] = agora_s
    for k, e in totes.items():
        if k not in vistos and e['aberta']:
            e['aberta'] = False
            e['saiu_em'] = agora_s

    def antes(t, h):
        d = ler_iso(t) if t else None
        return d is not None and agora - d > timedelta(hours=h)
    for k in [k for k, e in totes.items() if (e['estado'] == 'putwall' and antes(e['chegada'], 6))
              or (e['estado'] == 'sem_pick' and antes(e['saiu_em'], 1)) or antes(e['visto_em'], 48)]:
        totes.pop(k)
    pendentes = sorted({e['tote'] for e in totes.values() if e['estado'] != 'putwall' or not e['target']})
    if not pendentes:
        return
    mais_velho = min((ler_iso(e['visto_em']) for e in totes.values() if ler_iso(e['visto_em'])), default=agora)
    inicio = max(mais_velho - timedelta(hours=6), agora - timedelta(hours=72))
    por_tote, obpw = _registros_dos_totes(pendentes, inicio, agora)
    for e in totes.values():
        if e['estado'] == 'putwall' and e['target']:
            continue
        regs = por_tote.get(e['tote'], [])
        picks = [h for h, r in regs if sv(r, 'TaskId').upper() == e['tarefa'].upper() and not eh_servico(r)]
        e['picks'] = len(picks)
        e['primeiro_pick'] = iso(picks[0]) if picks else None
        e['ultimo_pick'] = iso(picks[-1]) if picks else None
        if not picks:
            e['estado'] = 'sem_pick' if not e['aberta'] else ('em_separacao' if e['status_tarefa'] == 'In Progress' else 'aguardando')
            continue
        fim_pick = picks[-1]

        def outra_volta(r):
            return not eh_servico(r) and sv(r, 'TransactionTypeId') in ('Pick', 'MakePickCart') and sv(r, 'TaskId').upper() != e['tarefa'].upper()
        depois = []
        for h, r in regs:
            if h < fim_pick:
                continue
            if outra_volta(r):
                break
            depois.append((h, r))
        fim_volta = next((h for h, r in regs if h >= fim_pick and outra_volta(r)), None)
        servico = next(((h, s(r, 'TargetLocationId')) for h, r in depois if eh_servico(r)), None)
        pw = next(((h, sv(r, 'TargetLocationId'), usuario(r, 'UserId'), sv(r, 'TaskId')) for h, r in depois if eh_obpw(r)), None)
        if not pw:
            for h, d in obpw.get(e['tote'], []):
                if h >= fim_pick and (fim_volta is None or h < fim_volta) and eh_flw(d):
                    pw = (h, sv(d, 'TargetLocationId'), usuario(d, 'CurrentUserId') or usuario(d, 'UserId'), sv(d, 'TaskId'))
                    break
        if servico:
            e['chegada'], e['local_chegada'] = iso(servico[0]), servico[1]
        if pw:
            e['chegada'] = e['chegada'] or iso(pw[0])
            e['target'], e['usuario_putwall'], e['tarefa_putwall'], e['hora_putwall'] = pw[1], pw[2], pw[3], iso(pw[0])
        e['estado'] = 'putwall' if e['chegada'] else ('em_separacao' if e['aberta'] else 'a_caminho')


def _registros_dos_totes(totes, inicio, ate):
    """Activity Tracking dos totes e linhas OBPW (putwall) com eles, por tote, em ordem de hora."""
    por_tote, obpw = defaultdict(list), defaultdict(list)
    for r in m.atividades_dos_containers(totes, inicio, ate):
        h = hora_local(s(r, 'ActivityDateTime'))
        if s(r, 'ContainerId') and h:
            por_tote[s(r, 'ContainerId').strip().upper()].append((h, r))
    for d in m.detalhes_putwall_por_totes(totes, inicio, ate):
        h = hora_local(s(d, 'UpdatedTimestamp') or s(d, 'CreatedTimestamp'))
        if s(d, 'SourceContainerId') and s(d, 'TargetLocationId') and h:
            obpw[s(d, 'SourceContainerId').strip().upper()].append((h, d))
    for v in list(por_tote.values()) + list(obpw.values()):
        v.sort(key=lambda x: x[0])
    return por_tote, obpw


def totes_batch(agora_mesmo=False):
    with _trava:
        if time.time() - _estado['atualizado'] >= (5 if agora_mesmo else 50):
            try:
                _atualizar_rastreio()
                _estado['atualizado_em'] = agora_iso()
                _estado['erro'] = None
                with open(ARQ_RASTREIO, 'w', encoding='utf-8') as fh:
                    json.dump(list(_totes().values()), fh)
            except Exception as ex:  # noqa: BLE001
                if _estado['atualizado_em'] is None:
                    raise
                _estado['erro'] = str(ex)
            _estado['atualizado'] = time.time()
        lista = list(_totes().values())
    ordem = {'a_caminho': 0, 'em_separacao': 1, 'aguardando': 2, 'putwall': 3}
    putwall = sorted([e for e in lista if e['estado'] == 'putwall'], key=lambda e: (e['chegada'] or ''), reverse=True)
    outros = sorted([e for e in lista if e['estado'] != 'putwall'], key=lambda e: (ordem.get(e['estado'], 4), e['ultimo_pick'] or '', e['tote']))
    lista = [e for e in outros if ordem.get(e['estado'], 4) < 3] + putwall + [e for e in outros if ordem.get(e['estado'], 4) > 3]
    conta = lambda st: sum(1 for x in lista if x['estado'] == st)  # noqa: E731
    return {'totes': lista, 'contagem': {k: conta(k) for k in ('a_caminho', 'em_separacao', 'aguardando', 'putwall', 'sem_pick')},
            'atualizado_em': _estado['atualizado_em'], 'erro': _estado['erro']}
