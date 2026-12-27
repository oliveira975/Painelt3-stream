# -*- coding: utf-8 -*-
"""Cálculos das telas (port de frontend/src/lib/manhattan.js e metaHora.js do painel React).

Formatos (os mesmos do estado do turno):
  manhattan_hora: {div: {operador: {hora: peças}}}
  meia_hora:      {div: {"22:00": {operadores, pecas}}}
  tarefas:        {B2B|B2C|PP: {andar: {tarefas, enderecos, pecas}}}
"""
import math
import re
from datetime import datetime, timedelta

from .manhattan.consultas import agora_local
from .turno import ESCALAS, inicio_min

DIVS = ['FTW', 'APP/HDW', 'ECOM']
NOME = {'FTW': 'Footwear', 'APP/HDW': 'Apparel', 'ECOM': 'E-commerce'}
NOME_LONGO = {'FTW': 'Footwear (FTW)', 'APP/HDW': 'Apparel (APP/HDW)', 'ECOM': 'E-commerce (ECOM)'}
COR = {'FTW': '#2a78d6', 'APP/HDW': '#eb6834', 'ECOM': '#1baf7a', 'BYORDER': '#c98500', 'PERSONA': '#0f8b8d'}
ANDARES = ['MT', 'M1', 'M2', 'M3']
TAXA_PADRAO = {'APP/HDW': 220, 'FTW': 160, 'ECOM': 120}   # peças por pessoa por hora
LIMITE_TELA = {'FTW': 0, 'APP/HDW': 0, 'ECOM': 0}
QUARTOS = ['00', '15', '30', '45']
# T3 começa às 21:36: a hora 21 tem só 24 min (40%). Marshall (19h–06h): janta à 00h como o T3.
PCTS_PADRAO = {'T1': {'11': 0}, 'T2': {'19': 0}, 'T3': {'21': 40, '22': 50, '00': 50, '01': 50, '05': 50},
               'MARSHALL': {'00': 50, '01': 50, '05': 50}}
JANTA = {'T1': '11', 'T2': '19', 'T3': '00', 'MARSHALL': '00'}


