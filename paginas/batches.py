# -*- coding: utf-8 -*-
"""Batchs: um card por resource batch com os totes, as WRPICK por andar (Regular/PP) e, quando o carrinho
já foi montado (PICK*), o pick cart, o current user e o andar. Fotos resource_batch e pick_cart."""
import streamlit as st

from painel import calculos as C
from painel.servicos import ciclos

from . import comum

CURTO = {'Ready For Assignment': 'Ready', 'Assigned': 'Assigned', 'In Progress': 'In Progress'}


def coleta_do_pick_cart(pc):
    m = {}
    for t in (pc or {}).get('lista') or []:
        por = {}
        for c in t.get('totes') or []:
            por[c.get('tote')] = c
            if c.get('olpn'):
                por[c['olpn']] = c
        m[t.get('tarefa')] = por
    return m


def montar_batches(dados, coleta):
    m = {}
    for a in (dados or {}).get('andares') or []:
        for t in a.get('lista') or []:
            lista = dict.fromkeys(list(t.get('batches') or []) + list((t.get('batch_tempo') or {}).keys()) + list((t.get('tote_batch') or {}).values()))
            for b in lista:
                if not b:
                    continue
                tid = str(t.get('tarefa') or '')
                x = m.setdefault(b, {'batch': b, 'desde': None, 'andares': set(), 'wr': [], 'picks': [], 'outras': [], 'totes': [], 'outros': [], 'depois': 0})
                desde = ((t.get('batch_tempo') or {}).get(b) or {}).get('desde')
                if desde and (not x['desde'] or desde < x['desde']):
                    x['desde'] = desde
                if a.get('andar'):
                    x['andares'].add(a['andar'])
                depois = ciclos.liberada_depois(tid, b)
                if depois:
                    x['depois'] += 1
                item = {'tarefa': tid, 'status': t.get('status') or '', 'usuario': t.get('usuario') or '', 'carrinho': t.get('carrinho') or '',
                        'andar': a.get('andar') or '', 'depois': depois, 'tipo': ciclos.tipo_wr(t.get('transacao'))}
                (x['picks'] if tid.upper().startswith('PICK') else x['wr'] if tid.upper().startswith('WRPICK') else x['outras']).append(item)
                col = coleta.get(tid) or {}

                def batches_do(tote):
                    l = (t.get('tote_batches') or {}).get(tote)
                    if l:
                        return l
                    um = (t.get('tote_batch') or {}).get(tote)
                    return [um] if um else []
                totes = dict.fromkeys(list(t.get('containers') or []) + list((t.get('tote_batch') or {}).keys()) + list((t.get('tote_batches') or {}).keys()))
                for tote in totes:
                    bs = batches_do(tote)
                    # Finalizado: coleta do pick_cart, ou (PICK*) todas as linhas do tote já fecharam (totes_fim)
                    it = {'tote': tote, 'tarefa': tid, 'carrinho': t.get('carrinho') or '', 'slot': (t.get('slots') or {}).get(tote) or '',
                          'coletado': bool((col.get(tote) or {}).get('coletado')) or tote in (t.get('totes_fim') or [])}
                    alvo = x['totes'] if b in bs else x['outros']
                    if not any(z['tote'] == tote for z in alvo):
                        alvo.append(it)
    num = lambda s: int(s) if str(s or '').strip().isdigit() else 999  # noqa: E731
    out = []
    for x in m.values():
        x['andares'] = [a for a in C.ANDARES if a in x['andares']]
        x['totes'].sort(key=lambda c: (num(c['slot']), c['tote']))
        x['montado'] = bool(x['picks'])
        out.append(x)
    out.sort(key=lambda x: (str(x['desde'] or '9'), x['batch']))
    return out


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(andar, situacao, termo):
    rb = comum.foto('resource_batch')
    if comum.aguardando(rb):
        return
    ciclos.registrar_wr_novas({**rb, 'atualizado_em': comum.foto_quando('resource_batch')})
    todos = montar_batches(rb, coleta_do_pick_cart(comum.foto('pick_cart')))
    ciclo = ciclos.wr_ciclo()

    def parada(w):
        r = ciclo.get(w['tarefa'])
        if not r or r.get('status') != 'Ready' or CURTO.get(w['status']) != 'Ready':
            return 0
        return ciclos.parada_em_ready(w['tarefa'])

    def acha(x):
        if not termo:
            return True
        return C.bate(x['batch'], termo) or any(C.bate(c['tote'], termo) for c in x['totes']) or \
            any(C.bate(t['tarefa'], termo) or C.bate(t['carrinho'], termo) or C.bate(t['usuario'], termo) for t in x['wr'] + x['picks'] + x['outras'])

    lista = [x for x in todos if (andar == 'Todos' or andar in x['andares']) and
             (situacao == 'Todos' or (situacao == 'Para montar') != x['montado']) and acha(x)]
    st.caption(f'{len(todos)} batches · {sum(1 for x in todos if not x["montado"])} para montar · {sum(1 for x in todos if x["montado"])} com carrinho · '
               f'banco lido às {C.hhmm(comum.foto_quando("resource_batch")) or "—"} · em ordem de criação do batch, o mais antigo em cima')
    if not lista:
        st.info('Nenhum batch com esse filtro.')
        return
    for i in range(0, len(lista), 2):
        for col, x in zip(st.columns(2), lista[i:i + 2]):
            with col, st.container(border=True):
                idade = C.tempo_desde(x['desde'])
                st.markdown(f'#### `{x["batch"]}`' + (f'  {idade["cor"]} {idade["texto"]}' if idade else ''))
                tags = ' '.join(f'`{a}`' for a in x['andares'])
                tags += ' · ' + (':green[Carrinho montado]' if x['montado'] else ':violet[Para montar]')
                if x['depois']:
                    tags += f' · :orange[⚠ {x["depois"]} tarefa(s) nova(s)]'
                paradas = [w for w in x['wr'] + x['outras'] if parada(w)]
                if paradas:
                    tags += f' · :red[⏸ {len(paradas)} WRPICK parada(s) em Ready]'
                st.markdown(tags)
                for p in x['picks']:
                    st.markdown(f'🛒 **{p["carrinho"] or "—"}** · {p["usuario"] or "—"} · andar {p["andar"] or "—"} · {CURTO.get(p["status"], p["status"])} · `{p["tarefa"]}`')
                wrs = x['wr'] + x['outras']
                if any(w['tipo'] in ('B2C', 'PP') for w in wrs):
                    linhas = {}
                    for an in C.ANDARES:
                        nb = [w['tarefa'] for w in wrs if w['andar'] == an and w['tipo'] == 'B2C']
                        np_ = [w['tarefa'] for w in wrs if w['andar'] == an and w['tipo'] == 'PP']
                        if nb or np_:
                            linhas[an] = f'Regular {len(nb)} · PP {len(np_)}'
                    st.caption('Para montar: ' + ' | '.join(f'**{a}** {v}' for a, v in linhas.items()))
                    with st.expander(f'WRPICK ({len(wrs)})'):
                        comum.tabela([{'Tarefa': w['tarefa'], 'Tipo': w['tipo'] or '—', 'Andar': w['andar'], 'Status': CURTO.get(w['status'], w['status']),
                                       'Nova às': C.hhmm(w['depois']) if w['depois'] else '', 'Parada': f'{parada(w)} min' if parada(w) else ''} for w in wrs])
                # Tote finalizado (nada mais a separar nele) sai da tela; só fica a contagem
                abertos = [c for c in x['totes'] if not c['coletado']]
                fim = len(x['totes']) - len(abertos)
                st.markdown(f'**Totes ({len(abertos)}' + (f' · {fim} finalizados fora da tela' if fim else '') + ')**')
                if abertos:
                    st.markdown(' '.join(f'`{(str(c["slot"]).zfill(2) + " ") if c["slot"] else ""}{c["tote"]}`' for c in abertos))
                else:
                    st.caption('todos os totes já finalizados' if x['totes'] else 'sem tote ainda (aparece quando o carrinho é montado)')


def pagina():
    st.title('Batchs')
    c1, c2 = st.columns(2)
    andar = c1.segmented_control('Andar', ['Todos'] + C.ANDARES, default='Todos', key='bt_andar') or 'Todos'
    sit = c2.segmented_control('Situação', ['Todos', 'Para montar', 'Com carrinho'], default='Todos', key='bt_sit') or 'Todos'
    termo = C.termos(st.text_input('Buscar batch, tote, tarefa ou pick cart (vários: espaço ou vírgula)', key='bt_busca'))
    conteudo(andar, sit, termo)
