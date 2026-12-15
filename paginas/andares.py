# -*- coding: utf-8 -*-
"""Andares: quem está coletando em cada andar agora, pela divisão e andar do último bip."""
import streamlit as st

from painel import calculos as C
from painel.manhattan.consultas import agora_local

from . import comum

ORDEM = ['M3', 'M2', 'M1', 'MT']
DIVS_ANDAR = {'M3': ['APP/HDW', 'ECOM'], 'M2': ['APP/HDW', 'ECOM'], 'M1': ['FTW', 'ECOM'], 'MT': ['FTW', 'ECOM']}
ROTULO = {'APP/HDW': 'Appl', 'FTW': 'FTW', 'ECOM': 'Ecom'}
JANELAS = {'15 min': 15, '30 min': 30, '1 hora': 60, 'Turno todo': 0}


def selo(op, minutos, termo):
    cor = 'green' if minutos <= 5 else ('orange' if minutos <= 15 else 'red')
    txt = f'{op} · {minutos} min' if minutos else f'{op} · agora'
    if termo and termo in op.upper():
        return f'**:{cor}-background[🔎 {txt}]**'
    return f':{cor}-background[{txt}]'


@st.fragment(run_every=20)
def conteudo(janela, termo):
    ultimo = comum.estado().get('ultimoBip') or {}
    agora = agora_local()
    m = {}
    for div, ops in ultimo.items():
        for op, x in (ops or {}).items():
            t = C.ler_data((x or {}).get('ultimo'))
            if t and (op not in m or t > m[op]['t']):
                m[op] = {'op': op, 'div': div, 'andar': (x or {}).get('andar') or '', 't': t}
    pessoas = list(m.values())
    for p in pessoas:
        p['min'] = max(0, int((agora - p['t']).total_seconds() // 60))
    ativos = [p for p in pessoas if not janela or p['min'] <= janela]
    mais_recente = max((p['t'] for p in pessoas), default=None)
    st.caption(f'{len(ativos)} picker(s) · cada um no andar e na divisão do último bip'
               + (f' (bipou nos últimos {janela} min)' if janela else '') + f' · último bip às {mais_recente.strftime("%H:%M") if mais_recente else "—"}')
    if not pessoas:
        st.info('Ainda não chegou nenhum bip do turno.')
        return
    if not any(p['andar'] for p in pessoas):
        st.warning('O andar do último bip ainda não chegou.')
    for col, andar in zip(st.columns(4), ORDEM):
        do_andar = [p for p in ativos if p['andar'] == andar]
        divs = DIVS_ANDAR[andar] + sorted({p['div'] for p in do_andar} - set(DIVS_ANDAR[andar]))
        with col, st.container(border=True):
            st.markdown(f'### {andar}  \n{len(do_andar)} picker(s)')
            for d in divs:
                lista = sorted([p for p in do_andar if p['div'] == d], key=lambda p: p['op'])
                st.markdown(f'**{ROTULO.get(d, d)}: {len(lista)}**')
                if lista:
                    st.markdown('  \n'.join(selo(p['op'], p['min'], termo) for p in lista))
                else:
                    st.caption('ninguém')
    sem = sorted([p for p in ativos if p['andar'] not in ORDEM], key=lambda p: p['op'])
    if sem:
        with st.container(border=True):
            st.markdown(f'**Sem andar: {len(sem)}**')
            st.markdown(' '.join(selo(f'{p["op"]} ({ROTULO.get(p["div"], p["div"])})', p['min'], termo) for p in sem))


def pagina():
    st.title('Andares')
    c1, c2 = st.columns([2, 1])
    j = c1.segmented_control('Sem bipar há no máximo', list(JANELAS), default='30 min', key='andares_janela') or '30 min'
    busca = c2.text_input('Buscar login', key='andares_busca').strip().upper()
    conteudo(JANELAS[j], busca)
