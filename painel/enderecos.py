# -*- coding: utf-8 -*-
"""Endereços: endereços digitados -> lista, estoque e Activity Tracking de cada um. Usado pelo Streamlit e pela web."""
import re

from painel import calculos as C


def txt(v):
    return '—' if v in (None, '') else str(v)


def previa(campo, andar):
    """'M3 101-01-a-1 102-01-b-2' -> M3-101-01-A-1, M3-102-01-B-2 (o andar digitado vale para os seguintes)."""
    l, pref = [], andar
    for a in re.split(r'[\s,;]+', campo.upper()):
        a = a.strip()
        if not a:
            continue
        if a in C.ANDARES:
            pref = a
            continue
        if pref and a[0].isdigit():
            a = f'{pref}-{a}'
        if a not in l:
            l.append(a)
    return l


def estoque(loc):
    out = []
    for it in loc.get('Items') or []:
        for inv in it.get('Inventories') or []:
            cond = [' '.join(x for x in (c.get('ConditionCodeId'), c.get('Description')) if x)
                    for c in (inv.get('InventoryConditionCodeList') or []) + (inv.get('IlpnConditionCodeList') or [])]
            out.append({'Item': it.get('ItemId'), 'Descrição': it.get('ItemDescription'), 'Tam.': inv.get('SizeDescription'),
                        'Count': inv.get('OnHand'), 'To Be Filled': C.num(inv.get('ToBeFilled')), 'To Be Picked': C.num(inv.get('Allocated')),
                        'iLPN / condição': ' · '.join(x for x in [inv.get('IlpnId') or ''] + cond if x) or '—'})
    return out


def atividades(loc):
    at = loc.get('Atividades') or {}
    local = str(loc.get('DisplayLocation') or '').strip().upper()
    lista = at.get('lista') or []
    out = []
    for i, a in enumerate(lista):
        de = str(a.get('SourceLocationId') or '').strip().upper() == local
        para = str(a.get('TargetLocationId') or '').strip().upper() == local
        sentido = '⬆ saiu' if de and not para else ''
        if para and not de:
            sentido = '♻ reab' if at.get('reab') and i == len(lista) - 1 and not at.get('cortado') else '⬇ entrou'
        out.append({'Quando': C.dia_hora(C.ler_utc(a.get('ActivityDateTime'))), '': sentido,
                    'Tipo / transação': ' · '.join(x for x in (a.get('TransactionTypeId'), a.get('TransactionId')) if x),
                    'Usuário': str(a.get('UserId') or '').split('@')[0], 'Item': a.get('ItemId'), 'Qtd': a.get('Quantity'),
                    'Container': a.get('ContainerId'), 'Origem → destino': f'{txt(a.get("SourceLocationId"))} → {txt(a.get("TargetLocationId"))}'})
    return out
