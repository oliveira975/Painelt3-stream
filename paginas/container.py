# -*- coding: utf-8 -*-
"""Buscar container: tarefas em aberto de um planned container / tote (consulta o banco na hora)."""
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local

from . import comum

MAX = 20


def pagina():
    st.title('Buscar container')
    st.caption('Planned container / tote · consulta na hora no banco')
    with st.form('busca_container'):
        c1, c2 = st.columns([3, 1])
        txt = c1.text_input('Planned container / tote (vários: espaço ou vírgula)', placeholder='T00006767, T00006768')
        status = c2.selectbox('Status', ['Ready For Assignment', 'Todos'])
        ok = st.form_submit_button('Buscar', type='primary')
    if not ok:
        return
    lista = C.termos(txt)
    if not lista:
        st.warning('Digite pelo menos um container.')
        return
    if len(lista) > MAX:
        st.warning(f'Busquei só os {MAX} primeiros (de {len(lista)}).')
    for c in lista[:MAX]:
        if len(lista) > 1:
            st.subheader(c)
        try:
            with st.spinner(f'consultando {c}…'):
                d = servico.buscar_container(c, todos=status == 'Todos')
        except servico.ErroEntrada as e:
            st.error(str(e))
            continue
        except Exception as e:  # noqa: BLE001
            st.error(f'Erro ao consultar o banco: {e}')
            continue
        st.caption(f'Banco consultado às {agora_local().strftime("%H:%M:%S")}')
        if not d.get('tem_tarefa_pendente'):
            st.success(f'Nenhuma tarefa com esse status no container **{d.get("container", c)}**.')
        else:
            st.warning(f'{len(d["tarefas"])} tarefa(s) no container **{d.get("container", c)}**')
            for t in d['tarefas']:
                with st.container(border=True):
                    st.markdown(f'**`{t["tarefa"]}`** · {t.get("status")} · andar {t.get("andar")} · origem {t.get("origem") or "—"}')
                    comum.tabela([{'Item': i.get('item'), 'Qtd': i.get('quantidade'), 'Origem': i.get('origem') or '—', 'Pedido': i.get('pedido') or '—'}
                                  for i in t.get('itens') or []])
        if d.get('itens_sem_tarefa'):
            st.markdown(f'**{len(d["itens_sem_tarefa"])} item(ns) em aberto sem tarefa** (ainda não viraram tarefa)')
            comum.tabela([{'Tipo': i.get('tipo'), 'Status': i.get('status'), 'Item': i.get('item'), 'Qtd': i.get('quantidade'), 'Pedido': i.get('pedido') or '—'}
                          for i in d['itens_sem_tarefa']])
