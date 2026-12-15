# -*- coding: utf-8 -*-
"""Escalas e o "turno" dos dados: a regra do turno do Dashboard Produção
(T1 06h–15h, T2 15h–22h, T3 22h–06h; almoço 11h e 19h, janta do T3 00h)."""
from datetime import timedelta

from .manhattan.consultas import agora_local

DIVS = ['FTW', 'APP/HDW', 'ECOM']


def _hs(de, n):
    return [f'{(de + i) % 24:02d}' for i in range(n)]


ESCALAS = {
    'T1': {'nome': 'T1', 'inicio': 6, 'fim': 15, 'horas': _hs(6, 9), 'pasta': 't1/', 'janta': 11, 'pre': 't1_'},
    'T2': {'nome': 'T2', 'inicio': 15, 'fim': 22, 'horas': _hs(15, 7), 'pasta': 't2/', 'janta': 19, 'pre': 't2_'},
    'T3': {'nome': 'T3', 'inicio': 22, 'fim': 6, 'horas': ['22', '23', '00', '01', '02', '03', '04', '05'], 'pasta': '', 'janta': 0,
           'pre': ''},
}
# O coletor lê todos
TURNOS_DASHBOARD = ['T1', 'T2', 'T3']


def escala(nome):
    nome = (nome or '').upper()
    return nome if nome in ESCALAS else escala_do_relogio()


FOLGA_TROCA = 8  # minutos depois do fim em que o turno que acabou ainda é o "atual" (06h08, 15h08, 22h08)


def escala_do_relogio(agora=None, folga=FOLGA_TROCA):
    """Turno de agora pela regra do Dashboard; o que acabou vale até `folga` minutos depois do fim."""
    a = agora or agora_local()
    m = (a.hour * 60 + a.minute - folga) % 1440
    return 'T1' if 360 <= m < 900 else 'T2' if 900 <= m < 1320 else 'T3'


def _na_faixa(m, ini, fim):
    return ini <= m < fim if ini < fim else (m >= ini or m < fim)


def turno_atual(esc='T3', agora=None):
    """Turno = dia em que começou (agora - início). Até essa hora do dia seguinte ainda é o último."""
    agora = agora or agora_local()
    return (agora - timedelta(hours=ESCALAS[escala(esc)]['inicio'])).strftime('%Y-%m-%d')


def dentro_do_turno(esc='T3', agora=None, folga=30):
    """Do começo até `folga` minutos depois do fim (06h30, 15h30, 22h30)."""
    agora = agora or agora_local()
    e = ESCALAS[escala(esc)]
    return _na_faixa(agora.hour * 60 + agora.minute, e['inicio'] * 60, e['fim'] * 60 + folga)


def turno_da_meta(esc='T3', agora=None):
    """Durante o turno vale o que está rodando; fora dele, o próximo (hoje, ou amanhã se o de hoje já passou)."""
    agora = agora or agora_local()
    if dentro_do_turno(esc, agora):
        return turno_atual(esc, agora)
    depois = agora.hour >= ESCALAS[escala(esc)]['inicio']
    return (agora + timedelta(days=1 if depois else 0)).strftime('%Y-%m-%d')
