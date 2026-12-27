# -*- coding: utf-8 -*-
"""Prioridades: ler a lista colada (tabela do Manhattan ou WRPICK separadas por vírgula), verificar o status de cada
tarefa no banco (de 100 em 100) e agrupar as Ready por rua. Usado pelo Streamlit e pela web.

Depois que a WRPICK é montada (Completed), ela continua sendo rastreada: oLPN -> PICK* -> pick cart number, até todas
as PICK terminarem (ou RASTREIO_H horas depois de montada)."""
import re
from datetime import datetime, timedelta

from painel import servico
from painel.manhattan.consultas import agora_local

LOTE = 100
INTERVALO_S = 180
ST = {'ready': 'Ready', 'assigned': 'Assigned', 'prog': 'In Progress', 'feita': 'Completed', 'cancelada': 'Cancelada', 'nao': 'Não achada', '': 'Aguardando'}
ORDEM = ['prog', 'assigned', 'ready', '', 'nao', 'cancelada', 'feita']
RUA_PERTO, JUNTA = 1, 0.5
RASTREIO_H = 12   # horas seguindo as PICK de uma WRPICK montada


def norm_status(txt):
    s = str(txt or '')
    for padrao, st_ in (('ready', 'ready'), ('progress', 'prog'), ('assign', 'assigned'), ('complet|closed|finish', 'feita'), ('cancel', 'cancelada')):
        if re.search(padrao, s, re.I):
            return st_
    return 'nao' if s else ''


def andar_de(local):
    m = re.search(r'(?:^|-)(M[T123])-', str(local or ''), re.I)
    return m.group(1).upper() if m else None


def ler_colado(txt):
    out = {}
    for linha in str(txt or '').upper().splitlines():
        ts = re.findall(r'\b[A-Z]*PICK\d{5,}\b', linha)
        local = re.search(r'\b(?:[A-Z]{2}-)?M[T123]-[0-9A-Z]+(?:-[0-9A-Z]+)*', linha)
        cart = re.search(r'\bCART[A-Z]*\d+\b', linha)
        um = len(ts) == 1
        for t in ts:
            out.setdefault(t, {'local': local.group(0) if um and local else None, 'carrinho': cart.group(0) if um and cart else None,
                               'bruto': norm_status(linha) if um else ''})
    return out


def ruas_da_tarefa(t, andar, antes):
    ruas = []
    for e in t.get('enderecos') or []:
        m = re.search(r'(?:^|-)(M[T123])-(\d+)', str(e or '').upper())
        if m and (not andar or m.group(1) == andar) and int(m.group(2)) not in ruas:
            ruas.append(int(m.group(2)))
    return ruas[:40] or antes or []


def picks_de(t):
    """[{olpn, tarefa (PICK*), carrinho (pick cart number), status, usuario}] da WRPICK; oLPN sem PICK ainda entra com tarefa None."""
    m = {}
    for o in t.get('olpns') or []:
        olpn = o.get('olpn')
        ps = o.get('picks') or []
        for p in ps:
            pid = str(p.get('tarefa') or '').upper()
            if pid:
                m.setdefault((olpn, pid), {'olpn': olpn, 'tarefa': pid, 'carrinho': p.get('carrinho'), 'status': norm_status(p.get('status')),
                                           'usuario': p.get('usuario')})
        if not ps and olpn:
            m.setdefault((olpn, None), {'olpn': olpn, 'tarefa': None, 'carrinho': None, 'status': '', 'usuario': None})
    return list(m.values())[:30]


def _data(txt):
    try:
        return datetime.strptime(str(txt)[:19], '%Y-%m-%dT%H:%M:%S')
    except (TypeError, ValueError):
        return None


def rastreando(x, agora=None):
    """A tarefa ainda precisa ir ao banco? Aberta: sim. WRPICK montada: enquanto falta PICK ou alguma PICK não terminou
    (até RASTREIO_H horas depois de montada). Cancelada: não."""
    st_ = x.get('status')
    if st_ == 'cancelada':
        return False
    if st_ != 'feita':
        return True
    if not str(x.get('t') or '').startswith('WRPICK'):
        return False
    montada = _data(x.get('montada_em') or x.get('mudou'))
    if montada and (agora or agora_local()) - montada > timedelta(hours=RASTREIO_H):
        return False
    picks = [p for p in x.get('picks') or [] if p.get('tarefa')]
    return not picks or any(p.get('status') not in ('feita', 'cancelada') for p in picks)


def status_picks(x):
    """Resumo das PICK: 'In Progress 2 · Completed 1', 'sem PICK ainda' (montada) ou ''."""
    ps = [p for p in x.get('picks') or [] if p.get('tarefa')]
    if not ps:
        return 'sem PICK ainda' if x.get('status') == 'feita' and str(x.get('t') or '').startswith('WRPICK') else ''
    cont = {}
    for p in ps:
        cont[p.get('status') or ''] = cont.get(p.get('status') or '', 0) + 1
    return ' · '.join(f'{ST.get(k, k)} {n}' if len(ps) > 1 else ST.get(k, k) for k, n in sorted(cont.items(), key=lambda kv: ORDEM.index(kv[0]) if kv[0] in ORDEM else 9))


def rastreio(x):
    """Colunas do rastreio: Usuário, PICK, Pick cart (Usuário e Pick cart da PICK; sem PICK, os da WRPICK) e o status das PICK.
    A oLPN fica só na busca."""
    ps = x.get('picks') or []
    uniq = lambda vs: ', '.join(dict.fromkeys(v for v in vs if v))  # noqa: E731
    return {'Usuário': uniq(p.get('usuario') for p in ps if p.get('tarefa')) or (x.get('usuario') or ''), 'PICK': uniq(p.get('tarefa') for p in ps),
            'Pick cart': uniq(p.get('carrinho') for p in ps) or (x.get('carrinho') or ''), 'Status PICK': status_picks(x)}


