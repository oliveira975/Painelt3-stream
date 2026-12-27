# -*- coding: utf-8 -*-
"""Batchs: um card por resource batch com os totes, as WRPICK por andar (Regular/PP) e, quando o carrinho
já foi montado (PICK*), o pick cart, o current user e o andar. Fotos resource_batch e pick_cart."""
import streamlit as st

from painel import calculos as C
from painel.batchs import CURTO, coleta_do_pick_cart, filtrar, montar_batches, para_montar_por_andar, parada as _parada
from painel.servicos import ciclos

from . import comum


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(andar, situacao, termo):
    rb = comum.foto('resource_batch')
    if comum.aguardando(rb):
        return
    ciclos.registrar_wr_novas({**rb, 'atualizado_em': comum.foto_quando('resource_batch')})
    todos = montar_batches(rb, coleta_do_pick_cart(comum.foto('pick_cart')))
    ciclo = ciclos.wr_ciclo()

    def parada(w):
        return _parada(w, ciclo)

    lista = filtrar(todos, andar, situacao, termo)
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
                    linhas = {an: f'Regular {nb} · PP {np_}' for an, (nb, np_) in para_montar_por_andar(wrs).items()}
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
