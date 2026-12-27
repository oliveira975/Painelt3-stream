# -*- coding: utf-8 -*-
"""O que todas as páginas usam: turno escolhido, estado do turno, fotos do coletor, status e formatação."""
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import config, intervalo, servico
from painel.manhattan.consultas import agora_local
from painel.turno import ESCALAS, escala_do_relogio, rotulo_horario

ATUALIZA_S = 30   # as páginas se redesenham sozinhas
FOTOS = ['em_progresso', 'container_size', 'para_montar_held', 'extras_ecom', 'para_montar_byorder', 'para_montar_persona',
         'para_montar_alpar', 'para_montar', 'ecom_ready', 'pick_cart', 'resource_batch', 'consolidacao', 'b2b_assigned',
         'totes_batch', 'fonte_producao', 't1_fonte_producao', 't2_fonte_producao', 'marshall_fonte_producao']
OPCOES_ESCALA = ['Automático', 'T1', 'T2', 'T3', 'MARSHALL']


def escala():
    """Turno que a tela mostra: o escolhido na barra lateral, ou o do relógio (troca às 06h08, 15h08, 22h08)."""
    e = st.session_state.get('escala', 'Automático')
    return escala_do_relogio() if e == 'Automático' else e


@st.cache_data(ttl=15, show_spinner=False)
def _turno(esc, data_turno=None):
    return servico.turno(esc, data_turno)


@st.cache_data(ttl=15, show_spinner=False)
def _foto(chave):
    return servico.painel(chave)


@st.cache_resource
def css_responsivo():
    from pathlib import Path
    return (Path(__file__).resolve().parent.parent / 'static' / 'responsivo.css').read_text(encoding='utf-8')


def estado(data_turno=None):
    return _turno(escala(), data_turno)


def foto(chave):
    return (_foto(chave) or {}).get('dados')


def foto_quando(chave):
    return (_foto(chave) or {}).get('atualizado_em')


def fotos():
    """As fotos do coletor + o que as contas da Visão geral/Análise precisam junto."""
    f = {k: foto(k) for k in FOTOS}
    esc = escala()
    f['fonte_producao'] = f.get('fonte_producao' if esc == 'T3' else ESCALAS[esc]['pre'] + 'fonte_producao')
    f['multi_b2b'] = [m for m in ((f.get('para_montar') or {}).get('multinivel') or []) if m.get('tipo') == 'B2B']
    return f


def limpar_cache():
    _turno.clear()
    _foto.clear()


def horas():
    return ESCALAS[escala()]['horas']


def peso():
    pcts = servico.meta_horas(escala()).get('pcts')
    return C.pesos(escala(), pcts)


def coletor_info():
    col = servico.status_coletor()
    quando = C.ler_data(col.get('ultimo_ciclo'))
    erros = list((col.get('erros') or {}).keys())
    if not quando:
        return False, 'Ainda não leu o banco', ''
    minutos = (agora_local() - quando).total_seconds() / 60
    hora = quando.strftime('%H:%M')
    if minutos >= 2 * intervalo.minutos() + 1:
        return False, f'Parado desde {hora}', f'O coletor do banco está parado há {int(minutos)} min (última leitura às {hora}): as telas param de atualizar.'
    if erros:
        detalhes = '; '.join(f'{k}: {v}' for k, v in (col.get('erros') or {}).items())
        return False, f'Leu às {hora} com erro em: {", ".join(erros)}', f'O coletor leu o banco às {hora}, mas deu erro em: {detalhes}'
    return True, f'Leu o banco às {hora} ({col.get("duracao_s") or "—"} s)', ''


