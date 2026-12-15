# -*- coding: utf-8 -*-
"""Estado do turno no mesmo formato do t3-supabase.js (o front lê /api/turno no lugar do Supabase + Realtime)
e o histórico (o que a função t3_historico_v2 do Supabase devolvia)."""
from collections import defaultdict

from sqlalchemy import select

from ..db import sessao_local
from ..models_local import (LaborHora, LaborPlan, ManhattanHora, Meta, MeiaHora, Oculto, ProducaoHora, TarefasMontar, Top10,
                            Top10Hora, UltimoBip, UsersHora)
from ..turno import ESCALAS, turno_atual


def _z(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S') + 'Z' if dt else None


def estado_turno(esc='T3', turno=None):
    turno = turno or turno_atual(esc)
    e = {'turno': turno, 'producao': {}, 'meta': {}, 'top10': {}, 'top10hora': {}, 'usersHora': {}, 'laborPlan': {},
         'laborAtualizado': None, 'laborHora': {}, 'tarefas': {}, 'tarefasAtualizado': None, 'manhattanHora': {},
         'meiaHora': {}, 'ultimoBip': {}, 'metaExtra': {}, 'ocultos': []}
    filtro = lambda m: m.escala == esc  # noqa: E731
    with sessao_local() as s:
        for r in s.scalars(select(ProducaoHora).where(filtro(ProducaoHora), ProducaoHora.data_turno == turno)):
            e['producao'].setdefault(r.divisao, {})[r.hora] = r.pecas
        for r in s.scalars(select(Meta).where(filtro(Meta), Meta.data_turno == turno)):
            (e['metaExtra'] if r.divisao == 'BYORDER' else e['meta'])[r.divisao] = r.meta
        listas = defaultdict(list)
        for r in s.scalars(select(Top10).where(filtro(Top10), Top10.data_turno == turno)):
            listas[r.divisao].append({'user': r.operador, 'total': r.total, 'horas': r.horas})
        for d, l in listas.items():
            e['top10'][d] = sorted(l, key=lambda x: (-x['total'], x['user']))
        for r in s.scalars(select(Top10Hora).where(filtro(Top10Hora), Top10Hora.data_turno == turno)):
            e['top10hora'].setdefault(r.divisao, {}).setdefault(r.operador, {})[r.hora] = r.pecas
        for r in s.scalars(select(UsersHora).where(filtro(UsersHora), UsersHora.data_turno == turno)):
            e['usersHora'].setdefault(r.divisao, {})[r.hora] = r.operadores
        for r in s.scalars(select(LaborPlan)):
            e['laborPlan'][r.chave] = r.pecas
            if r.atualizado_em and (not e['laborAtualizado'] or _z(r.atualizado_em) > e['laborAtualizado']):
                e['laborAtualizado'] = _z(r.atualizado_em)
        if True:
            for r in s.scalars(select(LaborHora).where(LaborHora.data_turno == turno, LaborHora.hora.in_(ESCALAS[esc]['horas']))):
                e['laborHora'].setdefault(r.chave, {})[r.hora] = {'min': r.pecas_min, 'ultima': r.pecas_ultima,
                                                                  'seg': r.seg_sem_tela or 0, 'quartos': r.seg_quartos or {}}
        for r in s.scalars(select(TarefasMontar)):
            e['tarefas'].setdefault(r.tipo, {})[r.andar] = {'tarefas': r.tarefas, 'enderecos': r.enderecos, 'pecas': r.pecas,
                                                            'quantidades': r.quantidades or {}}
            if r.atualizado_em and (not e['tarefasAtualizado'] or _z(r.atualizado_em) > e['tarefasAtualizado']):
                e['tarefasAtualizado'] = _z(r.atualizado_em)
        for r in s.scalars(select(ManhattanHora).where(filtro(ManhattanHora), ManhattanHora.data_turno == turno)):
            e['manhattanHora'].setdefault(r.divisao, {}).setdefault(r.operador, {})[r.hora] = r.pecas
        for r in s.scalars(select(MeiaHora).where(filtro(MeiaHora), MeiaHora.data_turno == turno)):
            e['meiaHora'].setdefault(r.divisao, {})[r.slot] = {'operadores': r.operadores, 'pecas': r.pecas}
        for r in s.scalars(select(UltimoBip).where(filtro(UltimoBip), UltimoBip.data_turno == turno)):
            e['ultimoBip'].setdefault(r.divisao, {})[r.operador] = {'ultimo': r.ultimo, 'pecas': r.pecas, 'andar': r.andar}
        e['ocultos'] = [{'divisao': o.divisao, 'operador': o.operador} for o in s.scalars(select(Oculto))]
    return e


def historico(esc, de, ate):
    """{turnos: [{d, meta: {div: n}, operadores: {div: {op: {hora: pç}}}, meia: {div: {slot: [ops, pç]}},
    semtela: {div: {hora: [seg, quartos]}}}]} — o formato do t3_historico_v2."""
    turnos = defaultdict(lambda: {'meta': {}, 'operadores': {}, 'meia': {}, 'semtela': {}})
    with sessao_local() as s:
        per = lambda m: (m.escala == esc, m.data_turno >= de, m.data_turno <= ate)  # noqa: E731
        for r in s.scalars(select(Meta).where(*per(Meta))):
            if r.divisao != 'BYORDER':
                turnos[r.data_turno]['meta'][r.divisao] = r.meta
        for r in s.scalars(select(ManhattanHora).where(*per(ManhattanHora))):
            turnos[r.data_turno]['operadores'].setdefault(r.divisao, {}).setdefault(r.operador, {})[r.hora] = r.pecas
        for r in s.scalars(select(MeiaHora).where(*per(MeiaHora))):
            turnos[r.data_turno]['meia'].setdefault(r.divisao, {})[r.slot] = [r.operadores, r.pecas]
        if True:
            for r in s.scalars(select(LaborHora).where(LaborHora.data_turno >= de, LaborHora.data_turno <= ate,
                                                       LaborHora.hora.in_(ESCALAS[esc]['horas']))):
                div = r.chave.replace('TAREFAS_', '').replace('MONTAR_', '')
                turnos[r.data_turno]['semtela'].setdefault(div, {})[r.hora] = [r.seg_sem_tela or 0, r.seg_quartos or {}]
    return {'turnos': [dict(d=k, **v) for k, v in sorted(turnos.items())]}
