# -*- coding: utf-8 -*-
"""Prioridades: cola a lista de tarefas prioritárias (a tabela Status / Task / Source location do Manhattan, ou só
as WRPICK separadas por vírgula) e acompanha o status de cada uma no banco (de 100 em 100). Montada a WRPICK, segue
a oLPN até a PICK e o pick cart number. Um card por andar com
Ready / Assigned / In Progress / Completed e as Ready agrupadas por rua. A lista fica salva no SQLite local."""

import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico

from . import comum

from painel.prioridades import INTERVALO_S, ORDEM, ST, faixas, grupos_rua, verificar  # noqa: F401
from painel import prioridades as P


@st.fragment(run_every=INTERVALO_S)
def acompanhar(filtro, q):
    dados = servico.prioridades()
    tarefas = dados.get('tarefas') or []
    if not tarefas:
        st.info('Nenhuma lista colada.')
        return
    idade = C.idade_min(dados.get('verificado_em'))
    venc = idade is None or idade * 60 >= INTERVALO_S - 5
    if venc and any(P.rastreando(x) for x in tarefas):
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
        if q and not P.busca_bate(x, q):
            continue
        linhas.append({'Andar': x.get('andar') or '?', 'Tarefa': x['t'], 'Status': ST.get(x.get('status') or '', x.get('status')),
                       'Endereço': x.get('local') or '—', **P.rastreio(x), 'Mudou às': C.hhmm(x.get('mudou'))})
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
            try:
                P.colar(txt, acao)
                st.rerun()
            except servico.ErroEntrada as e:
                st.error(str(e))
    c1, c2 = st.columns([3, 2])
    filtro = c1.segmented_control('Status', ['Todas'] + [ST[s] for s in ORDEM if s], default='Todas', key='prio_filtro') or 'Todas'
    q = c2.text_input('Buscar tarefa, oLPN, PICK, endereço, carrinho ou usuário', key='prio_busca').strip().upper()
    if st.button('Verificar agora'):
        try:
            with st.spinner('verificando no banco…'):
                verificar(servico.prioridades())
        except Exception as e:  # noqa: BLE001
            st.error(f'Não verifiquei: {e}')
    acompanhar(filtro, q)