def barra_lateral():
    with st.sidebar:
        st.selectbox('Turno', OPCOES_ESCALA, key='escala', format_func=lambda t: ESCALAS[t]['nome'] if t in ESCALAS else t,
                     help='Automático troca sozinho às 06h08, 15h08 e 22h08 (T1 06h–15h, T2 15h–22h, T3 21:36–06h). '
                          'Marshall (19h–06h) só escolhendo aqui. Quem coletou primeiro antes das 19h é T2, das 19h às 21:35 '
                          'Marshall, a partir das 21:36 T3; o Marshall conta no T2 até 21:59 e no T3 a partir das 22h.')
        esc = escala()
        e = ESCALAS[esc]
        st.caption(f'**{e["nome"]}** · {rotulo_horario(esc)} · {agora_local().strftime("%d/%m %H:%M")}')
        if config.DEMO:
            st.warning('Modo DEMO: dados de exemplo, sem o banco.')
        ok, texto, _ = coletor_info()
        (st.success if ok else st.error)(f'Coletor: {texto}', icon='🔄' if ok else '⚠️')
        st.selectbox('Atualização', intervalo.OPCOES_MIN, index=intervalo.OPCOES_MIN.index(intervalo.minutos()),
                     format_func=lambda m: f'{m} min', key='intervalo_min', on_change=_salvar_intervalo,
                     help='De quanto em quanto tempo o coletor lê o Manhattan. Vale para todos que usam o painel. '
                          'Intervalo maior = menos peso no banco, números menos frescos. A tela se redesenha a cada 30 s '
                          'com o que o coletor já leu.')
        if st.button('Ler o banco agora', width='stretch',
                     help='Lê o Manhattan agora, sem esperar a próxima leitura, e já mostra os números novos.'):
            with st.spinner('Lendo o banco…'):
                erros = servico.ler_banco_agora()
            limpar_cache()
            st.session_state['_lido_agora'] = erros
            st.rerun()
        st.caption('Tema claro/escuro: menu ⋮ (canto superior direito) › Settings › Theme.')
        if '_lido_agora' in st.session_state:
            erros = st.session_state.pop('_lido_agora')
            if erros:
                st.toast('Leitura com erro: ' + '; '.join(f'{k}: {v}' for k, v in erros.items())[:300], icon='⚠️')
            else:
                st.toast('Banco lido agora.', icon='✅')


def _salvar_intervalo():
    intervalo.salvar(st.session_state['intervalo_min'])
    st.toast(f'O coletor vai ler o banco a cada {intervalo.minutos()} min.', icon='🔄')


def cada_txt():
    """'atualiza a cada N min' das legendas."""
    return f'atualiza a cada {intervalo.minutos()} min'


def aviso_coletor():
    ok, _, aviso = coletor_info()
    if aviso:
        st.warning(aviso, icon='⚠️')


def titulo(texto, sub=''):
    st.subheader(texto)
    if sub:
        st.caption(sub)


def tabela(linhas, colunas=None, altura=None, **kw):
    """Tabela simples (lista de dicts ou DataFrame) com a largura da tela."""
    df = linhas if isinstance(linhas, pd.DataFrame) else pd.DataFrame(linhas)
    if colunas:
        df = df[[c for c in colunas if c in df.columns]]
    if df.empty:
        st.caption('Nada para mostrar.')
        return
    if altura:
        kw['height'] = altura
    st.dataframe(df, width='stretch', hide_index=True, **kw)


def baixar_csv(df, nome, rotulo='Exportar CSV (Excel)'):
    if df is None or len(df) == 0:
        return
    dados = df.to_csv(index=False, sep=';').encode('utf-8-sig')
    st.download_button(rotulo, dados, file_name=f'{nome}_{agora_local().strftime("%Y-%m-%d_%H-%M")}.csv', mime='text/csv')


def quando_txt(iso):
    h = C.hhmm(iso)
    return f'atualizado às {h}' if h else 'aguardando o coletor'


def aguardando(dados, nome='o coletor'):
    """True (e mostra o aviso) quando a foto ainda não existe."""
    if dados is None:
        st.info(f'⏳ Aguardando {nome} (banco). A primeira leitura leva até 1 minuto.')
        return True
    return False
