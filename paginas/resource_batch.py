# -*- coding: utf-8 -*-
"""Resource batch: tarefas Ready, Assigned e In Progress com alguma linha num resource batch. Cards por andar,
avisos do batch mais antigo e uma tabela com uma linha por tarefa e os totes (slot, planned container, batch)."""
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel.servicos import ciclos

from . import comum
from .pick_cart import SLOTS_CARRINHO

STATUS = ['Ready For Assignment', 'Assigned', 'In Progress']
CURTO = {'Ready For Assignment': 'Ready', 'Assigned': 'Assigned', 'In Progress': 'In Progress'}


def ordem_slots(conts, slots):
    usados, certos, extras = set(), [], []
    for c in conts:
        s = str(slots.get(c) or '').strip()
        n = int(s) if s.isdigit() else 0
        if 1 <= n <= 60 and n not in usados:
            usados.add(n)
            certos.append((n, c))
        else:
            extras.append(c)
    certos.sort()
    prox = max([SLOTS_CARRINHO] + [n for n, _ in certos]) + 1
    out = [(f'{n:02d}', c, '') for n, c in certos]
    for c in extras:
        out.append((f'{prox:02d}', c, str(slots.get(c) or '').strip() or 'sem slot'))
        prox += 1
    return out


def mais_antigo(t):
    return min([x.get('desde') for x in (t.get('batch_tempo') or {}).values() if x and x.get('desde')], default=None)


