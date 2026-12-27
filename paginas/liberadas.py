# -*- coding: utf-8 -*-
"""E-commerce: tarefas liberadas por hora em cada andar (foto ecom_ready) e peças do turno por tipo
(Multi, Single, BY ORDER e Bulk, foto extras_ecom)."""
import re
from datetime import timedelta

import pandas as pd
import streamlit as st

from painel import calculos as C
from painel.manhattan.consultas import agora_local
from painel.turno import ESCALAS

from . import comum


def inicio_turno(esc):
    """Começo do turno em horário local (datetime)."""
    e = ESCALAS[esc]
    a = agora_local()
    ini = a.replace(hour=e['inicio'], minute=e.get('ini_min', 0), second=0, microsecond=0)
    return ini if a >= ini else ini - timedelta(days=1)


def grupo_de(t):
    t = t or ''
    if re.search('bulk', t, re.I):
        return 'Bulk'
    if re.search('by ?order', t, re.I):
        return 'BY ORDER'
    if re.search('multi', t, re.I):
        return 'Multi'
    return 'Single' if re.search('single', t, re.I) else 'Outro'


def liberadas(esc):
    d = comum.foto('ecom_ready')
    st.subheader('Tarefas liberadas por hora')
    if d is None:
        st.info('⏳ Aguardando o coletor (lista das WRPICK do E-commerce no Para montar)')
        return
    ini = inicio_turno(esc)
    ini_k = ini.strftime('%Y-%m-%dT%H')
    fim_k = (ini + timedelta(hours=len(ESCALAS[esc]['horas']))).strftime('%Y-%m-%dT%H')
    cel, horas = {}, set()
    for k, c in (d.get('coortes') or {}).items():
        h, a = (k.split('|') + [''])[:2]
        if not ini_k <= h < fim_k:
            continue
        horas.add(h)
        x = cel.setdefault(a, {}).setdefault(h, {'caiu': 0, 'pc': 0})
        x['caiu'] += C.num(c.get('caiu'))
        x['pc'] += C.num(c.get('pc'))
    cols = sorted(horas)
    if not cel:
        st.caption('Nenhuma tarefa do E-commerce liberada neste turno ainda.')
    else:
        linhas = []
        for a in C.ANDARES + sorted(set(cel) - set(C.ANDARES)):
            if a not in cel:
                continue
            l = {'Andar': a}
            for h in cols:
                x = cel[a].get(h)
                l[h[11:13] + 'h'] = f'{C.fmt(x["caiu"])} ({C.fmt(x["pc"])} pç)' if x and x['caiu'] else '—'
            l['No turno'] = f'{C.fmt(sum(x["caiu"] for x in cel[a].values()))} ({C.fmt(sum(x["pc"] for x in cel[a].values()))} pç)'
            linhas.append(l)
        comum.tabela(linhas)
        st.caption('Tarefas (e peças) liberadas em cada hora, em cada andar. A hora é a da liberação no banco.')
    libs = [x for x in d.get('liberacoes') or [] if (C.ler_data(x.get('em')) or ini) >= ini][-8:][::-1]
    if libs:
        st.markdown(f'**Liberações** ({d.get("min_aviso") or 10}+ tarefas de uma vez num andar)')
        for x in libs:
            st.markdown(f'- {C.hhmm(x.get("em"))} **{x.get("andar")}** · {C.fmt(x.get("tarefas"))} tarefas · {C.fmt(x.get("pecas"))} pç'
                        + (f'  \n  {x["texto"]}' if x.get('texto') else ''))


