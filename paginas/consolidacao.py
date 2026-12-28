# -*- coding: utf-8 -*-
"""Consolidação: um card por resource batch com as tarefas, os pick carts e os totes, onde cada tote está
(picking -> FLW) e a situação do batch. Foto do coletor (chave consolidacao)."""
import streamlit as st

from painel import calculos as C

from . import comum

SIT = {'consolidacao': ('Em consolidação', '🔄'), 'pronta': ('Pronta para consolidação', '✅'),
       'a_caminho': ('A caminho do FLW', '🚚'), 'picking': ('Picking', '⏳')}
EST_TOTE = {'consolidacao': 'Em consolidação', 'flw': 'No FLW', 'a_caminho': 'A caminho', 'picking': 'Em separação'}


def hm(t):
    return t[11:16] if t else '—'


def dm(t):
    return f'{t[8:10]}/{t[5:7]} {t[11:16]}' if t else '—'


def dur(m):
    return '' if m is None else (f'{m} min' if m < 60 else f'{m // 60}h{m % 60:02d}')


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(filtro, q):
    dados = comum.foto('consolidacao')
    if comum.aguardando(dados):
        return
    lista = dados.get('batches') or []
    conta = dados.get('contagem') or {}
    for col, (k, (nome, ic)) in zip(st.columns(4), SIT.items()):
        col.metric(f'{ic} {nome}', conta.get(k, 0))
    st.caption(f'Batches das últimas {dados.get("janela_h", "—")} h · banco lido às {C.hhmm(comum.foto_quando("consolidacao")) or "—"} · {comum.cada_txt()}')
    chave = {v[0]: k for k, v in SIT.items()}.get(filtro)
    vis = [b for b in lista if (not chave or b.get('situacao') == chave) and
           (not q or q in b['batch'].upper() or any(q in c.upper() for c in b.get('carrinhos') or []) or
            any(q in c['local'].upper() for c in b.get('flws') or []) or any(q in t['tote'].upper() for t in b.get('lista_totes') or []))]
    if not vis:
        st.info('Nenhum batch com esse filtro.' if lista else 'Nenhum batch nas últimas horas.')
        return
    for i in range(0, len(vis), 3):
        for col, b in zip(st.columns(3), vis[i:i + 3]):
            nome, ic = SIT.get(b.get('situacao'), SIT['picking'])
            with col, st.container(border=True):
                idade = C.tempo_desde(b.get('batch_desde'), utc=False)
                st.markdown(f'**`{b["batch"]}`** · {ic} {nome}' + (f'  \n{idade["cor"]} {idade["texto"]}' if idade else ''))
                tot = b.get('totes') or 0
                st.progress(b.get('no_flw', 0) / tot if tot else 0.0, text=f'Totes no FLW {b.get("no_flw", 0)}/{tot}')
                st.caption(f'Tarefas {b.get("tarefas", 0) - b.get("tarefas_abertas", 0)}/{b.get("tarefas", 0)} concluídas · Peças {C.fmt(b.get("pecas"))}')
                s = b.get('situacao')
                if s == 'picking':
                    st.caption(f'{b.get("tarefas_abertas")} tarefa(s) aberta(s)' + (f' · {b["em_separacao"]} tote(s) em separação' if b.get('em_separacao') else ''))
                elif s == 'a_caminho':
                    st.caption(f'Picking concluído · faltam {b.get("a_caminho")} tote(s) chegar ao FLW')
                elif s == 'pronta':
                    esp = C.idade_min(b.get('pronta_em'))
                    st.caption((f'Todos no FLW desde {hm(b.get("pronta_em"))}' if b.get('pronta_em') else 'Todos no FLW') + (f' · esperando há {dur(int(esp))}' if esp is not None else ''))
                elif s == 'consolidacao':
                    st.caption(f'PACK desde {hm(b.get("consolidacao_em"))}')
                flws = b.get('flws') or []
                st.markdown(' '.join(f'`{c["local"]}{" · " + str(c["totes"]) if len(flws) > 1 else ""}`' for c in flws) or '_sem FLW ainda_')
                with st.expander(f'Ver {tot} tote(s) e {b.get("tarefas", 0)} tarefa(s)'):
                    comum.tabela([{'Tote': t['tote'], 'Situação': EST_TOTE.get(t.get('estado'), t.get('estado')),
                                   'Tarefa': ', '.join(t.get('tarefas') or []), 'Carrinho': ', '.join(t.get('carrinhos') or []),
                                   'Último pick': dm(t.get('ultimo_pick')), 'FLW': f'{t["flw_local"]} {hm(t.get("flw_em")) if t.get("flw_em") else ""}'.strip() if t.get('flw_local') else '—',
                                   'PACK': f'{t["pack"]} {hm(t.get("pack_em"))}' if t.get('pack') else '—'} for t in b.get('lista_totes') or []])
                    comum.tabela([{'Tarefa': t['tarefa'], 'Status': t.get('status'), 'Pick cart': t.get('carrinho') or '—',
                                   'Picker': t.get('usuario') or '—', 'Andar': t.get('andar')} for t in b.get('lista_tarefas') or []])
    st.caption('Pronta para consolidação = todas as tarefas do batch concluídas e todos os totes no FLW (Current Location da oLPN do tote em FLW*). '
               'Em consolidação = apareceu a tarefa PACK* do tote. Batches EXMONO/EXMULT ficam de fora.')


def pagina():
    st.title('Consolidação')
    c1, c2 = st.columns([3, 2])
    filtro = c1.segmented_control('Situação', ['Todos'] + [v[0] for v in SIT.values()], default='Todos', key='cons_sit') or 'Todos'
    q = c2.text_input('Batch, FLW, pick cart ou tote', key='cons_busca').strip().upper()
    conteudo(filtro, q)