def num(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def fmt(v):
    return f'{round(num(v)):,}'.replace(',', '.')


def fmt_pct(p):
    return '—' if p is None else f'{round(p * 100)}%'


def duracao(h):
    if h is None or not math.isfinite(h):
        return '—'
    m = round(h * 60)
    return f'{m} min' if m < 60 else f'{m // 60}h{m % 60:02d}'


def hora_agora():
    return f'{agora_local().hour:02d}'


# ------------------------------------------------------------------ produção e top 10

def producao_manh(manhattan_hora):
    out = {}
    for d in DIVS:
        r = {}
        for horas in (manhattan_hora.get(d) or {}).values():
            for h, v in horas.items():
                r[h] = r.get(h, 0) + num(v)
        out[d] = r
    return out


def top10_manh(manhattan_hora, horas):
    out = {}
    for d in DIVS:
        lista = [{'user': u, 'total': sum(num(hs.get(h)) for h in horas)} for u, hs in (manhattan_hora.get(d) or {}).items()]
        out[d] = sorted([x for x in lista if x['total'] > 0], key=lambda x: -x['total'])[:10]
    return out


def producao_do_turno(est, fotos):
    """Peças por hora de cada divisão, como na tela: a QUERY_HOURLY gravada quando a fonte é o Dashboard;
    senão a soma dos operadores + Bulk e Persona fora do ECOM."""
    turno = est.get('turno')
    fonte = fotos.get('fonte_producao') or {}
    if fonte.get('fonte') == 'dashboard' and fonte.get('data_turno') == turno:
        return {d: dict((est.get('producao') or {}).get(d) or {}) for d in DIVS}, 'dashboard'
    p = producao_manh(est.get('manhattanHora') or {})
    x = fotos.get('extras_ecom') or {}
    if x.get('data_turno') == turno:
        for ph in [(x.get('bulk') or {}).get('por_hora'), (x.get('persona') or {}).get('por_hora_fora')]:
            for h, v in (ph or {}).items():
                p['ECOM'][h] = p['ECOM'].get(h, 0) + num(v)
    return p, 'manhattan'


# ------------------------------------------------------------------ meta por hora

def pcts_efetivas(fixas, horas):
    total = 100 * len(horas)
    fix = [h for h in horas if fixas.get(h) not in (None, '')]
    auto = [h for h in horas if h not in fix]
    soma_fix = sum(num(fixas[h]) for h in fix)
    if auto:
        cada = max(total - soma_fix, 0) / len(auto)
        return {h: (num(fixas[h]) if h in fix else cada) for h in horas}
    return {h: (num(fixas[h]) * total / soma_fix if soma_fix > 0 else 100) for h in horas}


def pesos(esc, fixas=None):
    horas = ESCALAS[esc]['horas']
    p = pcts_efetivas(fixas if fixas is not None else PCTS_PADRAO[esc], horas)
    return {h: p[h] / 100 for h in horas}


def hora_fechada(h, agora_h, horas):
    return agora_h not in horas or horas.index(h) < horas.index(agora_h)


def meta_base(meta, peso):
    horas = list(peso)
    return {h: meta / len(horas) * peso[h] for h in horas} if meta > 0 else {}


def meta_ajustada(hd, meta, peso, agora_h=None):
    """O que faltou (ou sobrou) nas horas anteriores é redividido entre as horas que restam, pelo peso."""
    horas = list(peso)
    agora_h = agora_h or hora_agora()
    out = {}
    if meta <= 0:
        return out
    dividir = lambda a, b: a / b if b > 0 else 0  # noqa: E731
    fechada = lambda h: hora_fechada(h, agora_h, horas)  # noqa: E731
    abertas = [h for h in horas if not fechada(h)]
    fechado_total = sum(num(hd.get(h)) for h in horas if fechada(h))
    antes = 0
    for i, h in enumerate(horas):
        if fechada(h):
            out[h] = dividir(max(meta - antes, 0) * peso[h], sum(peso[x] for x in horas[i:]))
        else:
            out[h] = dividir(max(meta - fechado_total, 0) * peso[h], sum(peso[x] for x in abertas))
        antes += num(hd.get(h))
    return out


def fracao_do_turno(esc, agora=None):
    a = agora or agora_local()
    e = ESCALAS[esc]
    m = a.hour * 60 + a.minute
    ini, fim = inicio_min(esc), e['fim'] * 60
    dentro = ini <= m < fim if ini < fim else (m >= ini or m < fim)
    dur = ((fim - ini) % 1440) or 1440
    return ((m - ini) % 1440) / dur if dentro else 1


# ------------------------------------------------------------------ pessoas por hora e sem tela

def pessoas_hora(meia_hora, div, horas):
    m = meia_hora.get(div) or {}
    out = {}
    for h in horas:
        a = (m.get(h + ':00') or {}).get('operadores')
        b = (m.get(h + ':30') or {}).get('operadores')
        out[h] = {'a': a, 'b': b, 'max': max(a or 0, b or 0)}
    return out


def operadores_agora(meia_hora, div, agora=None):
    a = agora or agora_local()
    slot = f'{a.hour:02d}:{"00" if a.minute < 30 else "30"}'
    ant_t = a - timedelta(minutes=30)
    anterior = f'{ant_t.hour:02d}:{"00" if ant_t.minute < 30 else "30"}'
    m = meia_hora.get(div) or {}
    atual = (m.get(slot) or {}).get('operadores') or 0
    ant = (m.get(anterior) or {}).get('operadores') or 0
    if a.minute % 30 >= 10 and atual > 0:
        return atual, slot
    return (ant, anterior) if ant > 0 else (atual, slot)


def sem_tela(div, labor_hora, meia_hora, producao, horas, hora_atual=None):
    taxa = TAXA_PADRAO.get(div, 0)
    seg = labor_hora.get('TAREFAS_' + div) or labor_hora.get('MONTAR_' + div) or {}
    pessoas = pessoas_hora(meia_hora, div, horas)
    fim = horas.index(hora_atual) if hora_atual in horas else len(horas) - 1
    linhas = []
    for i, h in enumerate(horas):
        if i > fim:
            break
        p = pessoas[h]
        real = num(producao.get(h))
        t = seg.get(h)
        if not p['max'] and not real and not t:
            continue
        padrao = p['max'] * taxa
        seg_hora = (t or {}).get('seg') or 0
        q = (t or {}).get('quartos') or {}
        quartos = []
        for mm in QUARTOS:
            ops = p['a'] if int(mm) < 30 else p['b']
            s = num(q.get(mm))
            quartos.append({'hora': f'{h}:{mm}', 'operadores': ops, 'padrao': round((ops or 0) * taxa / 4),
                            'min_sem': round(s / 60), 'perdidas_exatas': (ops or 0) * taxa * s / 3600})
        min_sem = round(seg_hora / 60)
        perdidas = round(sum(x['perdidas_exatas'] for x in quartos)) if q else round(padrao / 60 * min_sem)
        linhas.append({'hora': h, 'pessoas_a': p['a'], 'pessoas_b': p['b'], 'padrao': padrao, 'real': real, 'min_sem': min_sem,
                       'perdidas': perdidas, 'quartos': quartos if q else [], 'registrado': bool(t), 'aberta': h == hora_atual})
    return {'div': div, 'taxa': taxa, 'linhas': linhas, 'min_sem': sum(l['min_sem'] for l in linhas),
            'perdidas': sum(l['perdidas'] for l in linhas), 'registrado': any(l['registrado'] for l in linhas)}


# ------------------------------------------------------------------ para montar, alpar, em progresso, disponível

def para_montar(tarefas, byorder=None):
    p = lambda tipo, a: num(((tarefas.get(tipo) or {}).get(a) or {}).get('pecas'))  # noqa: E731
    tipos_by = (byorder or {}).get('tipos') or {}
    by = lambda a: sum(num(((x or {}).get(a) or {}).get('pecas')) for x in tipos_by.values())  # noqa: E731
    r = {'APP/HDW': {'andares': {'M2': p('B2B', 'M2'), 'M3': p('B2B', 'M3')}},
         'FTW': {'andares': {'MT': p('B2B', 'MT'), 'M1': p('B2B', 'M1')}},
         'ECOM': {'andares': {a: p('B2C', a) + p('PP', a) + by(a) for a in ANDARES}}}
    for d in r.values():
        d['total'] = sum(d['andares'].values())
    return r


DIV_ANDAR = {'MT': 'FTW', 'M1': 'FTW', 'M2': 'APP/HDW', 'M3': 'APP/HDW'}


def alpar_div(alpar):
    r = {'FTW': {'total': 0, 'andares': {}}, 'APP/HDW': {'total': 0, 'andares': {}}}
    tipos = (alpar or {}).get('tipos') or {}
    for a in ANDARES:
        p = sum(num(((x or {}).get(a) or {}).get('pecas')) for x in tipos.values())
        d = r[DIV_ANDAR[a]]
        d['andares'][a] = p
        d['total'] += p
    return r


def b2b_multi_no_alpar(tarefas, alpar, multi_b2b):
    """WRPICK B2B multinível sai do B2B e entra no ALPAR (a que já está na foto do Alpar fica só lá)."""
    ja = {m.get('tarefa') for m in (alpar or {}).get('multinivel') or []}
    movidas = [m for m in (multi_b2b or []) if m and m.get('tarefa') not in ja]
    if not movidas:
        return tarefas or {}, alpar, movidas
    b2b = {a: dict(x) for a, x in ((tarefas or {}).get('B2B') or {}).items()}
    no_alpar = {}
    for m in movidas:
        for a, x in (m.get('andares') or {}).items():
            p, e = num((x or {}).get('pecas')), num((x or {}).get('enderecos'))
            c = no_alpar.setdefault(a, {'pecas': 0, 'tarefas': 0, 'enderecos': 0})
            c['pecas'] += p
            c['enderecos'] += e
            if a in b2b:
                b2b[a]['pecas'] = max(0, num(b2b[a].get('pecas')) - p)
                b2b[a]['enderecos'] = max(0, num(b2b[a].get('enderecos')) - e)
            if a == m.get('andar_origem'):
                c['tarefas'] += 1
                if a in b2b:
                    b2b[a]['tarefas'] = max(0, num(b2b[a].get('tarefas')) - 1)
    al = alpar or {}
    return ({**(tarefas or {}), 'B2B': b2b},
            {**al, 'tipos': {**(al.get('tipos') or {}), 'B2B multinível': no_alpar}, 'multinivel': list(al.get('multinivel') or []) + movidas},
            movidas)


LADO_DIV = {'APPAREL': 'APP/HDW', 'FOOTWEAR': 'FTW', 'B2C': 'ECOM'}


def em_progresso_div(em_progresso):
    r = {d: {'total': 0, 'tarefas': 0, 'andares': {}} for d in LADO_DIV.values()}
    for lado, x in ((em_progresso or {}).get('lados') or {}).items():
        d = LADO_DIV.get(lado)
        if not d or not x:
            continue
        r[d]['total'] += num(x.get('faltam'))
        r[d]['tarefas'] += num(x.get('tarefas'))
        for a, v in (x.get('andares') or {}).items():
            r[d]['andares'][a] = r[d]['andares'].get(a, 0) + num((v or {}).get('faltam'))
    return r


def disponivel(resumo, f, meta_byorder=0, sem_meta=False):
    """Disponível × falta para a meta (card da Visão geral). resumo = [{d, nome, meta, feito}]; f = fotos."""
    tarefas, alpar, _ = b2b_multi_no_alpar(f.get('tarefas') or {}, f.get('para_montar_alpar'), f.get('multi_b2b'))
    montar = para_montar(tarefas)
    alp = alpar_div(alpar)
    byorder, persona, held = f.get('para_montar_byorder'), f.get('para_montar_persona'), f.get('para_montar_held')
    byo = para_montar({}, byorder)
    prog = em_progresso_div(f.get('em_progresso'))
    hold = para_montar((held or {}).get('tipos') or {})
    ep = f.get('em_progresso') or {}
    fal = lambda x: num((x or {}).get('faltam'))  # noqa: E731
    lados = ep.get('lados') or {}
    g_b2c = (lados.get('B2C') or {}).get('grupos') or {}
    tira_ecom = fal(g_b2c.get('byorder')) + fal(g_b2c.get('persona'))
    g_todos = ep.get('grupos') or {}
    lado_de = {'FTW': 'FOOTWEAR', 'APP/HDW': 'APPAREL', 'ECOM': 'B2C'}
    gm_b2c = (lados.get('B2C') or {}).get('grupos_montadas') or {}
    gm_todos = ep.get('grupos_montadas') or {}
    linhas = []
    for r in resumo:
        d = r['d']
        m = montar[d]['total']
        p = prog[d]['total'] - (tira_ecom if d == 'ECOM' else 0)
        h = hold[d]['total']
        lado = lados.get(lado_de[d]) or {}
        pr = fal(lado.get('montadas')) - ((fal(gm_b2c.get('byorder')) + fal(gm_b2c.get('persona'))) if d == 'ECOM' else 0)
        al = (alp.get(d) or {}).get('total', 0)
        disp = m + al + p + pr + h
        falta = max(r['meta'] - r['feito'], 0) if r['meta'] and not sem_meta else None
        linhas.append({'d': d, 'nome': r['nome'], 'Para montar': m, 'Alpar': al, 'Em progresso': p, 'Carrinhos montados': pr,
                       'Held': h, 'disp': disp, 'falta': falta, 'saldo': None if falta is None else disp - falta, 'extra': False})
    soma = lambda o: sum(x.get('total', 0) for x in o.values())  # noqa: E731
    if byorder:
        b = soma(byo)
        pb, pr = fal(g_todos.get('byorder')), fal(gm_todos.get('byorder'))
        x = f.get('extras_ecom') or {}
        feito_by = num((x.get('byorder') or {}).get('pecas'))
        falta = max(meta_byorder - feito_by, 0) if meta_byorder > 0 and not sem_meta else None
        disp = b + pb + pr
        linhas.append({'d': 'BYORDER', 'nome': 'BY ORDER', 'Para montar': b, 'Alpar': 0, 'Em progresso': pb, 'Carrinhos montados': pr,
                       'Held': 0, 'disp': disp, 'falta': falta, 'saldo': None if falta is None else disp - falta, 'extra': True})
    if persona:
        pe = soma(para_montar({}, persona))
        pp, pr = fal(g_todos.get('persona')), fal(gm_todos.get('persona'))
        linhas.append({'d': 'PERSONA', 'nome': 'Persona', 'Para montar': pe, 'Alpar': 0, 'Em progresso': pp, 'Carrinhos montados': pr,
                       'Held': 0, 'disp': pe + pp + pr, 'falta': None, 'saldo': None, 'extra': True})
    return linhas


ANDARES_DIV = {'FTW': ['MT', 'M1'], 'APP/HDW': ['M2', 'M3'], 'ECOM': ANDARES}


def disponivel_linhas(f):
    """Tabela "Disponível · para montar + pick carts" por divisão e andar."""
    tarefas, alpar, _ = b2b_multi_no_alpar(f.get('tarefas') or {}, f.get('para_montar_alpar'), f.get('multi_b2b'))
    montar = para_montar(tarefas, f.get('para_montar_byorder'))
    prog = em_progresso_div(f.get('em_progresso'))
    alp = alpar_div(alpar)
    out = []
    for d in DIVS:
        m, p, al = montar[d], prog[d], alp.get(d) or {'total': 0, 'andares': {}}
        out.append({'div': d, 'montar': m['total'], 'alpar': al['total'], 'progresso': p['total'], 'tarefas_prog': p['tarefas'],
                    'total': m['total'] + al['total'] + p['total'],
                    'andares': {a: m['andares'].get(a, 0) + al['andares'].get(a, 0) + p['andares'].get(a, 0) for a in ANDARES_DIV[d]}})
    return out


DE_CIMA = ['M3', 'M2', 'M1', 'MT']


def andares_montar(foto, tipo=None):
    """Cards por andar: peças no andar onde o item é pego; 'Só no MT' e cada rota multinível que passa pelo andar."""
    tipos = {k: v for k, v in ((foto or {}).get('tipos') or {}).items() if not tipo or k == tipo}
    soma_t = lambda a, k: sum(num(((x or {}).get(a) or {}).get(k)) for x in tipos.values())  # noqa: E731
    cards = {a: {'andar': a, 'pecas': soma_t(a, 'pecas'), 'tarefas': soma_t(a, 'tarefas'),
                 'simples': {'pecas': soma_t(a, 'pecas'), 'tarefas': soma_t(a, 'tarefas')}, 'rotas': {}} for a in ANDARES}
    total_rota = {}
    for m in (foto or {}).get('multinivel') or []:
        if tipo and m.get('tipo') != tipo:
            continue
        ands = [a for a in ANDARES if num(((m.get('andares') or {}).get(a) or {}).get('pecas')) > 0]
        if len(ands) < 2:
            continue
        ori = m.get('andar_origem') if m.get('andar_origem') in ands else ands[0]
        rota = [a for a in DE_CIMA if a in ands]
        k = ' → '.join(rota)
        total_rota[k] = total_rota.get(k, 0) + sum(num(m['andares'][a].get('pecas')) for a in ands)
        for a in ands:
            c = cards[a]
            p = num(m['andares'][a].get('pecas'))
            r = c['rotas'].setdefault(k, {'rota': rota, 'pecas': 0, 'tarefas': 0})
            r['pecas'] += p
            c['simples']['pecas'] -= p
            if a == ori:
                r['tarefas'] += 1
                c['simples']['tarefas'] -= 1
    out = []
    for a in ANDARES:
        c = cards[a]
        linhas = []
        if c['simples']['pecas'] > 0:
            linhas.append({'rota': f'Só no {a}', 'pecas': c['simples']['pecas'], 'tarefas': max(0, c['simples']['tarefas']), 'total': None})
        for k, r in sorted(c['rotas'].items(), key=lambda x: -x[1]['pecas']):
            linhas.append({'rota': k, 'pecas': r['pecas'], 'tarefas': r['tarefas'], 'total': total_rota.get(k, 0)})
        out.append({'andar': a, 'pecas': c['pecas'], 'tarefas': c['tarefas'], 'linhas': linhas})
    return out


def tarefas_montar(tarefas):
    t = lambda tipo, a: num(((tarefas.get(tipo) or {}).get(a) or {}).get('tarefas'))  # noqa: E731
    return {'FTW': t('B2B', 'MT') + t('B2B', 'M1'), 'APP/HDW': t('B2B', 'M2') + t('B2B', 'M3'),
            'ECOM': sum(t('B2C', a) for a in ANDARES)}


# ------------------------------------------------------------------ carrinhos e caixas

CAIXAS_CARRINHO = {'C01': 6, 'C12': 6, 'C02': 9, 'C03': 9, 'C05': 12}
TOTES_CARRINHO = 6
LIMITE_CAIXA = 0.5


def nome_caixa(t):
    return {'C01': '01', 'C12': '1.2', 'C02': '02', 'C03': '03', 'C05': '05'}.get(t, str(t).lstrip('C'))


def caixas_do_andar(container_size, andar):
    r = {}
    for a in (container_size or {}).get('andares') or []:
        if a.get('andar') == andar:
            for c, n in (a.get('olpns') or {}).items():
                r[c] = r.get(c, 0) + num(n)
    return r


def carrinhos(container_size):
    caixas = {}
    for a in (container_size or {}).get('andares') or []:
        d = caixas.setdefault(a.get('andar'), {})
        for c, n in (a.get('olpns') or {}).items():
            d[c] = d.get(c, 0) + num(n)
    return [{'andar': a, 'carrinhos': sum(math.ceil(caixas[a].get(c, 0) / n) for c, n in CAIXAS_CARRINHO.items())}
            for a in ANDARES if a in caixas]


def carrinhos_ecom(tarefas):
    t = lambda tipo, a: num(((tarefas.get(tipo) or {}).get(a) or {}).get('tarefas'))  # noqa: E731
    out = []
    for a in ANDARES:
        am, az = t('B2C', a), t('PP', a)
        if am + az > 0:
            out.append({'andar': a, 'amarelo': am, 'azul': az, 'carrinhos': math.ceil((am + az) / TOTES_CARRINHO)})
    return out


ORDEM_BYORDER = ['M3', 'M2', 'M1', 'MT']


def aviso_byorder(t):
    """BY ORDER começa de cima: carrinho montado num andar abaixo do mais alto que ele coleta = aviso."""
    pos = lambda a: ORDEM_BYORDER.index(a) if a in ORDEM_BYORDER else 99  # noqa: E731
    andares = (t or {}).get('andares') or []
    if not t or not t.get('andar') or not andares:
        return None
    comeca = sorted(andares, key=pos)[0]
    return {'montado': t['andar'], 'comeca': comeca} if pos(comeca) < pos(t['andar']) else None


# ------------------------------------------------------------------ datas

def ler_data(iso):
    """ISO (com ou sem Z/offset) -> datetime no horário local (UTC-3), sem fuso."""
    if not iso:
        return None
    s = str(iso).strip()
    try:
        if s.endswith('Z'):
            return datetime.fromisoformat(s[:-1]) - timedelta(hours=3)
        d = datetime.fromisoformat(s)
        if d.tzinfo is not None:
            from datetime import timezone
            return d.astimezone(timezone(timedelta(hours=-3))).replace(tzinfo=None)
        return d
    except ValueError:
        return None


def hhmm(iso):
    d = ler_data(iso)
    return d.strftime('%H:%M') if d else ''


def idade_min(iso):
    d = ler_data(iso)
    return None if d is None else (agora_local() - d).total_seconds() / 60


def ler_utc(iso):
    """Data do Manhattan (UTC, às vezes sem o Z) -> horário local."""
    if not iso:
        return None
    s = str(iso).strip()
    return ler_data(s if s.endswith('Z') or re.search(r'[+-]\d\d:?\d\d$', s) else s + 'Z')


def dia_hora(d):
    return d.strftime('%d/%m %H:%M') if d else '—'


def tempo_desde(iso, utc=True):
    """'3h 05min' e a cor (verde ≤ 5h, amarelo ≤ 8h, vermelho) desde a data."""
    d = ler_utc(iso) if utc else ler_data(iso)
    if not d:
        return None
    m = max(0, int((agora_local() - d).total_seconds() // 60))
    h, dias = m // 60, m // 1440
    texto = f'{dias}d {h % 24}h {m % 60:02d}min' if dias else f'{h}h {m % 60:02d}min'
    return {'texto': texto, 'min': m, 'cor': '🟢' if m <= 300 else ('🟡' if m <= 480 else '🔴'), 'quando': d}


def termos(busca):
    return [t for t in re.split(r'[\s,;]+', str(busca or '').strip().upper()) if t]


def bate(valor, ts):
    v = str(valor or '').upper()
    return bool(v) and any(t in v for t in ts)
