# -*- coding: utf-8 -*-
"""Escalas e o "turno" dos dados: a regra do turno do Dashboard Produção, com a escala 5x2
(T1 06h–15h, T2 15h–22h, T3 21:36–06h, Marshall 19h–06h; almoço 11h e 19h, janta do T3 00h).

Quem é de qual turno sai da primeira coleta da pessoa desde as 15h (ver CLASSES):
  antes das 19h = T2 · das 19h às 21:35 = Marshall · a partir das 21:36 = T3.
O T2 conta o T2 e o Marshall até 21:59:59; o T3 conta o T3 desde 21:36 e todo mundo a partir das 22h;
o Marshall conta só o Marshall, das 19h às 06h."""
from datetime import datetime, timedelta

from .manhattan.consultas import agora_local

DIVS = ['FTW', 'APP/HDW', 'ECOM']


def _hs(de, n):
    return [f'{(de + i) % 24:02d}' for i in range(n)]


ESCALAS = {
    'T1': {'nome': 'T1', 'inicio': 6, 'fim': 15, 'horas': _hs(6, 9), 'pasta': 't1/', 'janta': 11, 'pre': 't1_'},
    'T2': {'nome': 'T2', 'inicio': 15, 'fim': 22, 'horas': _hs(15, 7), 'pasta': 't2/', 'janta': 19, 'pre': 't2_'},
    'T3': {'nome': 'T3', 'inicio': 21, 'ini_min': 36, 'fim': 6, 'horas': _hs(21, 9), 'pasta': '', 'janta': 0, 'pre': ''},
    'MARSHALL': {'nome': 'Marshall', 'inicio': 19, 'fim': 6, 'horas': _hs(19, 11), 'pasta': 'marshall/', 'janta': 0,
                 'pre': 'marshall_'},
}
# O coletor lê todos
TURNOS_DASHBOARD = ['T1', 'T2', 'T3', 'MARSHALL']

# Primeira coleta da pessoa (desde as 15h do dia do turno) -> turno dela
CLASSE_DESDE = 15 * 60
CLASSES = [(19 * 60, 'T2'), (21 * 60 + 36, 'MARSHALL'), (24 * 60 + 6 * 60, 'T3')]   # (até esse minuto, turno)
VIRADA_T3 = 22 * 60   # a partir das 22h tudo conta para o T3 (o Marshall também)


def inicio_min(esc):
    """Minuto do dia em que o turno começa (T3: 21:36 = 1296)."""
    e = ESCALAS[escala(esc)]
    return e['inicio'] * 60 + e.get('ini_min', 0)


def rotulo_horario(esc):
    """'21:36–06h', '15h–22h'."""
    e = ESCALAS[escala(esc)]
    ini = f"{e['inicio']:02d}:{e['ini_min']:02d}" if e.get('ini_min') else f"{e['inicio']:02d}h"
    return f"{ini}–{e['fim']:02d}h"


def classe_do_minuto(m):
    """Turno de quem coletou pela primeira vez no minuto m (minutos desde a meia-noite do dia do turno; passa de 1440)."""
    for ate, nome in CLASSES:
        if m < ate:
            return nome
    return 'T3'


def conta_no_turno(esc, classe, minuto):
    """A peça bipada no minuto (desde a meia-noite do dia do turno) por alguém da `classe` conta para o turno `esc`?
    A janela do turno já foi aplicada antes; aqui só a separação por pessoa."""
    if esc == 'T2':
        return classe != 'T3' and minuto < VIRADA_T3
    if esc == 'T3':
        return classe == 'T3' or minuto >= VIRADA_T3
    if esc == 'MARSHALL':
        return classe == 'MARSHALL'
    return True


def escala(nome):
    nome = (nome or '').upper()
    if nome == 'MARSHAL':
        nome = 'MARSHALL'
    return nome if nome in ESCALAS else escala_do_relogio()


FOLGA_TROCA = 8  # minutos depois do fim em que o turno que acabou ainda é o "atual" (06h08, 15h08, 22h08)


def escala_do_relogio(agora=None, folga=FOLGA_TROCA):
    """Turno de agora pela regra do Dashboard; o que acabou vale até `folga` minutos depois do fim."""
    a = agora or agora_local()
    m = (a.hour * 60 + a.minute - folga) % 1440
    return 'T1' if 360 <= m < 900 else 'T2' if 900 <= m < 1320 else 'T3'


def fim_do_turno(esc, data):
    """Data e hora em que o turno que começou no dia `data` acaba."""
    e = ESCALAS[escala(esc)]
    d = datetime.strptime(data, '%Y-%m-%d')
    return d + timedelta(hours=e['fim'] + (24 if e['fim'] <= e['inicio'] else 0))


def janela_refeicao(esc, data):
    """(de, até) em que uma pausa longa é a refeição: de 1 h antes a 2 h depois da hora dela (11h, 19h ou 00h)."""
    e = ESCALAS[escala(esc)]
    h = datetime.strptime(data, '%Y-%m-%d') + timedelta(hours=e['janta'] + (24 if e['janta'] < e['inicio'] else 0))
    return h - timedelta(hours=1), h + timedelta(hours=2)


def _na_faixa(m, ini, fim):
    return ini <= m < fim if ini < fim else (m >= ini or m < fim)


def turno_atual(esc='T3', agora=None):
    """Turno = dia em que começou (agora - início). Até essa hora do dia seguinte ainda é o último."""
    agora = agora or agora_local()
    return (agora - timedelta(minutes=inicio_min(esc))).strftime('%Y-%m-%d')


def dentro_do_turno(esc='T3', agora=None, folga=30):
    """Do começo até `folga` minutos depois do fim (06h30, 15h30, 22h30)."""
    agora = agora or agora_local()
    e = ESCALAS[escala(esc)]
    return _na_faixa(agora.hour * 60 + agora.minute, inicio_min(esc), e['fim'] * 60 + folga)


def turno_da_meta(esc='T3', agora=None):
    """Durante o turno vale o que está rodando; fora dele, o próximo (hoje, ou amanhã se o de hoje já passou)."""
    agora = agora or agora_local()
    if dentro_do_turno(esc, agora):
        return turno_atual(esc, agora)
    depois = agora.hour * 60 + agora.minute >= inicio_min(esc)
    return (agora + timedelta(days=1 if depois else 0)).strftime('%Y-%m-%d')
