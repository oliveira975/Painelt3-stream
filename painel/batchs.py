# -*- coding: utf-8 -*-
"""Cards da tela Batchs (um por resource batch), sem tela: usados pelo Streamlit (paginas/batches.py) e pela web.
Fotos resource_batch e pick_cart."""
from . import calculos as C
from .servicos import ciclos

CURTO = {'Ready For Assignment': 'Ready', 'Assigned': 'Assigned', 'In Progress': 'In Progress'}


def coleta_do_pick_cart(pc):
    m = {}
    for t in (pc or {}).get('lista') or []:
        por = {}
        for c in t.get('totes') or []:
            por[c.get('tote')] = c
            if c.get('olpn'):
                por[c['olpn']] = c
        m[t.get('tarefa')] = por
    return m


def montar_batches(dados, coleta):
    m = {}
    for a in (dados or {}).get('andares') or []:
        for t in a.get('lista') or []:
            lista = dict.fromkeys(list(t.get('batches') or []) + list((t.get('batch_tempo') or {}).keys()) + list((t.get('tote_batch') or {}).values()))
            for b in lista:
                if not b:
                    continue
                tid = str(t.get('tarefa') or '')
                x = m.setdefault(b, {'batch': b, 'desde': None, 'andares': set(), 'wr': [], 'picks': [], 'outras': [], 'totes': [], 'outros': [], 'depois': 0})
                desde = ((t.get('batch_tempo') or {}).get(b) or {}).get('desde')
                if desde and (not x['desde'] or desde < x['desde']):
                    x['desde'] = desde
                if a.get('andar'):
                    x['andares'].add(a['andar'])
                depois = ciclos.liberada_depois(tid, b)
                if depois:
                    x['depois'] += 1
                item = {'tarefa': tid, 'status': t.get('status') or '', 'usuario': t.get('usuario') or '', 'carrinho': t.get('carrinho') or '',
                        'andar': a.get('andar') or '', 'depois': depois, 'tipo': ciclos.tipo_wr(t.get('transacao'))}
                (x['picks'] if tid.upper().startswith('PICK') else x['wr'] if tid.upper().startswith('WRPICK') else x['outras']).append(item)
                col = coleta.get(tid) or {}

                def batches_do(tote):
                    l = (t.get('tote_batches') or {}).get(tote)
                    if l:
                        return l
                    um = (t.get('tote_batch') or {}).get(tote)
                    return [um] if um else []
                totes = dict.fromkeys(list(t.get('containers') or []) + list((t.get('tote_batch') or {}).keys()) + list((t.get('tote_batches') or {}).keys()))
                for tote in totes:
                    bs = batches_do(tote)
                    # Finalizado: coleta do pick_cart, ou (PICK*) todas as linhas do tote já fecharam (totes_fim)
                    it = {'tote': tote, 'tarefa': tid, 'carrinho': t.get('carrinho') or '', 'slot': (t.get('slots') or {}).get(tote) or '',
                          'coletado': bool((col.get(tote) or {}).get('coletado')) or tote in (t.get('totes_fim') or [])}
                    alvo = x['totes'] if b in bs else x['outros']
                    if not any(z['tote'] == tote for z in alvo):
                        alvo.append(it)
    num = lambda s: int(s) if str(s or '').strip().isdigit() else 999  # noqa: E731
    out = []
    for x in m.values():
        x['andares'] = [a for a in C.ANDARES if a in x['andares']]
        x['totes'].sort(key=lambda c: (num(c['slot']), c['tote']))
        x['montado'] = bool(x['picks'])
        out.append(x)
    out.sort(key=lambda x: (str(x['desde'] or '9'), x['batch']))
    return out


def parada(w, ciclo):
    """Minutos parada em Ready (0 se não está parada)."""
    r = ciclo.get(w['tarefa'])
    if not r or r.get('status') != 'Ready' or CURTO.get(w['status']) != 'Ready':
        return 0
    return ciclos.parada_em_ready(w['tarefa'])


def acha(x, termo):
    if not termo:
        return True
    return C.bate(x['batch'], termo) or any(C.bate(c['tote'], termo) for c in x['totes']) or \
        any(C.bate(t['tarefa'], termo) or C.bate(t['carrinho'], termo) or C.bate(t['usuario'], termo) for t in x['wr'] + x['picks'] + x['outras'])


def filtrar(todos, andar='Todos', situacao='Todos', termo=None):
    return [x for x in todos if (andar == 'Todos' or andar in x['andares']) and
            (situacao == 'Todos' or (situacao == 'Para montar') != x['montado']) and acha(x, termo)]


def para_montar_por_andar(wrs):
    """{andar: (n Regular, n PP)} das WRPICK do batch, de cima para baixo só os andares com alguma."""
    out = {}
    for an in C.ANDARES:
        nb = sum(1 for w in wrs if w['andar'] == an and w['tipo'] == 'B2C')
        np_ = sum(1 for w in wrs if w['andar'] == an and w['tipo'] == 'PP')
        if nb or np_:
            out[an] = (nb, np_)
    return out
