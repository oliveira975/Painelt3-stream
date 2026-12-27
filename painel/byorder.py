# -*- coding: utf-8 -*-
"""BY ORDER e Persona: para montar por andar (simples e multinível) e os grupos com as WRPICK. Usado pelo Streamlit
e pela web."""
import re

from painel import calculos as C

ORDEM = C.ORDEM_BYORDER


def eh_multi(tipo):
    return bool(re.search(r'multin', tipo or '', re.I))


def andares_do_grupo(chave):
    l = set()
    for g in [x.strip() for x in chave.split('·')]:
        m = re.search(r'MZ([123T])R', g, re.I)
        if m:
            l.add('MT' if m.group(1).upper() == 'T' else 'M' + m.group(1))
        m = re.search(r'BY_ORD_(M[123]|MT)_MULTI', g, re.I)
        if m:
            l.add(m.group(1).upper())
    return [a for a in ORDEM if a in l]


def resumo(d):
    """(andares, grupos, wr_linhas) da foto para_montar_byorder / para_montar_persona."""
    tipos = d.get('tipos') or {}
    soma = lambda filtro, a, campo: sum(C.num(((x or {}).get(a) or {}).get(campo)) for t, x in tipos.items() if filtro(t))  # noqa: E731
    andares = [{'andar': a, 'st': soma(lambda t: not eh_multi(t), a, 'tarefas'), 'sp': soma(lambda t: not eh_multi(t), a, 'pecas'),
                'mt': soma(eh_multi, a, 'tarefas'), 'mp': soma(eh_multi, a, 'pecas')} for a in ORDEM]
    multinivel = d.get('tarefas') or d.get('multinivel') or []
    grupos, wr_linhas = [], []
    for chave_g, por_andar in (d.get('grupos') or {}).items():
        for a in ORDEM:
            x = (por_andar or {}).get(a)
            if not x or not C.num(x.get('tarefas')):
                continue
            wr = []
            for m in multinivel:
                if (m.get('grupo') or '(sem grupo)') == chave_g and m.get('andar_origem') == a:
                    ands = [(y, C.num(m['andares'][y].get('pecas')), C.num(m['andares'][y].get('enderecos'))) for y in ORDEM if (m.get('andares') or {}).get(y)]
                    wr.append({'tarefa': m.get('tarefa'), 'andares': ands, 'pecas': sum(p for _, p, _ in ands)})
            wr.sort(key=lambda w: (-w['pecas'], w['tarefa'] or ''))
            coleta = [y for y in ORDEM if any(z[0] == y for w in wr for z in w['andares'])]
            ands = coleta or andares_do_grupo(chave_g) or [a]
            grupos.append({'Andar': a, 'Tipo': 'Multinível' if re.search('MULTI', chave_g, re.I) else 'Simples', 'Task groups': chave_g,
                           'Andares da coleta': ' → '.join(ands), 'Tarefas': int(C.num(x.get('tarefas'))), 'Peças': int(C.num(x.get('pecas'))),
                           'WRPICK': ', '.join(w['tarefa'] for w in wr[:3]) + (f' +{len(wr) - 3}' if len(wr) > 3 else '')})
            for w in wr:
                por = {y: (p, e) for y, p, e in w['andares']}
                wr_linhas.append({'Andar origem': a, 'Tipo': grupos[-1]['Tipo'], 'Task groups': chave_g, 'WRPICK': w['tarefa'],
                                  **{'Peças ' + y: por[y][0] if y in por else None for y in ORDEM},
                                  'Peças total': w['pecas'], 'Endereços': sum(e for _, _, e in w['andares'])})
    grupos.sort(key=lambda g: (ORDEM.index(g['Andar']), -g['Tarefas']))
    return andares, grupos, wr_linhas
