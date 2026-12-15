# -*- coding: utf-8 -*-
"""Rastreio de tote: (1) totes T* das tarefas com resource batch, acompanhados pelo coletor até o putwall
(foto totes_batch); (2) tote avulso: busca no Activity Tracking e nas OBPW* (target FLW*) se chegou no putwall."""
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local

from . import comum

ESTADOS = {'a_caminho': '🚚 A caminho', 'em_separacao': '⏳ Em separação', 'aguardando': 'Aguardando', 'putwall': '✅ No putwall', 'sem_pick': '⚠ Saiu sem pick'}
ROT_AVULSO = {'putwall': '✅ No putwall', 'a_caminho': '🚚 A caminho', 'sem_registro': 'Sem registro'}
FASE = {'MakePickCart': 'carrinho montado', 'Pick': 'em separação'}


def quando(iso):
    d = C.ler_data(iso)
    if not d:
        return '—'
    return d.strftime('%H:%M') if d.date() == agora_local().date() else d.strftime('%d/%m %H:%M')


def ha(iso):
    d = C.ler_data(iso)
    if not d:
        return ''
    m = round((agora_local() - d).total_seconds() / 60)
    return 'agora' if m < 1 else (f'há {m} min' if m < 60 else f'há {m // 60}h{m % 60:02d}')


def chave(e):
    return f'{e.get("tote")}|{e.get("tarefa")}'


@st.fragment(run_every=comum.ATUALIZA_S)
def de_batch(filtro, termo):
    tb = comum.foto('totes_batch')
    st.caption(f'Totes T* das tarefas com resource batch, acompanhados pelo coletor até chegar no putwall · lido às '
               f'{C.hhmm(comum.foto_quando("totes_batch")) or "—"} · atualiza a cada 1 min')
    if comum.aguardando(tb):
        return
    if tb.get('erro'):
        st.error(f'⚠ Última leitura do banco: {tb["erro"]}')
    limpos = st.session_state.setdefault('rt_limpos', set())
    todos = [e for e in tb.get('totes') or [] if chave(e) not in limpos]
    conta = {k: sum(1 for e in todos if e.get('estado') == k) for k in ESTADOS}
    cols = st.columns(len(ESTADOS) + 1)
    cols[0].metric('todos', C.fmt(len(todos)))
    for c, (k, rot) in zip(cols[1:], ESTADOS.items()):
        c.metric(rot, C.fmt(conta[k]))
    no_put = [e for e in todos if e.get('estado') == 'putwall']
    b1, b2 = st.columns([1, 3])
    if b1.button(f'Limpar totes no putwall ({len(no_put)})', disabled=not no_put):
        st.session_state['rt_ultima'] = [chave(e) for e in no_put]
        limpos.update(st.session_state['rt_ultima'])
        st.rerun()
    if st.session_state.get('rt_ultima') and b2.button(f'Desfazer ({len(st.session_state["rt_ultima"])})'):
        limpos.difference_update(st.session_state.pop('rt_ultima'))
        st.rerun()
    est = {v: k for k, v in ESTADOS.items()}.get(filtro)
    lista = [e for e in todos if (not est or e.get('estado') == est) and
             (not termo or any(C.bate(v, termo) for v in [e.get('tote'), e.get('tarefa'), e.get('carrinho'), e.get('separador'), e.get('target')] + list(e.get('batches') or [])))]
    if not lista:
        st.caption('Nenhum tote nesse filtro.')
        return
    linhas = []
    for e in lista:
        sit = ESTADOS.get(e.get('estado'), e.get('estado'))
        if e.get('estado') == 'putwall' and e.get('chegada'):
            sit += f' · chegou{" em " + e["local_chegada"] if e.get("local_chegada") else ""} às {quando(e["chegada"])} ({ha(e["chegada"])})'
        elif e.get('estado') == 'a_caminho' and e.get('ultimo_pick'):
            sit += f' · último pick {quando(e["ultimo_pick"])} ({ha(e["ultimo_pick"])})'
        put = (f'{e["target"]} · {e.get("usuario_putwall") or ""} · {e.get("tarefa_putwall") or ""} {quando(e.get("hora_putwall"))}' if e.get('target')
               else ('chegou, sem tarefa OBPW ainda' if e.get('estado') == 'putwall' else '—'))
        linhas.append({'Tote': e.get('tote'), 'Situação': sit, 'Putwall (target · usuário)': put,
                       'Tarefa · andar · carrinho': f'{e.get("tarefa")} · {e.get("andar") or "—"}' + (f' · {e["carrinho"]}' if e.get('carrinho') else '')
                       + f' · {e.get("status_tarefa") if e.get("aberta") else "tarefa fechada"}',
                       'Batch': ', '.join(e.get('batches') or []), 'Separador': e.get('separador') or '—', 'Picks': e.get('picks') or 0})
    st.markdown(f'**{len(lista)} tote(s)** · {filtro if filtro != "Todas" else "todas as situações"}')
    df = pd.DataFrame(linhas)
    comum.tabela(df)
    comum.baixar_csv(df, 'totes_batch')
    if limpos:
        st.caption(f'{len(limpos)} tote(s) limpo(s) da lista (só nesta sessão do navegador).')