def rotulo(desde):
    i = C.tempo_desde(desde)
    return f'{i["cor"]} {C.dia_hora(i["quando"])} (há {i["texto"]})' if i else '—'


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(andar, status, termo):
    dados = comum.foto('resource_batch')
    if comum.aguardando(dados):
        return
    ciclos.registrar_wr_novas({**dados, 'atualizado_em': comum.foto_quando('resource_batch')})
    pc = comum.foto('pick_cart') or {}
    coleta = {}
    for t in pc.get('lista') or []:
        por = {}
        for c in t.get('totes') or []:
            por[c.get('tote')] = c
            if c.get('olpn'):
                por[c['olpn']] = c
        coleta[t.get('tarefa')] = por
    pos = lambda a: C.ANDARES.index(a) if a in C.ANDARES else 99  # noqa: E731
    andares = sorted(dados.get('andares') or [], key=lambda a: pos(a.get('andar')))
    antigos = [{'andar': a.get('andar'), 't': t, 'desde': mais_antigo(t)} for a in andares for t in a.get('lista') or []]
    antigos = [x for x in antigos if x['desde']]
    por_andar = {}
    for x in antigos:
        if x['andar'] not in por_andar or x['desde'] < por_andar[x['andar']]['desde']:
            por_andar[x['andar']] = x
    st.caption(f'Banco lido às {C.hhmm(comum.foto_quando("resource_batch")) or "—"} · atualiza a cada 1 min')

    if antigos:
        c1, c2, c3 = st.columns(3)
        ordem = sorted(por_andar.values(), key=lambda x: x['desde'])
        with c1, st.container(border=True):
            st.markdown('**Andar com os batches mais antigos**')
            st.markdown(f'### {ordem[0]["andar"]}')
            st.caption(rotulo(ordem[0]['desde']))
            if len(ordem) > 1:
                st.caption('Depois: ' + ' · '.join(f'{k + 2}º **{x["andar"]}** {C.hhmm(x["desde"])}' for k, x in enumerate(ordem[1:])))
        for col, (tit, st_) in zip((c2, c3), (('Carrinho Ready com o batch mais antigo', 'Ready For Assignment'),
                                               ('Carrinho em progresso com o batch mais antigo', 'In Progress'))):
            xs = sorted([x for x in antigos if x['t'].get('status') == st_], key=lambda x: x['desde'])
            with col, st.container(border=True):
                st.markdown(f'**{tit}**')
                if not xs:
                    st.caption(f'Nenhuma tarefa {CURTO[st_]} com batch agora.')
                    continue
                x = xs[0]
                st.caption(rotulo(x['desde']))
                st.markdown(f'Carrinho **{x["t"].get("carrinho") or "sem carrinho"}** · andar **{x["andar"]}** · '
                            f'{x["t"].get("usuario") or "—"}  \n`{x["t"].get("tarefa")}`')

    if andares:
        for col, a in zip(st.columns(len(andares)), andares):
            with col, st.container(border=True):
                st.metric(a.get('andar'), f'{a.get("tarefas", 0)} tarefas', f'{C.fmt(a.get("pecas_batch"))} pç', delta_color='off')
                st.caption(' · '.join(f'{CURTO[s]} **{(a.get("por_status") or {}).get(s, 0)}**' for s in STATUS))
                x = por_andar.get(a.get('andar'))
                if x:
                    st.caption(f'mais antigo {C.hhmm(x["desde"])}' + (f' · {x["t"].get("carrinho")}' if x['t'].get('carrinho') else ''))
    else:
        st.info('Nenhuma tarefa com resource batch em aberto.')
        return

    linhas = []
    for a in andares:
        if andar != 'Todos' and a.get('andar') != andar:
            continue
        for t in a.get('lista') or []:
            if status != 'Todos' and t.get('status') != status:
                continue
            col = coleta.get(t.get('tarefa')) or {}
            if termo and not (C.bate(t.get('carrinho'), termo) or C.bate(t.get('tarefa'), termo) or any(C.bate(b, termo) for b in (t.get('batch_tempo') or {})) or
                              any(C.bate(c, termo) or C.bate((col.get(c) or {}).get('olpn'), termo) for c in t.get('containers') or [])):
                continue
            bt = t.get('batch_tempo') or {}
            ids = sorted(set(bt) | {b for b in (t.get('tote_batch') or {}).values() if b}, key=lambda b: (str((bt.get(b) or {}).get('desde') or '9'), b))
            novas = [f'{b} {C.hhmm(ciclos.liberada_depois(t.get("tarefa"), b))}' for b in ids if ciclos.liberada_depois(t.get('tarefa'), b)]
            totes = []
            for slot, c, manh in ordem_slots(t.get('containers') or [], t.get('slots') or {}):
                b = (t.get('tote_batch') or {}).get(c)
                cc = col.get(c) or {}
                desde = (bt.get(b) or {}).get('desde') if b else mais_antigo(t)
                outros = [x for x in cc.get('andares') or [] if x != a.get('andar')] if cc and not cc.get('coletado') else []
                totes.append(f'{slot}{"*" if manh else ""} {c}' + (' ✓' if cc.get('coletado') else '') + (f' [{b} {C.hhmm(desde)}]' if b else '')
                             + (f' (+{"/".join(outros)})' if outros else ''))
            linhas.append({'Andar': a.get('andar'), 'Tarefa': t.get('tarefa'), 'Status': CURTO.get(t.get('status'), t.get('status')),
                           'Current user': t.get('usuario') or '—', 'Pick cart': t.get('carrinho') or '—',
                           'Batches': ', '.join(f'{b} ({C.hhmm((bt.get(b) or {}).get("desde")) or "—"})' for b in ids),
                           'Nova no batch': ', '.join(novas), 'Slot · tote [batch criado]': '  |  '.join(totes), 'Totes': len(totes)})
    df = pd.DataFrame(linhas)
    st.markdown(f'**{len(df)} tarefa(s) · {int(df["Totes"].sum()) if len(df) else 0} totes** · {andar if andar != "Todos" else "todos os andares"} · '
                f'{status if status != "Todos" else "todos os status"}')
    if df.empty:
        st.caption('Nenhuma tarefa com esse filtro.')
        return
    if not df['Nova no batch'].any():
        df = df.drop(columns=['Nova no batch'])
    comum.tabela(df, column_config={'Slot · tote [batch criado]': st.column_config.TextColumn(width='large')})
    comum.baixar_csv(df, 'resource_batch')
    st.caption('Slot com * = repetido ou fora do carrinho no banco · ✓ = já coletado · (+M2) = o tote ainda tem coleta em outro andar.')


def pagina():
    st.title('Resource batch')
    c1, c2 = st.columns(2)
    andar = c1.segmented_control('Andar', ['Todos'] + C.ANDARES, default='Todos', key='rb_andar') or 'Todos'
    status = c2.segmented_control('Status', ['Todos'] + STATUS, default='Todos', key='rb_status', format_func=lambda s: CURTO.get(s, s)) or 'Todos'
    termo = C.termos(st.text_input('Buscar pick cart, tote, cross reference ou batch (vários: espaço ou vírgula)', key='rb_busca'))
    conteudo(andar, status, termo)