def busca_bate(x, q):
    """A busca acha pela WRPICK, endereço, carrinho, usuário, oLPN ou PICK."""
    vals = [x['t'], x.get('local'), x.get('carrinho'), x.get('usuario')]
    for p in x.get('picks') or []:
        vals += [p.get('olpn'), p.get('tarefa'), p.get('carrinho'), p.get('usuario')]
    return any(q in str(v or '').upper() for v in vals)


def verificar(dados):
    tarefas = dados.get('tarefas') or []
    agora_dt = agora_local()
    abertas = [x['t'] for x in tarefas if rastreando(x, agora_dt)]
    achou = {}
    for i in range(0, len(abertas), LOTE):
        r = servico.buscar_tarefas(','.join(abertas[i:i + LOTE]))
        for t in (r or {}).get('tarefas') or []:
            achou[str(t.get('tarefa')).upper()] = t
    agora = agora_local().strftime('%Y-%m-%dT%H:%M:%S')
    novas = []
    for x in tarefas:
        t = achou.get(x['t'])
        if not t:
            novas.append(x)
            continue
        status = norm_status(t.get('status')) if t.get('achada') and t.get('status') else 'nao'
        local = x.get('local') or t.get('origem')
        andar = x.get('andar') or andar_de(local)
        montada = x.get('montada_em') or (agora if status == 'feita' else None)
        novas.append({**x, 'local': local, 'andar': andar, 'status': status, 'usuario': t.get('usuario'), 'carrinho': t.get('carrinho') or x.get('carrinho'),
                      'picks': picks_de(t) or x.get('picks') or [], 'montada_em': montada, 'cross': list(dict.fromkeys(o['cross_ref'] for o in t.get('olpns') or [] if o.get('cross_ref')))[:12],
                      'ruas': ruas_da_tarefa(t, andar, x.get('ruas')), 'mudou': agora if status != x.get('status') else x.get('mudou')})
    dados = {**dados, 'tarefas': novas, 'verificado_em': agora}
    servico.salvar_prioridades(dados)
    return dados


def ruas_de(x):
    if x.get('ruas'):
        return x['ruas']
    m = re.search(r'(?:^|-)M[T123]-(\d+)', str(x.get('local') or '').upper())
    return [int(m.group(1))] if m else []


def faixas(ruas):
    out = []
    for r in sorted(set(ruas)):
        if out and r - out[-1][1] <= 1:
            out[-1][1] = r
        else:
            out.append([r, r])
    txt = [str(a) if a == b else f'{a}–{b}' for a, b in out]
    return ', '.join(txt[:6]) + ('…' if len(txt) > 6 else '')


def grupos_rua(lista):
    bate = lambda a, b: sum(1 for r in a if any(abs(q - r) <= RUA_PERTO for q in b))  # noqa: E731
    grupos = [{'lista': [x], 'ruas': list(ruas_de(x))} for x in lista if ruas_de(x)]
    sem = [x for x in lista if not ruas_de(x)]
    while True:
        melhor = None
        for i in range(len(grupos)):
            for j in range(i + 1, len(grupos)):
                a, b = sorted((grupos[i]['ruas'], grupos[j]['ruas']), key=len)
                nota = bate(a, b) / len(a)
                if nota >= JUNTA and (not melhor or (nota, bate(a, b)) > (melhor[2], melhor[3])):
                    melhor = (i, j, nota, bate(a, b))
        if not melhor:
            break
        g, h = grupos[melhor[0]], grupos.pop(melhor[1])
        g['lista'] += h['lista']
        g['ruas'] += [r for r in h['ruas'] if r not in g['ruas']]
    grupos.sort(key=lambda g: (-len(g['lista']), min(g['ruas'])))
    out = [{'rot': ('Ruas ' if len(g['ruas']) > 1 else 'Rua ') + faixas(g['ruas']), 'lista': g['lista']} for g in grupos]
    if sem:
        out.append({'rot': 'Sem endereço', 'lista': sem})
    return out


def colar(txt, acao):
    """Junta (acao='add') ou troca (acao='sub') a lista salva pelas tarefas coladas. Devolve quantas leu."""
    lidas = ler_colado(txt)
    if not lidas:
        raise servico.ErroEntrada('Não achei nenhuma tarefa (WRPICK… / PICK…) no que foi colado.')
    dados = servico.prioridades() if acao == 'add' else {'tarefas': []}
    atuais = {x['t']: x for x in dados.get('tarefas') or []}
    for t, l in lidas.items():
        if t in atuais:
            if not atuais[t].get('local') and l['local']:
                atuais[t] = {**atuais[t], 'local': l['local'], 'andar': atuais[t].get('andar') or andar_de(l['local'])}
        else:
            atuais[t] = {'t': t, 'local': l['local'], 'andar': andar_de(l['local']), 'status': '', 'bruto': l['bruto'],
                         'usuario': None, 'carrinho': l['carrinho'], 'mudou': None}
    agora = agora_local().strftime('%Y-%m-%dT%H:%M:%S')
    dados = {**dados, 'tarefas': list(atuais.values())[:1000], 'colado_em': agora if acao == 'sub' or not dados.get('colado_em') else dados['colado_em'],
             'verificado_em': None}
    servico.salvar_prioridades(dados)
    return len(lidas)
