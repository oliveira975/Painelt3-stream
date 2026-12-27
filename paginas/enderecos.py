# -*- coding: utf-8 -*-
"""Endereços: busca de endereço no banco. Para cada endereço, o estoque (item, tamanho, Count, To Be Filled,
To Be Picked, iLPN e condições) e o Activity Tracking desde o último reab. Registro de ocorrência de posição."""

import streamlit as st

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local

from . import comum


from painel.enderecos import atividades, estoque, previa, txt  # noqa: F401


@st.dialog('Registrar ocorrência de posição', width='large')
def ocorrencia(endereco):
    st.markdown(f'Endereço **{endereco}**')
    pk = servico.pickers()
    nomes = [p['name'] for p in pk]
    rot = {p['name']: f'{p["name"]} ({p["login"]})' if p.get('login') else p['name'] for p in pk}
    picker = st.selectbox('Picker', nomes, index=None, placeholder='Escolha o picker', format_func=lambda n: rot.get(n, n))
    with st.expander('Cadastrar picker que não está na lista'):
        n1, n2 = st.columns(2)
        nome = n1.text_input('Nome completo')
        login = n2.text_input('Login (opcional)')
        if st.button('Cadastrar'):
            try:
                servico.novo_picker(nome, login)
                st.success('Cadastrado. Escolha na lista acima.')
                st.rerun(scope='fragment')
            except servico.ErroEntrada as e:
                st.error(str(e))
    obs = st.pills('Observação', servico.OBS, selection_mode='multi')
    outros = st.text_input('Descreva (Outros)') if 'Outros' in (obs or []) else ''
    foto = st.file_uploader('Print / foto da posição', type=['png', 'jpg', 'jpeg', 'webp'])
    if st.button('Salvar ocorrência', type='primary'):
        try:
            ext = (foto.name.rsplit('.', 1)[-1].lower() if foto else 'png').replace('jpeg', 'jpg')
            servico.registrar_posicao(picker, endereco, obs or [], outros, foto.getvalue() if foto else None, ext)
            st.success('✔ Ocorrência registrada')
            st.rerun()
        except servico.ErroEntrada as e:
            st.error(str(e))


def pagina():
    st.title('Endereços')
    andar = st.segmented_control('Andar', ['Sem andar'] + C.ANDARES, default=st.session_state.get('end_andar_ult', 'Sem andar'), key='end_andar') or 'Sem andar'
    st.session_state['end_andar_ult'] = andar
    with st.form('busca_end'):
        campo = st.text_input('Endereços separados por espaço ou vírgula (até 20)', key='end_campo')
        ok = st.form_submit_button('Buscar', type='primary')
    andar_v = '' if andar == 'Sem andar' else andar
    lista = previa(campo, andar_v)
    if lista:
        st.caption('Vai buscar: ' + ', '.join(lista))
    if ok and lista:
        try:
            with st.spinner('consultando o banco…'):
                st.session_state['end_resp'] = (servico.buscar_enderecos(' '.join(lista), andar_v), agora_local().strftime('%d/%m/%Y %H:%M'))
        except servico.ErroEntrada as e:
            st.error(str(e))
            return
        except Exception as e:  # noqa: BLE001
            st.error(f'Erro ao consultar o banco: {e}')
            return
    resp, lido = st.session_state.get('end_resp') or (None, '')
    if not resp:
        return
    locais = resp.get('locais') or []
    achou = {str(l.get('DisplayLocation') or '').strip().upper() for l in locais}
    nao = [b for b in resp.get('busca') or [] if str(b).upper() not in achou]
    if not locais:
        st.warning('Nada encontrado.' + (' Escolha o andar ou digite o endereço completo (ex.: M3-101-01-A-1).' if resp.get('faltou_andar') else ''))
        return
    if nao:
        st.caption('Não encontrado: ' + ', '.join(nao))
    for loc in locais:
        nome = loc.get('DisplayLocation')
        with st.container(border=True):
            est = estoque(loc)
            c1, c2 = st.columns([4, 1])
            c1.markdown(f'### `{nome}`  \n{txt(loc.get("LocationTypeId"))} · {len(loc.get("Items") or [])} item(ns) · '
                        f'{C.fmt(sum(C.num(e["Count"]) for e in est))} peças · banco · {lido}')
            if c2.button('⚑ Registrar ocorrência', key=f'oc_{nome}'):
                ocorrencia(nome)
            if est:
                comum.tabela(est)
            else:
                st.caption('Endereço vazio.')
            at = loc.get('Atividades') or {}
            st.markdown(('**Atividades desde o último reab**' if at.get('reab') else '**Últimas atividades**') + ' · Activity Tracking, 30 dias')
            if at.get('erro'):
                st.error(f'Não consegui ler o Activity Tracking: {at["erro"]}')
            elif not at.get('lista'):
                st.caption('Nenhuma atividade nesse endereço nos últimos 30 dias.')
            else:
                if not at.get('reab'):
                    st.caption('Nenhum reab (entrada no endereço) nos últimos 30 dias: estas são só as mais recentes.')
                comum.tabela(atividades(loc))
                if at.get('cortado'):
                    st.caption('Mostrando as 200 mais recentes.')
    with st.expander('Ocorrências registradas'):
        comum.tabela([{**r, 'criado_em': C.dia_hora(C.ler_data(r['criado_em']))} for r in servico.registros_posicao()])
