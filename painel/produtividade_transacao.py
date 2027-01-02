# -*- coding: utf-8 -*-
"""O turno das transações lidas do banco na hora: datas, período, quem conta para cada turno e a soma por hora.
Usado pelas páginas do /prod (produtividade_app.py)."""
from datetime import datetime, timedelta

from .manhattan import ranking as R
from .manhattan.consultas import agora_local
from .turno import CLASSE_DESDE, ESCALAS, classe_do_minuto, conta_no_turno, turno_atual

LIMITE = '/*+ MAX_EXECUTION_TIME(60000) */'   # nenhuma consulta desta tela passa de 1 min


def datas(esc, n=30):
    """O turno atual (ou o último) e os n anteriores."""
    d = datetime.strptime(turno_atual(esc), '%Y-%m-%d')
    return [(d - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(n + 1)]


def periodo(esc, data):
    """(início, fim) do turno que começou no dia `data`."""
    e = ESCALAS[esc]
    return R.janela_dados(e['inicio'], e['fim'], datetime.strptime(data, '%Y-%m-%d').date(), e.get('ini_min', 0))


def _ttl(fim):
    return 900 if fim < agora_local() - timedelta(hours=1) else None   # turno encerrado não muda mais


def _separa(esc):
    return esc in ('T2', 'T3', 'MARSHALL')


def desde(esc, inicio):
    """De quando ler: para saber de qual turno é cada pessoa, precisa da primeira coleta dela desde as 15h."""
    base = datetime.combine(inicio.date(), datetime.min.time())
    return min(inicio, base + timedelta(minutes=CLASSE_DESDE)) if _separa(esc) else inicio


def do_turno(linhas, esc, inicio):
    """Só as linhas que contam para o turno. linhas: [(operador, hora local, ...)], lidas a partir de desde()."""
    base = datetime.combine(inicio.date(), datetime.min.time())
    separa = _separa(esc)
    minuto = lambda h: int((h - base).total_seconds() // 60)  # noqa: E731
    classes = {}
    if separa:
        for u, h, *_ in sorted(linhas, key=lambda x: x[1]):
            classes.setdefault(u, classe_do_minuto(minuto(h)))
        classes.update(R.classes_operadores(inicio.date()))   # quem também separou: vale a regra da Produtividade
    return [x for x in linhas if x[1] >= inicio and (not separa or conta_no_turno(esc, classes[x[0]], minuto(x[1])))]


def somar(linhas):
    """Soma por divisão, operador e hora. linhas: [(operador, hora local, quantidade, divisões)]."""
    soma = {}
    for u, h, q, divs in linhas:
        for d in divs:
            k = (d, u, f'{h.hour:02d}')
            soma[k] = soma.get(k, 0) + q
    return [{'divisao': d, 'operador': u, 'hora': h, 'pecas': q} for (d, u, h), q in soma.items()]
