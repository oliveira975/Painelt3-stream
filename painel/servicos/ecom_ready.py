# -*- coding: utf-8 -*-
"""Tarefas Ready do E-commerce por andar e hora em que foram liberadas + aviso de liberação.
Port de worker/src/ecomReady.js: lê a foto para_montar (lista ecom) e grava a chave "ecom_ready" no painel."""
import math
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import select

from ..db import sessao_local
from ..models_local import ManhattanHora, Painel, TarefasMontar, UltimoBip

MIN_AVISO = 10
ANDARES = ['MT', 'M1', 'M2', 'M3']
ATIVO_MIN = 15
REF_ANDAR = {'MT': 70, 'M1': 70, 'M2': 140, 'M3': 140}


def _ms_utc(t):
    try:
        return datetime.strptime(str(t)[:19], '%Y-%m-%dT%H:%M:%S').timestamp() * 1000 if t else math.nan
    except ValueError:
        return math.nan


def _utc_ms(dt):
    return (dt - datetime(1970, 1, 1)).total_seconds() * 1000


def _hora_br(ms):
    return (datetime(1970, 1, 1) + timedelta(milliseconds=ms) - timedelta(hours=3)).strftime('%Y-%m-%dT%H')


def _iso(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S.') + f'{dt.microsecond // 1000:03d}Z'


def _ler_iso(t):
    try:
        t = str(t).replace('Z', '')
        base = t[:19]
        d = datetime.strptime(base, '%Y-%m-%dT%H:%M:%S')
        if len(t) > 19 and t[19] in '+-' or (len(t) > 23 and t[-6] in '+-'):
            sinal = t[-6]
            hh, mm = int(t[-5:-3]), int(t[-2:])
            delta = timedelta(hours=hh, minutes=mm)
            d = d - delta if sinal == '+' else d + delta
        return d
    except (ValueError, IndexError):
        return None


def _fmt(n):
    return f'{round(n or 0):,}'.replace(',', '.')


def _duracao(h):
    if h is None or not math.isfinite(h):
        return '—'
    if h < 1:
        return f'~{max(5, round(h * 60 / 5) * 5)} min'
    return f'~{int(h)}h{round((h % 1) * 60):02d}'


def _contexto(turno, agora, esc='T3'):
    with sessao_local() as s:
        tarefas = [(t.andar, t.tarefas, t.pecas) for t in s.scalars(select(TarefasMontar).where(TarefasMontar.tipo.in_(['B2C', 'PP'])))]
        bips = [(b.operador, b.ultimo, b.andar) for b in s.scalars(select(UltimoBip).filter_by(escala=esc, divisao='ECOM', data_turno=turno))]
        mh = [(r.operador, r.hora, r.pecas) for r in s.scalars(select(ManhattanHora).filter_by(escala=esc, divisao='ECOM', data_turno=turno))
              if r.pecas >= 20]
        ep = s.get(Painel, 'em_progresso')
        em_prog = ep.dados if ep else None
    tela = {a: {'tarefas': 0, 'pecas': 0.0} for a in ANDARES}
    for andar, n, pc in tarefas:
        if andar in tela:
            tela[andar]['tarefas'] += n or 0
            tela[andar]['pecas'] += pc or 0
    b2c = ((em_prog or {}).get('lados') or {}).get('B2C') or {}
    for a, v in (b2c.get('andares') or {}).items():
        if a in tela:
            tela[a]['pecas'] += (v or {}).get('faltam') or 0
    import re
    for t in b2c.get('lista') or []:
        if not re.search(r'byorder|_per(_m)?$', t.get('transacao') or '', re.I):
            continue
        ands = [a for a in (t.get('andares') or []) if a in tela]
        for a in ands:
            tela[a]['pecas'] = max(0, tela[a]['pecas'] - (t.get('faltam') or 0) / len(ands))
    h_agora = (agora - timedelta(hours=3)).strftime('%H')
    ordem_h = lambda h: int(h) + 24 if int(h) < 12 else int(h)  # noqa: E731
    horas_op = defaultdict(list)
    for op, h, pc in mh:
        if str(h).zfill(2) != h_agora:
            horas_op[op].append((h, pc))
    ritmo_op = {}
    for op, l in horas_op.items():
        ult = sorted(l, key=lambda r: -ordem_h(r[0]))[:2]
        ritmo_op[op] = round(sum(p for _, p in ult) / len(ult))
    pickers = {a: [] for a in ANDARES}
    for op, ultimo, andar in bips:
        a = (andar or '').upper()
        u = _ler_iso(ultimo)
        if a not in pickers or not u or (agora - u).total_seconds() / 60 > ATIVO_MIN:
            continue
        pickers[a].append({'login': op, 'ritmo': ritmo_op.get(op) or REF_ANDAR[a], 'medido': op in ritmo_op})
    for a in ANDARES:
        pickers[a].sort(key=lambda p: -p['ritmo'])
    return tela, pickers


def _analisar(ctx, andar):
    tela, pickers = ctx
    if andar not in tela:
        return {}
    pc = tela[andar]['pecas']
    aqui = pickers[andar]
    cap = sum(p['ritmo'] for p in aqui)
    horas = pc / cap if cap > 0 else math.inf
    ritmo_medio = cap / len(aqui) if aqui else REF_ANDAR[andar]
    r = {'tela': round(pc), 'pickers': len(aqui), 'capacidade': round(cap), 'zeraHoras': round(horas, 2) if math.isfinite(horas) else None}
    txt = f'Tela do {andar} agora: {_fmt(pc)} pç. ' + (
        f"{len(aqui)} picker{'s' if len(aqui) > 1 else ''} do ECOM coletando (≈ {_fmt(cap)} pç/h) → zera em {_duracao(horas)}."
        if aqui else f'Ninguém do ECOM coletando no {andar}.')
    if horas <= 1:
        return {**r, 'texto': txt + ' Dá conta em 1 hora.'}
    faltam = max(1, math.ceil(pc / ritmo_medio) - len(aqui))
    r['faltam'] = faltam
    txt += f" Para zerar em 1 hora precisa de mais {faltam} picker{'s' if faltam > 1 else ''}."
    outros = sorted([a for a in ANDARES if a != andar and pickers[a]], key=lambda a: (tela[a]['tarefas'], tela[a]['pecas']))
    if not outros:
        return {**r, 'texto': txt + ' Nenhum outro andar tem picker do ECOM coletando.'}
    outro = outros[0]
    la = pickers[outro]
    r['de'] = {'andar': outro, 'tarefas': tela[outro]['tarefas'], 'pecas': round(tela[outro]['pecas']), 'pickers': la}
    txt += (f" Andar com menos tarefas: {outro} ({_fmt(tela[outro]['tarefas'])} tarefas, {_fmt(tela[outro]['pecas'])} pç), "
            f"{len(la)} picker{'s' if len(la) > 1 else ''} do ECOM coletando: "
            + ', '.join(f"{p['login']} ({_fmt(p['ritmo'])} pç/h{'' if p['medido'] else ', ritmo de referência'})" for p in la) + '.')
    cenarios, soma = [], cap
    for i in range(min(len(la), 4)):
        soma += la[i]['ritmo']
        cenarios.append({'n': i + 1, 'horas': round(pc / soma, 2)})
    r['cenarios'] = cenarios

    def nome(c):
        if c['n'] == 1:
            return la[0]['login']
        return f"os {c['n']}" if c['n'] == len(la) else f"mais {la[c['n'] - 1]['login']}"
    txt += f' Remanejando pro {andar}: ' + '; '.join(f"{nome(c)} → zera em {_duracao(c['horas'])}" for c in cenarios) + '.'
    return {**r, 'texto': txt}


def atualizar(turno=None, agora=None, esc='T3'):
    agora = agora or datetime.utcnow()
    with sessao_local() as s:
        foto = s.get(Painel, 'para_montar')
        lista = (foto.dados or {}).get('ecom') if foto else None
        foto_em = foto.atualizado_em if foto else None
        e = s.get(Painel, 'ecom_ready')
        est = dict(e.dados) if e and e.dados else {}
    if not isinstance(lista, list):
        return {'pulou': 'foto sem a lista ecom'}
    if (agora - foto_em).total_seconds() > 15 * 60:
        return {'pulou': 'foto do Para montar velha'}
    vistos = est.get('vistos') or {}
    coortes = est.get('coortes') or {}
    primeira = 'vistos' not in est
    em = _ler_iso(est.get('em')) if est.get('em') else None
    sem_aviso = primeira or not em or (agora - em).total_seconds() > 30 * 60
    min_agora = int(_utc_ms(agora) // 60000)
    atuais, novas, ready = set(), {}, {}
    for x in lista:
        if not isinstance(x, list) or not x or not x[0]:
            continue
        tid, andar0, atualizada, pecas0 = x[0], x[1], x[2], x[3]
        criada = x[5] if len(x) > 5 else None
        andar = andar0 if andar0 in ANDARES else '?'
        pecas = float(pecas0 or 0)
        atuais.add(tid)
        v = vistos.get(tid)
        if not v:
            ms = _ms_utc(atualizada)
            if not math.isfinite(ms):
                ms = _ms_utc(criada)
            if not math.isfinite(ms):
                ms = _utc_ms(agora)
            h = _hora_br(ms)
            v = vistos[tid] = [h, andar, pecas, min_agora]
            c = coortes.setdefault(f'{h}|{andar}', {'caiu': 0, 'pc': 0})
            c['caiu'] += 1
            c['pc'] += pecas
            if not sem_aviso:
                nv = novas.setdefault(andar, {'n': 0, 'pc': 0, 'horas': set()})
                nv['n'] += 1
                nv['pc'] += pecas
                nv['horas'].add(h)
        r = ready.setdefault(f'{v[0]}|{andar}', {'n': 0, 'pc': 0})
        r['n'] += 1
        r['pc'] += pecas
    for tid in [t for t, v in vistos.items() if t not in atuais and min_agora - v[3] > 16 * 60]:
        vistos.pop(tid)
    limite = _hora_br(_utc_ms(agora) - 36 * 3600000)
    for k in [k for k in coortes if k.split('|')[0] < limite]:
        coortes.pop(k)
    liberacoes = [l for l in (est.get('liberacoes') or []) if _ler_iso(l.get('em')) and (agora - _ler_iso(l['em'])).total_seconds() < 48 * 3600]
    agora_iso = _iso(agora)
    lib = [(a, nv) for a, nv in novas.items() if nv['n'] >= MIN_AVISO]
    ctx = None
    if lib and turno:
        try:
            ctx = _contexto(turno, agora, esc)
        except Exception:  # noqa: BLE001
            ctx = None
    for andar, nv in lib:
        l = {'chave': f'ecom-lib-{andar}-{agora_iso}', 'em': agora_iso, 'andar': andar, 'tarefas': nv['n'], 'pecas': round(nv['pc']),
             'horas': sorted(nv['horas'])}
        if ctx:
            l.update(_analisar(ctx, andar))
        liberacoes.append(l)
    dados = {'vistos': vistos, 'coortes': coortes, 'ready': ready, 'liberacoes': liberacoes[-60:], 'em': agora_iso,
             'foto_em': _iso(foto_em), 'min_aviso': MIN_AVISO}
    with sessao_local() as s:
        e = s.get(Painel, 'ecom_ready')
        if e is None:
            s.add(Painel(chave='ecom_ready', dados=dados, atualizado_em=agora.replace(microsecond=0)))
        else:
            e.dados, e.atualizado_em = dados, agora.replace(microsecond=0)
    return {'tarefas': len(atuais), 'novas': {a: x['n'] for a, x in novas.items()}, 'primeira': primeira}
