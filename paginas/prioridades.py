# -*- coding: utf-8 -*-
"""Prioridades: cola a lista de tarefas prioritárias (a tabela Status / Task / Source location do Manhattan, ou só
as WRPICK separadas por vírgula) e acompanha o status de cada uma no banco (de 100 em 100). Um card por andar com
Ready / Assigned / In Progress / Completed e as Ready agrupadas por rua. A lista fica salva no SQLite local."""
import re

import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local

from . import comum

LOTE = 100
INTERVALO_S = 180
ST = {'ready': 'Ready', 'assigned': 'Assigned', 'prog': 'In Progress', 'feita': 'Completed', 'cancelada': 'Cancelada', 'nao': 'Não achada', '': 'Aguardando'}
ORDEM = ['prog', 'assigned', 'ready', '', 'nao', 'cancelada', 'feita']
RUA_PERTO, JUNTA = 1, 0.5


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
    m = {}
    for o in t.get('olpns') or []:
        for p in o.get('picks') or []:
            pid = str(p.get('tarefa') or '').upper()
            if pid:
                m.setdefault(pid, {'tarefa': pid, 'carrinho': p.get('carrinho'), 'status': norm_status(p.get('status')), 'usuario': p.get('usuario')})
    return list(m.values())[:4]


def verificar(dados):
    tarefas = dados.get('tarefas') or []
    abertas = [x['t'] for x in tarefas if x.get('status') not in ('feita', 'cancelada')]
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
        novas.append({**x, 'local': local, 'andar': andar, 'status': status, 'usuario': t.get('usuario'), 'carrinho': t.get('carrinho') or x.get('carrinho'),
                      'picks': picks_de(t), 'cross': list(dict.fromkeys(o['cross_ref'] for o in t.get('olpns') or [] if o.get('cross_ref')))[:12],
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


@st.fragment(run_every=INTERVALO_S)
def acompanhar(filtro, q):
    dados = servico.prioridades()
    tarefas = dados.get('tarefas') or []
    if not tarefas:
        st.info('Nenhuma lista colada.')
        return
    idade = C.idade_min(dados.get('verificado_em'))
    venc = idade is None or idade * 60 >= INTERVALO_S - 5
    if venc and any(x.get('status') not in ('feita', 'cancelada') for x in tarefas):
        try:
            with st.spinner('verificando no banco…'):
                dados = verificar(dados)
                tarefas = dados['tarefas']
        except Exception as e:  # noqa: BLE001
            st.error(f'Não verifiquei: {e}')
    st.caption(f'{len(tarefas)} tarefas · colada às {C.hhmm(dados.get("colado_em")) or "—"} · verificado às {C.hhmm(dados.get("verificado_em")) or "—"} '
               f'(verifica sozinho a cada {INTERVALO_S // 60} min com a tela aberta)')
    andares = [a for a in C.ANDARES if any(x.get('andar') == a for x in tarefas)] + (['?'] if any(not x.get('andar') for x in tarefas) else [])
    for col, a in zip(st.columns(max(1, len(andares))), andares):
        xs = [x for x in tarefas if (x.get('andar') or '?') == a and x.get('status') != 'cancelada']
        feitas = sum(1 for x in xs if x.get('status') == 'feita')
        with col, st.container(border=True):
            pct = feitas / len(xs) if xs else 0
            cor = '🟢' if pct >= 1 else ('🟡' if pct >= .5 else '🔴')
            st.metric(a, f'{cor} {round(pct * 100)}%', f'{feitas} de {len(xs)} completadas', delta_color='off')
            st.caption(' · '.join(f'{ST[s]} **{sum(1 for x in xs if x.get("status") == s)}**' for s in ('ready', 'assigned', 'prog')))
    linhas = []
    for x in sorted(tarefas, key=lambda x: (C.ANDARES.index(x['andar']) if x.get('andar') in C.ANDARES else 9, ORDEM.index(x.get('status') or ''), x['t'])):
        if filtro != 'Todas' and ST.get(x.get('status') or '') != filtro:
            continue
        if q and not any(q in str(v or '').upper() for v in (x['t'], x.get('local'), x.get('carrinho'), x.get('usuario'))):
            continue
        picks = ', '.join(f'{p["tarefa"]} {p.get("carrinho") or ""} ({ST.get(p["status"], "")})' for p in x.get('picks') or [])
        linhas.append({'Andar': x.get('andar') or '?', 'Tarefa': x['t'], 'Status': ST.get(x.get('status') or '', x.get('status')),
                       'Endereço': x.get('local') or '—', 'Ruas': faixas(x['ruas']) if x.get('ruas') else '', 'Pick cart': x.get('carrinho') or '',
                       'Usuário': x.get('usuario') or '', 'PICK': picks, 'Mudou às': C.hhmm(x.get('mudou'))})
    df = pd.DataFrame(linhas)
    comum.tabela(df)
    comum.baixar_csv(df, 'prioridades')
    ready = [x for x in tarefas if x.get('status') == 'ready']
    if ready:
        st.markdown('**Ready agrupadas por rua** (para montar o carrinho junto)')
        for a in [a for a in C.ANDARES if any(x.get('andar') == a for x in ready)]:
            with st.expander(f'{a} · {sum(1 for x in ready if x.get("andar") == a)} Ready'):
                for g in grupos_rua([x for x in ready if x.get('andar') == a])[:8]:
                    st.markdown(f'*{g["rot"]}* · {len(g["lista"])} tarefa(s)')
                    st.code(','.join(x['t'] for x in g['lista'] if x['t'].startswith('WRPICK')) or '—', language=None)


def pagina():
    st.title('Prioridades')
    with st.expander('Colar a lista de prioridades', expanded=not (servico.prioridades().get('tarefas'))):
        txt = st.text_area('A tabela Status / Task / Source location do Manhattan, ou só as WRPICK separadas por vírgula', height=150, key='prio_txt')
        c1, c2, c3 = st.columns(3)
        acao = None
        if c1.button('Adicionar à lista', type='primary'):
            acao = 'add'
        if c2.button('Substituir a lista'):
            acao = 'sub'
        if c3.button('Limpar a lista'):
            servico.salvar_prioridades({'tarefas': []})
            st.rerun()
        if acao:
            lidas = ler_colado(txt)
            if not lidas:
                st.error('Não achei nenhuma tarefa (WRPICK… / PICK…) no que foi colado.')
            else:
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
                st.rerun()
    c1, c2 = st.columns([3, 2])
    filtro = c1.segmented_control('Status', ['Todas'] + [ST[s] for s in ORDEM if s], default='Todas', key='prio_filtro') or 'Todas'
    q = c2.text_input('Buscar tarefa, endereço, carrinho ou usuário', key='prio_busca').strip().upper()
    if st.button('Verificar agora'):
        try:
            with st.spinner('verificando no banco…'):
                verificar(servico.prioridades())
        except Exception as e:  # noqa: BLE001
            st.error(f'Não verifiquei: {e}')
    acompanhar(filtro, q)
