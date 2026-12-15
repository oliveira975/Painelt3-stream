# -*- coding: utf-8 -*-
"""Caixas: cada PS escolhe o andar que está cuidando e diz quantas caixas de cada tamanho tem lá; compara com o
que o Container size pede no andar (B2B + ALPAR). Abaixo de 50% = alerta. Quando o Container size de um tamanho
baixa, a diferença conta como caixas usadas e sai sozinha do que a pessoa tem."""
import streamlit as st

from painel import calculos as C
from painel import servico

from . import comum


def pagina():
    st.title('Caixas')
    cs = comum.foto('container_size')
    tamanhos = list((cs or {}).get('tamanhos') or C.CAIXAS_CARRINHO)
    est = servico.estoque()
    nomes = [e['nome'] for e in est]
    st.caption('Escolha o andar que você está cuidando e coloque quantas caixas de cada tamanho tem lá. Se alguma ficar abaixo de 50% do que o '
               'Container size pede no andar, ela aparece em vermelho. Quando chegar caixa nova, coloque o total e salve.'
               + (f' Container size atualizado às {C.hhmm((cs or {}).get("atualizado_em") or comum.foto_quando("container_size"))}.' if cs else ''))
    if cs is None:
        st.info('⏳ Aguardando o coletor (Container size).')

    with st.container(border=True):
        st.markdown('**Meu andar**')
        c1, c2 = st.columns(2)
        escolha = c1.selectbox('Seu nome', ['(novo)'] + nomes, index=1 if nomes else 0, key='cx_nome_sel')
        nome = c2.text_input('Nome', key='cx_nome_novo').strip() if escolha == '(novo)' else escolha
        meu = next((e for e in est if e['nome'] == nome), None)
        andares = ['Nenhum'] + C.ANDARES
        andar = st.segmented_control('Andar', andares, default=(meu or {}).get('andar') or 'Nenhum', key=f'cx_andar_{nome}') or 'Nenhum'
        valores = {}
        if andar != 'Nenhum':
            pede = C.caixas_do_andar(cs, andar)
            cols = st.columns(len(tamanhos))
            for col, t in zip(cols, tamanhos):
                tem0 = ((meu or {}).get('caixas') or {}).get(t)
                v = col.number_input(f'Caixa {C.nome_caixa(t)}', min_value=0, step=1, value=tem0, placeholder='—', key=f'cx_{nome}_{t}')
                valores[t] = v
                p = pede.get(t, 0)
                usadas = ((meu or {}).get('usadas') or {}).get(t, 0)
                txt = f'pede **{C.fmt(p)}**' + (f' · usadas {C.fmt(usadas)}' if usadas else '')
                if v is not None and p > 0:
                    txt += f'  \n:red[⚠ faltam {C.fmt(max(p - v, 0))}]' if v < p * C.LIMITE_CAIXA else '  \n:green[ok]'
                col.markdown(txt)
        if st.button('Salvar', type='primary', disabled=not nome):
            servico.salvar_estoque(nome, None if andar == 'Nenhum' else andar, {k: v for k, v in valores.items() if v is not None})
            st.toast('Salvo.' if andar != 'Nenhum' else 'Salvo: você não está responsável por nenhum andar.')
            st.rerun()
        if meu and meu.get('informado_em'):
            st.caption(f'Você informou às {C.hhmm(meu["informado_em"])}')

    st.markdown('**Andares dos PS**')
    st.caption('Caixas que cada PS tem (já sem as usadas) × o que o Container size pede no andar. 🔴 = abaixo de 50%.')
    linhas = []
    for e in est:
        if not e.get('andar'):
            continue
        pede = C.caixas_do_andar(cs, e['andar'])
        l = {'PS': e['nome'], 'Andar': e['andar']}
        for t in tamanhos:
            tem, p = (e.get('caixas') or {}).get(t), pede.get(t, 0)
            l['Caixa ' + C.nome_caixa(t)] = '—' if tem is None else f'{"🔴 " if p > 0 and tem < p * C.LIMITE_CAIXA else ""}{C.fmt(tem)} / {C.fmt(p)}'
        l['Informado'] = C.hhmm(e.get('informado_em'))
        linhas.append(l)
    if linhas:
        comum.tabela(linhas)
    else:
        st.caption('Ninguém informou caixas ainda.')