def tipos(esc):
    x = comum.foto('extras_ecom') or {}
    c = x.get('criterios')
    st.subheader('Peças do turno por tipo')
    if not c:
        st.info('⏳ Aguardando o coletor (conta as tarefas por tipo a cada 15 min)')
        return
    tem_pecas = isinstance(c.get('linhas'), list)
    do_crit = c['linhas'] if tem_pecas else [[t, '—', h, n, 0] for t, v in (c.get('por_tipo') or {}).items() for h, n in (v.get('por_hora') or {}).items()]
    byo = x.get('byorder') or {}
    bipadas = ([['BY ORDER', k.split('|')[0], k.split('|')[1], 1, pc] for k, pc in (byo.get('por_andar_hora') or {}).items()] if byo.get('por_andar_hora')
               else [['BY ORDER', '—', h, 1, pc] for h, pc in (byo.get('por_hora') or {}).items()])
    bipadas += [['Bulk', '—', h, 1, pc] for h, pc in ((x.get('bulk') or {}).get('por_hora') or {}).items()]
    brutas = [l for l in do_crit if grupo_de(l[0]) not in ('BY ORDER', 'Bulk')] + ([l for l in bipadas if C.num(l[4]) > 0] if tem_pecas else [])
    if not brutas:
        st.caption(f'O banco não tem o Picking task criteria nas {C.fmt(c.get("sem_criterio"))} WRPICK montadas no turno.' if c.get('sem_criterio')
                   else 'Nenhuma tarefa do E-commerce montada neste turno ainda.')
        return
    df = pd.DataFrame(brutas, columns=['tipo', 'andar', 'hora', 'n', 'pc'])
    df['grupo'] = df['tipo'].map(grupo_de)
    df['v'] = df['pc'] if tem_pecas else df['n']
    andares = [a for a in C.ANDARES if a in set(df['andar'])]
    sel = st.segmented_control('Andar', ['Todos'] + andares, default='Todos', key='lib_andar') or 'Todos'
    base = df if sel == 'Todos' else df[(df['andar'] == sel) & (df['grupo'] != 'Bulk')]
    ordem = [g for g in ['Multi', 'Single', 'BY ORDER', 'Bulk', 'Outro'] if g in set(base['grupo'])]
    tab = base.pivot_table(index='hora', columns='grupo', values='v', aggfunc='sum', fill_value=0).reindex(columns=ordem, fill_value=0)
    tab = tab.reindex([h for h in ESCALAS[esc]['horas'] if h in tab.index])
    tab['Total'] = tab.sum(axis=1)
    tab.loc['No turno'] = tab.sum()
    tab.index = [i + 'h' if i != 'No turno' else i for i in tab.index]
    st.caption(' · '.join(f'**{C.fmt(tab.loc["No turno", g])}**{" pç" if tem_pecas else ""} {g}' for g in ordem) + (f' · no {sel}' if sel != 'Todos' else ''))
    st.dataframe(tab.astype(int).rename_axis('Hora'), width='stretch')
    if tem_pecas:
        pa = df[(df['grupo'] != 'Bulk') & (df['andar'] != '—')].pivot_table(index='andar', columns='grupo', values='pc', aggfunc='sum', fill_value=0)
        if len(pa):
            pa = pa.reindex([a for a in C.ANDARES if a in pa.index] + sorted(set(pa.index) - set(C.ANDARES)))
            pa['Total'] = pa.sum(axis=1)
            pa.loc['Total'] = pa.sum()
            st.markdown('**Por andar · no turno**')
            st.dataframe(pa.astype(int).rename_axis('Andar'), width='stretch')
    st.caption(('Peças bipadas no turno, pela hora e pelo andar do bip. Multi e Single pelo criteria da WRPICK de cada peça; BY ORDER e Bulk '
                'são os mesmos números dos painéis deles; o Bulk não é do mezanino e fica fora do andar.' if tem_pecas
                else 'Quantidade de tarefas pela hora em que foram concluídas.')
               + (f' {C.fmt(c["sem_criterio"])} sem criteria não entram.' if c.get('sem_criterio') else '')
               + (f' Atualizado {C.hhmm(c.get("atualizado_em"))}.' if c.get('atualizado_em') else ''))


@st.fragment(run_every=60)
def conteudo():
    esc = comum.escala()
    liberadas(esc)
    st.divider()
    tipos(esc)


def pagina():
    st.title('Liberadas E-com')
    conteudo()
