# -*- coding: utf-8 -*-
"""Configurar a meta do turno (por divisão + BY ORDER de controle) e a % da meta de cada hora."""
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.turno import ESCALAS, rotulo_horario, turno_da_meta

from . import comum


def pagina():
    esc = comum.escala()
    horas = ESCALAS[esc]['horas']
    st.title('Meta do turno')
    dm = lambda t: f'{t[8:10]}/{t[5:7]}'  # noqa: E731
    na_tela = comum.estado()['turno']      # o turno que o painel está mostrando
    proximo = turno_da_meta(esc)           # fora do horário, é o próximo turno
    alvo = na_tela
    if proximo != na_tela:
        rot = {na_tela: f'{ESCALAS[esc]["nome"]} de {dm(na_tela)} (o que está na tela)',
               proximo: f'{ESCALAS[esc]["nome"]} de {dm(proximo)} (próximo, começa às {rotulo_horario(esc).split("–")[0]})'}
        alvo = st.radio('Meta para qual turno?', [na_tela, proximo], format_func=rot.get, horizontal=True, key='meta_alvo')
    turno, metas = servico.metas_do_turno(esc, alvo)
    st.caption(f'Turno {dm(turno)} · {ESCALAS[esc]["nome"]} ({rotulo_horario(esc)})')
    with st.form(f'meta_{turno}'):
        cols = st.columns(len(C.DIVS) + 1)
        valores = {}
        for col, d in zip(cols, C.DIVS + ['BYORDER']):
            rot = C.NOME.get(d, 'BY ORDER (controle)')
            valores[d] = col.number_input(rot, min_value=0, max_value=1_000_000, step=100, value=metas.get(d), placeholder='—')
        if st.form_submit_button('Salvar meta', type='primary'):
            try:
                servico.salvar_meta(esc, {k: v for k, v in valores.items() if v is not None}, turno)
                comum.limpar_cache()
                st.success(f'✔ Meta salva para o {ESCALAS[esc]["nome"]} de {dm(turno)}')
            except servico.ErroEntrada as e:
                st.error(str(e))

    st.subheader('Meta por hora')
    cfg = servico.meta_horas(esc)
    fixas_salvas = cfg.get('pcts') if cfg.get('pcts') is not None else C.PCTS_PADRAO[esc]
    st.caption(f'Quanto cada hora cobra da meta. 100% = meta do turno ÷ {len(horas)} horas. Deixe em branco para a hora ser automática '
               '(divide por igual o que sobra).' + (f' Última mudança {C.dia_hora(C.ler_data(cfg["atualizado_em"]))}.' if cfg.get('atualizado_em') else ''))
    with st.form('meta_horas'):
        cols = st.columns(len(horas))
        campos = {}
        for col, h in zip(cols, horas):
            v = fixas_salvas.get(h)
            campos[h] = col.number_input(f'{h}h (%)', min_value=0.0, max_value=400.0, step=5.0, value=float(v) if v is not None else None, placeholder='auto')
        a, b = st.columns(2)
        salvar = a.form_submit_button('Salvar % por hora', type='primary')
        padrao = b.form_submit_button('Voltar ao padrão')
    if salvar or padrao:
        try:
            servico.salvar_meta_horas(esc, C.PCTS_PADRAO[esc] if padrao else {h: v for h, v in campos.items() if v is not None})
            comum.limpar_cache()
            st.rerun()
        except servico.ErroEntrada as e:
            st.error(str(e))
    fixas = {h: v for h, v in campos.items() if v is not None}
    efet = C.pcts_efetivas(fixas, horas)
    linhas = [{'Hora': h + 'h', '%': f'{efet[h]:.0f}%' + ('' if h in fixas else ' (auto)'),
               **{C.NOME[d]: C.fmt(metas[d] / len(horas) * efet[h] / 100) for d in C.DIVS if metas.get(d)}} for h in horas]
    comum.tabela(linhas)
