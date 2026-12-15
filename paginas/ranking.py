# -*- coding: utf-8 -*-
"""Ranking Top 10: o cartaz (static/cartaz.html) com a produção do turno e o Top 10 de cada divisão.
Operadores ocultos (ex.: líder que bipou para ajudar) saem do cartaz."""
import json
from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from painel import calculos as C
from painel import servico

from . import comum

CARTAZ = Path(__file__).resolve().parent.parent / 'static' / 'cartaz.html'


@st.cache_data(show_spinner=False)
def _modelo():
    return CARTAZ.read_text(encoding='utf-8')


def html_cartaz(producao, top10, horas):
    h = _modelo()
    h = h.replace('const HORAS = ["22", "23", "00", "01", "02", "03", "04", "05"];', f'const HORAS = {json.dumps(horas)};')
    dados = json.dumps({'producao': producao, 'top10': top10}, ensure_ascii=False)
    return h.replace('parent.postMessage({ cartazPronto: true }, "*");', f'render({dados});')


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo():
    est = comum.estado()
    f = comum.fotos()
    horas = comum.horas()
    producao, _ = C.producao_do_turno(est, f)
    ocultos = {(o['divisao'], o['operador']) for o in est.get('ocultos') or []}
    # o Top 10 visível: os ocultos saem e o próximo sobe (pede 10 + ocultos e corta)
    todos = {d: sorted([{'user': u, 'total': sum(C.num(v.get(h)) for h in horas)} for u, v in ((est.get('manhattanHora') or {}).get(d) or {}).items()],
                       key=lambda x: -x['total']) for d in C.DIVS}
    visiveis = {d: [x for x in todos[d] if x['total'] > 0 and (d, x['user']) not in ocultos][:10] for d in C.DIVS}
    components.html(html_cartaz(producao, visiveis, horas), height=1000, scrolling=True)


def pagina():
    st.title('Ranking Top 10')
    conteudo()
    est = comum.estado()
    ocultos = {(o['divisao'], o['operador']) for o in est.get('ocultos') or []}
    with st.expander('Ocultar operadores do cartaz'):
        st.caption('Quem estiver marcado sai do Top 10 do cartaz (o próximo sobe). Vale até ser desmarcado.')
        escolha = []
        for d in C.DIVS:
            ops = sorted(((est.get('manhattanHora') or {}).get(d) or {}).keys() | {o for dd, o in ocultos if dd == d})
            sel = st.multiselect(C.NOME[d], ops, default=sorted(o for dd, o in ocultos if dd == d), key=f'oc_{d}')
            escolha += [(d, o) for o in sel]
        if st.button('Salvar ocultos', type='primary'):
            servico.salvar_ocultos(escolha)
            comum.limpar_cache()
            st.rerun()
