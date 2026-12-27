# -*- coding: utf-8 -*-
"""Regras do Pick cart e do Resource batch usadas pelo Streamlit (paginas/) e pela web (web/): tipo do carrinho,
ordem dos slots e planned container fora do padrão."""
import re

STATUS = ['Ready For Assignment', 'In Progress']
CURTO = {'Ready For Assignment': 'Ready', 'Assigned': 'Assigned', 'In Progress': 'In Progress'}
STATUS_RB = ['Ready For Assignment', 'Assigned', 'In Progress']
SLOTS_CARRINHO = 6
MAX_COLUNAS = 9   # colunas de slot na tabela (o carrinho usa 6; até 9 com slot extra)


def tipo_de(t):
    l = t.get('totes') or []
    caixa = any(c.get('olpn') and c.get('olpn') != c.get('tote') for c in l)
    tote = any(not c.get('olpn') or c.get('olpn') == c.get('tote') for c in l)
    return 'Misto' if caixa and tote else ('B2B' if caixa else ('B2C' if tote else ''))


def ordem_slots(totes):
    """Slots em dois dígitos (01…06); repetido, sem slot ou fora de 1–60 entra depois do último (ou a partir do 01, se o carrinho não tem slot nenhum)."""
    usados, certos, extras = set(), [], []
    for c in totes:
        s = str(c.get('slot') or '').strip()
        n = int(s) if s.isdigit() else 0
        if 1 <= n <= 60 and n not in usados:
            usados.add(n)
            certos.append((n, c))
        else:
            extras.append(c)
    certos.sort(key=lambda x: x[0])
    # nenhum slot no banco: numera 01, 02… na ordem; senão os sem slot vão depois do último
    prox = 1 if not certos else max([SLOTS_CARRINHO] + [n for n, _ in certos]) + 1
    out = [(f'{n:02d}', c, '') for n, c in certos]
    for c in extras:
        out.append((f'{prox:02d}', c, str(c.get('slot') or '').strip() or 'sem slot'))
        prox += 1
    return out


def fora_do_padrao(c):
    v = str(c.get('tote') or '').strip().upper()
    if re.fullmatch(r'[TP]\d{8,10}', v) or v.startswith('TB'):
        return ''
    if c.get('olpn') and c.get('olpn') != c.get('tote') and re.fullmatch(r'[A-Z]\d{10,18}', v):
        return ''
    if re.fullmatch(r'\d{18,22}', v):
        return 'oLPN sem Cross Reference'
    return 'Planned container fora do padrão'


def ordem_slots_rb(conts, slots):
    """Igual ao ordem_slots, para o Resource batch (lista de containers + dicionário container -> slot)."""
    usados, certos, extras = set(), [], []
    for c in conts:
        s = str(slots.get(c) or '').strip()
        n = int(s) if s.isdigit() else 0
        if 1 <= n <= 60 and n not in usados:
            usados.add(n)
            certos.append((n, c))
        else:
            extras.append(c)
    certos.sort()
    prox = max([SLOTS_CARRINHO] + [n for n, _ in certos]) + 1
    out = [(f'{n:02d}', c, '') for n, c in certos]
    for c in extras:
        out.append((f'{prox:02d}', c, str(slots.get(c) or '').strip() or 'sem slot'))
        prox += 1
    return out


def mais_antigo(t):
    """Criação do batch mais antigo da tarefa do Resource batch."""
    return min([x.get('desde') for x in (t.get('batch_tempo') or {}).values() if x and x.get('desde')], default=None)


def coleta_por_tarefa(pick_cart):
    """{tarefa: {tote ou oLPN: tote do pick cart}}: o que já foi coletado e os andares que faltam."""
    coleta = {}
    for t in (pick_cart or {}).get('lista') or []:
        por = {}
        for c in t.get('totes') or []:
            por[c.get('tote')] = c
            if c.get('olpn'):
                por[c['olpn']] = c
        coleta[t.get('tarefa')] = por
    return coleta
