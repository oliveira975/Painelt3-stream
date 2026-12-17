# -*- coding: utf-8 -*-
"""BY ORDER e Persona: WRPICK para montar por andar (simples e multinível), grupos com as WRPICK,
aviso de carrinho montado abaixo do andar de início e os carrinhos montados."""
import re

import pandas as pd
import streamlit as st

from painel import calculos as C

from . import comum, pick_cart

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


def tela(persona):
    nome = 'Persona' if persona else 'BY ORDER'
    chave = 'para_montar_persona' if persona else 'para_montar_byorder'
    d = comum.foto(chave) or {}
    carts = comum.foto('pick_cart') or {}
    st.caption(f'Para montar lido às {C.hhmm(comum.foto_quando(chave)) or "—"} · carrinhos às {C.hhmm(comum.foto_quando("pick_cart")) or "—"} · atualiza a cada 1 min')
    marca = 'persona' if persona else 'byorder'
    lista_c = carts.get('lista') or []
    errados = [(t, C.aviso_byorder(t)) for t in lista_c if t.get(marca)]
    errados = [x for x in errados if x[1]]
    if errados:
        st.error(f'⚠ {len(errados)} carrinho(s) {nome} montado(s) abaixo do andar de início:  \n' + '  \n'.join(
            f'{t.get("carrinho") or ""} montado no **{a["montado"]}**, tem coleta no **{a["comeca"]}** `{t.get("tarefa")}`' + (f' · {t["usuario"]}' if t.get('usuario') else '')
            for t, a in errados))
    elif lista_c and not any(marca in t for t in lista_c):
        st.caption(f'O coletor ainda não marcou quais carrinhos são de {nome}.')

    tipos = d.get('tipos') or {}
    soma = lambda filtro, a, campo: sum(C.num(((x or {}).get(a) or {}).get(campo)) for t, x in tipos.items() if filtro(t))  # noqa: E731
    andares = [{'andar': a, 'st': soma(lambda t: not eh_multi(t), a, 'tarefas'), 'sp': soma(lambda t: not eh_multi(t), a, 'pecas'),
                'mt': soma(eh_multi, a, 'tarefas'), 'mp': soma(eh_multi, a, 'pecas')} for a in ORDEM]
    tt, tp = sum(a['st'] + a['mt'] for a in andares), sum(a['sp'] + a['mp'] for a in andares)
    st.subheader(f'Para montar · {C.fmt(tt)} tarefas · {C.fmt(tp)} peças')
    for col, a in zip(st.columns(4), andares):
        with col, st.container(border=True):
            st.metric(a['andar'], f'{C.fmt(a["st"] + a["mt"])} tarefas', f'{C.fmt(a["sp"] + a["mp"])} pç', delta_color='off')
            st.caption(f'Simples **{C.fmt(a["st"])}** · {C.fmt(a["sp"])} pç  \nMultinível **{C.fmt(a["mt"])}** · {C.fmt(a["mp"])} pç')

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
    if grupos:
        comum.tabela(grupos)
        if wr_linhas:
            with st.expander(f'Todas as WRPICK ({len(wr_linhas)})'):
                df = pd.DataFrame(wr_linhas)
                comum.tabela(df)
                comum.baixar_csv(df, 'wrpick_' + marca)
    else:
        st.caption(f'Nada de {nome} para montar.')
    st.subheader(f'Carrinhos {nome} montados')
    pick_cart.tela(marca)


@st.fragment(run_every=comum.ATUALIZA_S)
def _byorder():
    tela(False)


@st.fragment(run_every=comum.ATUALIZA_S)
def _persona():
    tela(True)


def pagina_byorder():
    st.title('BY ORDER')
    _byorder()
    diagnostico()


def _diagnostico():
    """O que o banco tem de BYOrder em aberto (Held, Ready, Assigned, In Progress) nos últimos 14 dias:
    pela transação / task group, e os carrinhos (PICK) cujas linhas têm resource group do BYOrder."""
    from collections import Counter

    from painel.manhattan import consultas as m
    from painel.manhattan.consultas import NOME_STATUS, s, sv
    from painel.manhattan.telas import e_byorder_grupo, e_persona

    tarefas = []
    for st_ in ('2000', '3000', '5000', '7000'):
        tarefas += m.tarefas_byorder(st_, 14)
    grupos = {}
    for r in m.grupos_das_tarefas([sv(t, 'TaskId') for t in tarefas]):
        if s(r, 'TaskGroupId'):
            grupos.setdefault(sv(r, 'TaskId'), set()).add(s(r, 'TaskGroupId'))
    c = Counter()
    for t in tarefas:
        tid = sv(t, 'TaskId')
        c[('PICK (carrinho)' if tid.upper().startswith('PICK') else 'WRPICK', NOME_STATUS.get(sv(t, 'Status'), sv(t, 'Status')),
           sv(t, 'TransactionId'), ' · '.join(sorted(grupos.get(tid, []))) or '(sem grupo)',
           'sim' if e_persona(sv(t, 'TransactionId')) else '')] += 1
    por_tarefa = [{'Tipo': k[0], 'Status': k[1], 'Transação': k[2], 'Task groups': k[3], 'Persona': k[4], 'Tarefas': n}
                  for k, n in sorted(c.items())]

    carts = m.tarefas(status=['3000', '5000', '7000'], dias=14, com_carrinho=True)
    ids = [sv(t, 'TaskId') for t in carts if sv(t, 'TaskId').upper().startswith('PICK')]
    rg = {}
    for d in m.detalhes(ids):
        if e_byorder_grupo(sv(d, 'ResourceGroupId')):
            rg.setdefault(sv(d, 'TaskId'), set()).add(sv(d, 'ResourceGroupId'))
    c2 = Counter()
    for t in carts:
        tid = sv(t, 'TaskId')
        if tid in rg:
            c2[(NOME_STATUS.get(sv(t, 'Status'), sv(t, 'Status')), sv(t, 'TransactionId'), ' · '.join(sorted(rg[tid])))] += 1
    por_carrinho = [{'Status': k[0], 'Transação': k[1], 'Resource groups': k[2], 'Carrinhos': n} for k, n in sorted(c2.items())]
    return por_tarefa, por_carrinho


def diagnostico():
    with st.expander('Conferir no banco: o que existe de BYOrder em aberto'):
        st.caption('Lista as tarefas em aberto dos últimos 14 dias com transação *BYOrder* ou task group do BYOrder '
                   '(*BYOrder*, BY_ORD_*, BY_Multi), e os carrinhos cujas linhas têm resource group do BYOrder. '
                   'Serve para ver os nomes reais quando algo não aparece na tela. Só leitura.')
        if st.button('Conferir', key='byo_diag'):
            try:
                st.session_state['byo_diag_res'] = _diagnostico()
            except Exception as e:  # noqa: BLE001
                st.error(f'O banco não respondeu: {e}')
        r = st.session_state.get('byo_diag_res')
        if r:
            st.markdown('**Tarefas (WRPICK e carrinhos) por transação e task group**')
            comum.tabela(r[0]) if r[0] else st.caption('Nenhuma.')
            st.markdown('**Carrinhos com resource group do BYOrder**')
            comum.tabela(r[1]) if r[1] else st.caption('Nenhum.')


def pagina_persona():
    st.title('Persona')
    _persona()