def avulso():
    st.subheader('Tote avulso')
    lista = st.session_state.setdefault('rt_lista', [])
    with st.form('rt_add', clear_on_submit=True):
        c1, c2, c3 = st.columns([4, 1, 1])
        campo = c1.text_input('Bipe ou cole os totes (vários: espaço ou vírgula)')
        horas = c2.number_input('Últimas horas', 1, 72, st.session_state.get('rt_horas', 12))
        ok = c3.form_submit_button('Adicionar e rastrear', type='primary')
    st.session_state['rt_horas'] = horas
    if ok:
        for t in reversed(C.termos(campo)):
            if t not in lista and 3 <= len(t) <= 40:
                lista.insert(0, t)
        del lista[100:]
    if not lista:
        st.caption('Nenhum tote na lista.')
        return
    a, b = st.columns([1, 5])
    rastrear = ok or a.button('Rastrear de novo')
    if b.button('Limpar a lista'):
        lista.clear()
        st.session_state.pop('rt_res', None)
        st.rerun()
    if rastrear:
        try:
            with st.spinner('consultando o banco…'):
                r = servico.buscar_totes(' '.join(lista), horas)
            st.session_state['rt_res'] = ({d['tote']: d for d in (r or {}).get('totes') or []}, agora_local().strftime('%H:%M:%S'))
        except servico.ErroEntrada as e:
            st.error(str(e))
        except Exception as e:  # noqa: BLE001
            st.error(f'Erro ao consultar o banco: {e}')
    res, lido = st.session_state.get('rt_res') or ({}, '')
    if lido:
        st.caption(f'Banco consultado às {lido} · últimas {horas} h')
    ordem = {'a_caminho': 0, 'sem_registro': 1, 'putwall': 2}
    linhas = []
    for i, t in sorted(enumerate(lista), key=lambda x: (ordem.get((res.get(x[1]) or {}).get('status'), 1), x[0])):
        d = res.get(t)
        st_ = ROT_AVULSO.get((d or {}).get('status'), (d or {}).get('status') or '—')
        if d and d.get('status') == 'putwall' and d.get('chegada'):
            st_ += f' · {"em " + d["local_chegada"] + " " if d.get("local_chegada") else ""}às {quando(d["chegada"])} ({ha(d["chegada"])})'
        elif d and d.get('status') == 'a_caminho' and FASE.get((d.get('ultimo') or {}).get('tipo')):
            st_ += ' · ' + FASE[d['ultimo']['tipo']]
        u = (d or {}).get('ultimo') or {}
        p = (d or {}).get('putwall') or {}
        linhas.append({'Tote': t, 'Status': st_, 'Putwall (target · usuário)': f'{p.get("target")} · {p.get("usuario")} · {p.get("tarefa")} {quando(p.get("hora"))}' if p else '—',
                       'Último movimento': (f'{quando(u.get("hora"))} {ha(u.get("hora"))} · {u.get("usuario") or ""} · '
                                            + ' · '.join(x for x in (u.get('tipo'), u.get('transacao')) if x) + (f' → {u["destino"]}' if u.get('destino') else '')) if u else '—',
                       'Registros': (d or {}).get('registros', '')})
    comum.tabela(linhas)
    com_hist = [t for t in lista if (res.get(t) or {}).get('historico')]
    if com_hist:
        t = st.selectbox('Histórico do tote', com_hist)
        d = res[t]
        comum.tabela([{'Quando': quando(r.get('hora')), 'Usuário': r.get('usuario'), 'Movimento': ' · '.join(x for x in (r.get('tipo'), r.get('transacao')) if x),
                       'Origem': r.get('origem'), 'Destino': r.get('destino'), 'Tarefa': r.get('tarefa'), 'Qtd': r.get('quantidade')} for r in d['historico']])
        if d.get('registros', 0) > len(d['historico']):
            st.caption(f'mostrando os {len(d["historico"])} mais recentes de {d["registros"]}')


def pagina():
    st.title('Rastreio de tote')
    aba1, aba2 = st.tabs(['Totes de batch → putwall', 'Tote avulso'])
    with aba1:
        c1, c2 = st.columns([3, 2])
        filtro = c1.segmented_control('Situação', ['Todas'] + list(ESTADOS.values()), default='Todas', key='rt_filtro') or 'Todas'
        termo = C.termos(c2.text_input('Buscar tote, tarefa, batch, carrinho… (vários: espaço ou vírgula)', key='rt_busca'))
        de_batch(filtro, termo)
    with aba2:
        avulso()
