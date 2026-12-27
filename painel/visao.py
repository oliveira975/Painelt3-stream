# -*- coding: utf-8 -*-
"""Contas da Visão geral, sem tela: usadas pelo Streamlit (paginas/visao_geral.py) e pela web (web/telas/visao.py)."""
import re
from datetime import timedelta

from . import calculos as C
from .manhattan.consultas import agora_local

JANELA_PICKERS_MIN = 15
REF_ANDAR_ECOM = {'MT': 70, 'M1': 70, 'M2': 140, 'M3': 140}   # pç/picker/h para prever a limpeza da tela
CORES_DISP = {'Para montar': '#5b5bd6', 'Alpar': '#3e9b8a', 'Em progresso': '#d08b3e', 'Carrinhos montados': '#7a8796', 'Held': '#b9bec7'}


def frase_disponivel(l):
    """(tom, frase) em português simples, para quem não lê o gráfico: dá ou não dá para bater a meta com o que tem."""
    if l['falta'] is None:
        return ('', f'{C.fmt(l["disp"])} peças disponíveis' + ('' if l['extra'] else ' · sem meta definida'))
    if l['falta'] == 0:
        return ('ok', f'✅ Meta batida · ainda há {C.fmt(l["disp"])} peças disponíveis')
    if l['saldo'] >= 0:
        return ('ok', f'✅ Dá para bater a meta: tem {C.fmt(l["disp"])} peças e faltam {C.fmt(l["falta"])} · sobram {C.fmt(l["saldo"])}')
    return ('ruim', f'⚠️ Não dá para bater a meta: tem {C.fmt(l["disp"])} peças, faltam {C.fmt(l["falta"])} · '
                    f'precisa liberar mais {C.fmt(-l["saldo"])} peças')


def resumo(esc, est, producao, horas, peso):
    """Um item por divisão: produção por hora, feito, meta, % e meta ajustada de cada hora."""
    agora_h = C.hora_agora()
    frac = C.fracao_do_turno(esc)
    out = []
    for d in C.DIVS:
        por_hora = [C.num((producao.get(d) or {}).get(h)) for h in horas]
        feito = sum(por_hora)
        meta = C.num((est.get('meta') or {}).get(d))
        aj = C.meta_ajustada(dict(zip(horas, por_hora)), meta, peso, agora_h) if meta else {}
        out.append({'d': d, 'nome': C.NOME[d], 'por_hora': por_hora, 'feito': feito, 'meta': meta,
                    'pct': feito / meta if meta else None, 'no_ritmo': feito >= meta * frac if meta else None,
                    'meta_hora': [round(aj[h]) if h in aj else None for h in horas]})
    return out


def extras_do_turno(est, f):
    """Foto extras_ecom (BULK, BYOrder, Persona) só se for do turno que está na tela."""
    x = f.get('extras_ecom')
    return x if (x or {}).get('data_turno') == est.get('turno') else None


def previsao_limpa(falta, por_hora_base):
    if not por_hora_base or por_hora_base <= 0 or falta <= 0:
        return None
    t, resta = agora_local(), falta
    for _ in range(12):
        if t.hour == 6:
            return None
        por_hora = por_hora_base * (0.5 if t.hour == 0 else 1)
        min_resta = 60 - t.minute
        if por_hora * min_resta / 60 >= resta:
            return t + timedelta(hours=resta / por_hora)
        resta -= por_hora * min_resta / 60
        t = (t + timedelta(minutes=min_resta)).replace(second=0, microsecond=0)
    return None


def pickers_ecom(ultimo_bip):
    """Pickers do Ecom em cada andar: último bip (de qualquer divisão) no Ecom daquele andar nos últimos 15 min."""
    ult = {}
    for div, ops in (ultimo_bip or {}).items():
        for op, x in (ops or {}).items():
            t = C.ler_data((x or {}).get('ultimo'))
            if t and (op not in ult or t > ult[op][2]):
                ult[op] = (div, (x or {}).get('andar') or '', t)
    agora = agora_local()
    out = {}
    for div, andar, t in ult.values():
        if div == 'ECOM' and andar and (agora - t).total_seconds() <= JANELA_PICKERS_MIN * 60:
            out[andar] = out.get(andar, 0) + 1
    return out


def pecas_ecom(f):
    tarefas = f['tarefas']
    out = {a: {'montar': sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('pecas')) for t in ('B2C', 'PP')), 'progresso': 0} for a in C.ANDARES}
    b2c = ((f.get('em_progresso') or {}).get('lados') or {}).get('B2C')
    if b2c:
        for a, v in (b2c.get('andares') or {}).items():
            if a in out:
                out[a]['progresso'] += C.num((v or {}).get('faltam'))
        for t in b2c.get('lista') or []:
            if not re.search(r'byorder|_per(_m)?$', t.get('transacao') or '', re.I):
                continue
            ands = [a for a in (t.get('andares') or []) if a in out]
            for a in ands:
                out[a]['progresso'] -= C.num(t.get('faltam')) / len(ands)
    for a in out:
        out[a]['progresso'] = max(0, round(out[a]['progresso']))
        out[a]['total'] = out[a]['montar'] + out[a]['progresso']
    return out


def tempo_ecom(andar, pecas, pickers):
    p = pecas.get(andar) or {'total': 0}
    n = pickers.get(andar, 0)
    if not p['total']:
        return 'nada na tela'
    if not n:
        return 'sem picker'
    fim = previsao_limpa(p['total'], n * REF_ANDAR_ECOM.get(andar, 120))
    if not fim:
        return 'não limpa até 06h'
    m = max(1, round((fim - agora_local()).total_seconds() / 60))
    return f'≈ {C.duracao(m / 60)} ({fim.strftime("%H:%M")})'


def carrinhos_ecom(est, f):
    """Linhas da tabela de carrinhos do E-commerce por andar (com os andares que têm picker mas nada para montar)."""
    pickers = pickers_ecom(est.get('ultimoBip') or {})
    rows = C.carrinhos_ecom(f['tarefas'])
    for a in C.ANDARES:
        if pickers.get(a) and not any(r['andar'] == a for r in rows):
            rows.append({'andar': a, 'amarelo': 0, 'azul': 0, 'carrinhos': 0})
    rows.sort(key=lambda r: C.ANDARES.index(r['andar']))
    pecas = pecas_ecom(f) if rows else {}
    return [{'andar': r['andar'], 'carrinhos': int(r['carrinhos']), 'amarelo': int(r['amarelo']), 'azul': int(r['azul']),
             'pickers': pickers.get(r['andar'], 0), 'limpar': tempo_ecom(r['andar'], pecas, pickers)} for r in rows]


def sem_tela(est, producao, horas):
    agora_h = C.hora_agora()
    hora_atual = agora_h if agora_h in horas else None
    return [{**C.sem_tela(d, est.get('laborHora') or {}, est.get('meiaHora') or {}, producao.get(d) or {}, horas, hora_atual),
             'nome': C.NOME[d]} for d in C.DIVS]
