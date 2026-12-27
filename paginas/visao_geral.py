# -*- coding: utf-8 -*-
"""Visão geral: produção por divisão, disponível para bipar × falta para a meta, prioridades, carrinhos e sem tela."""
import altair as alt
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico
from painel import disponivel_html
from painel import visao as V
from painel.visao import CORES_DISP
from painel.turno import ESCALAS

from . import comum


def grafico_hora(horas, valores, metas, cor):
    df = pd.DataFrame({'hora': [h + 'h' for h in horas], 'peças': [v or 0 for v in valores],
                       'meta': [m for m in metas] if metas else [None] * len(horas)})
    base = alt.Chart(df).encode(x=alt.X('hora:N', sort=None, title=None))
    barras = base.mark_bar(color=cor, cornerRadiusTopLeft=7, cornerRadiusTopRight=7).encode(
        y=alt.Y('peças:Q', title=None), tooltip=['hora', alt.Tooltip('peças:Q', format=',.0f'), alt.Tooltip('meta:Q', format=',.0f')])
    camadas = [barras]
    if metas and any(m for m in metas):
        camadas.append(base.mark_line(color='#667085', strokeDash=[4, 3], point=True).encode(y='meta:Q'))
    return alt.layer(*camadas).properties(height=150)


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo():
    esc = comum.escala()
    est = comum.estado()
    f = comum.fotos()
    f['tarefas'] = est.get('tarefas') or {}
    horas = comum.horas()
    peso = comum.peso()
    producao, fonte = C.producao_do_turno(est, f)
    comum.aviso_coletor()

    resumo = V.resumo(esc, est, producao, horas, peso)

    st.subheader(f'Resumo do turno · {ESCALAS[esc]["nome"]} · {est.get("turno") or "—"}')
    st.caption('Produção: ' + ('QUERY_HOURLY do Dashboard Produção' if fonte == 'dashboard' else 'soma dos operadores (Activity Tracking)'))
    cols = st.columns(3)
    x = V.extras_do_turno(est, f)
    for c, r in zip(cols, resumo):
        with c, st.container(border=True):
            if r['pct'] is None:
                delta, cor_delta = 'sem meta', 'off'
            else:
                delta = f'{C.fmt_pct(r["pct"])} · {"no ritmo" if r["no_ritmo"] else "abaixo do ritmo"}'
                cor_delta = 'normal' if r['no_ritmo'] else 'inverse'
            st.metric(r['nome'], C.fmt(r['feito']), delta, delta_color=cor_delta if r['pct'] is not None else 'off',
                      help=f'Peças no turno · meta {C.fmt(r["meta"]) if r["meta"] else "—"}')
            st.altair_chart(grafico_hora(horas, r['por_hora'], r['meta_hora'] if r['meta'] else None, C.COR[r['d']]),
                            width='stretch')
            if r['d'] == 'ECOM' and x:
                st.caption(f'BULK: **{C.fmt((x.get("bulk") or {}).get("pecas"))}** · BYOrder: **{C.fmt((x.get("byorder") or {}).get("pecas"))}**'
                           + (f' · Persona: **{C.fmt((x.get("persona") or {}).get("pecas"))}**' if x.get('persona') else ''))

    esq, dir_ = st.columns([3, 2])
    with esq, st.container(border=True):
        st.markdown('**Disponível × falta para a meta**')
        st.caption('A barra inteira é o que falta bipar para bater a meta; ela enche com as peças disponíveis (para montar, Alpar, '
                   'o que falta nos pick carts em progresso, carrinhos montados, Held). Passou da linha da meta = dá para bater. '
                   'BY ORDER e Persona em barras próprias.')
        meta_by = C.num((est.get('metaExtra') or {}).get('BYORDER'))
        tem = bool(f['tarefas']) or bool(f.get('em_progresso'))
        if not tem:
            st.info('⏳ Aguardando o coletor (banco).')
        else:
            linhas = C.disponivel(resumo, f, meta_by)
            # barra que enche até a meta, com a frase "dá / não dá para bater a meta" (o mesmo HTML da web)
            st.html(disponivel_html.html(linhas))

    with dir_:
        with st.container(border=True):
            st.markdown('**Meta por divisão**')
            for r in resumo:
                st.progress(min(1.0, r['pct'] or 0), text=f'{r["nome"]}: {C.fmt(r["feito"])} de {C.fmt(r["meta"]) if r["meta"] else "—"} ({C.fmt_pct(r["pct"])})')
            meta_by = C.num((est.get('metaExtra') or {}).get('BYORDER'))
            if meta_by > 0:
                feito_by = C.num(((x or {}).get('byorder') or {}).get('pecas'))
                st.progress(min(1.0, feito_by / meta_by), text=f'BY ORDER (controle): {C.fmt(feito_by)} de {C.fmt(meta_by)} ({C.fmt_pct(feito_by / meta_by)})')
        with st.container(border=True):
            prio = servico.prioridades_resumo()
            ands = [a for a in prio['andares'] if a['total'] > 0]
            hora = C.hhmm(prio.get('verificado_em'))
            st.markdown('**Prioridades por andar**')
            st.caption('Tarefas da lista de prioridades já completadas (canceladas fora da conta)' + (f' · verificado às {hora}' if hora else ''))
            if not ands:
                st.caption('Nenhuma lista de prioridades colada.')
            else:
                tot, fe = sum(a['total'] for a in ands), sum(a['feitas'] for a in ands)
                st.metric('No andar todo', C.fmt_pct(fe / tot if tot else None), f'{fe} de {tot}', delta_color='off')
                for a in ands:
                    st.progress(a['feitas'] / a['total'], text=f'{a["andar"]}: {a["feitas"]} de {a["total"]} · {a["prog"]} em andamento · {a["ready"]} em Ready')
        with st.container(border=True):
            ok, texto, _ = comum.coletor_info()
            st.markdown('**Status**')
            st.markdown(f'{"🟢" if ok else "🔴"} Coletor do banco: {texto}')

    # ---------------- Carrinhos para montar
    with st.container(border=True):
        cs = f.get('container_size')
        hora_cs = C.hhmm((cs or {}).get('atualizado_em'))
        st.markdown('**Carrinhos para montar · por andar**')
        st.caption(f'B2B + ALPAR: caixas das tarefas para montar (Container size{", " + hora_cs if hora_cs else ""}); por carrinho, '
                   'caixa 01 e 1.2 = 6, caixa 02 e 03 = 9, caixa 05 = 12, e a sobra vira mais um carrinho. '
                   'E-commerce: cada tarefa é um tote (Regular = amarelo, PP = azul), 6 por carrinho.')
        b, e = st.columns(2)
        with b:
            st.markdown('*B2B + ALPAR*')
            if cs is None:
                st.caption('⏳ Aguardando o Container size do coletor')
            else:
                rows = C.carrinhos(cs)
                if not rows:
                    st.caption('Sem tarefas B2B/ALPAR para montar agora.')
                for c, r in zip(st.columns(max(1, len(rows))), rows):
                    c.metric(r['andar'], C.fmt(r['carrinhos']))
        with e:
            st.markdown('*E-commerce*')
            rows = V.carrinhos_ecom(est, f)
            if not rows:
                st.caption('Sem tarefas de E-commerce para montar agora.')
            else:
                comum.tabela([{'Andar': r['andar'], 'Carrinhos': r['carrinhos'], 'Totes amarelos': r['amarelo'], 'Totes azuis': r['azul'],
                               'Pickers Ecom (15 min)': r['pickers'], 'Para limpar': r['limpar']} for r in rows])

    # ---------------- Sem tela
    perdas = V.sem_tela(est, producao, horas)
    with st.container(border=True):
        st.markdown('**Sem tela · tempo perdido × peças perdidas**')
        reg = any(p['registrado'] for p in perdas)
        tot_min, tot_p = sum(p['min_sem'] for p in perdas), sum(p['perdidas'] for p in perdas)
        st.caption('Conta do minuto em que as tarefas para montar chegam a zero. Peças perdidas = operadores do bloco de 30 min × '
                   'peças/pessoa/h ÷ 60 × minutos sem tela (detalhe de 15 min na Análise).'
                   + (f' No turno: **{C.duracao(tot_min / 60)}** sem tela, ≈ **{C.fmt(tot_p)}** peças.' if reg else ''))
        if not reg:
            st.caption('Sem registro de tela neste turno ainda.')
        else:
            comum.tabela([{'Divisão': p['nome'], 'Tempo sem tela': C.duracao(p['min_sem'] / 60) if p['min_sem'] else '—',
                           'Peças perdidas (estimado)': C.fmt(p['perdidas']) if p['perdidas'] else '—'} for p in perdas])


def pagina():
    st.title('Visão geral')
    conteudo()
