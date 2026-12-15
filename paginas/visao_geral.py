# -*- coding: utf-8 -*-
"""Visão geral: produção por divisão, disponível para bipar × falta para a meta, prioridades, carrinhos e sem tela."""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local

from . import comum

JANELA_PICKERS_MIN = 15
REF_ANDAR_ECOM = {'MT': 70, 'M1': 70, 'M2': 140, 'M3': 140}   # pç/picker/h para prever a limpeza da tela
CORES_DISP = {'Para montar': '#6250d6', 'Alpar': '#16967a', 'Em progresso': '#e87ba4', 'Carrinhos montados': '#2b8cc4', 'Held': '#98a2b3'}


def grafico_hora(horas, valores, metas, cor):
    df = pd.DataFrame({'hora': [h + 'h' for h in horas], 'peças': [v or 0 for v in valores],
                       'meta': [m for m in metas] if metas else [None] * len(horas)})
    base = alt.Chart(df).encode(x=alt.X('hora:N', sort=None, title=None))
    barras = base.mark_bar(color=cor, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        y=alt.Y('peças:Q', title=None), tooltip=['hora', alt.Tooltip('peças:Q', format=',.0f'), alt.Tooltip('meta:Q', format=',.0f')])
    camadas = [barras]
    if metas and any(m for m in metas):
        camadas.append(base.mark_line(color='#667085', strokeDash=[4, 3], point=True).encode(y='meta:Q'))
    return alt.layer(*camadas).properties(height=150)


def previsao_limpa(falta, por_hora_base):
    if not por_hora_base or por_hora_base <= 0 or falta <= 0:
        return None
    t, resta = agora_local(), falta
    for _ in range(12):
        if t.hour == 6:
            return None
        por_hora = por_hora_base * (0.5 if t.hour == 0 else 1)
        min_resta = 60 - t.minute
        if por_hora * min_resta / 60 >= resta:
            return t + timedelta(hours=resta / por_hora)
        resta -= por_hora * min_resta / 60
        t = (t + timedelta(minutes=min_resta)).replace(second=0, microsecond=0)
    return None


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

    agora_h = C.hora_agora()
    frac = C.fracao_do_turno(esc)
    resumo = []
    for d in C.DIVS:
        por_hora = [C.num((producao.get(d) or {}).get(h)) for h in horas]
        feito = sum(por_hora)
        meta = C.num((est.get('meta') or {}).get(d))
        aj = C.meta_ajustada(dict(zip(horas, por_hora)), meta, peso, agora_h) if meta else {}
        resumo.append({'d': d, 'nome': C.NOME[d], 'por_hora': por_hora, 'feito': feito, 'meta': meta,
                       'pct': feito / meta if meta else None, 'no_ritmo': feito >= meta * frac if meta else None,
                       'meta_hora': [round(aj[h]) if h in aj else None for h in horas]})

    st.subheader(f'Resumo do turno · {esc} · {est.get("turno") or "—"}')
    st.caption('Produção: ' + ('QUERY_HOURLY do Dashboard Produção' if fonte == 'dashboard' else 'soma dos operadores (Activity Tracking)'))
    cols = st.columns(3)
    x = f.get('extras_ecom') if (f.get('extras_ecom') or {}).get('data_turno') == est.get('turno') else None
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
        st.caption('Peças para montar + o que falta terminar nos pick carts (em progresso) + peças em carrinhos montados + Held, '
                   'contra o que falta bipar para bater a meta. BY ORDER e Persona em barras próprias.')
        meta_by = C.num((est.get('metaExtra') or {}).get('BYORDER'))
        tem = bool(f['tarefas']) or bool(f.get('em_progresso'))
        if not tem:
            st.info('⏳ Aguardando o coletor (banco).')
        else:
            linhas = C.disponivel(resumo, f, meta_by)
            longo = [{'divisão': l['nome'], 'parte': k, 'peças': l[k]} for l in linhas for k in CORES_DISP if l[k] > 0]
            if longo:
                df = pd.DataFrame(longo)
                ordem = [l['nome'] for l in linhas]
                barras = alt.Chart(df).mark_bar().encode(
                    y=alt.Y('divisão:N', sort=ordem, title=None), x=alt.X('sum(peças):Q', title='peças'),
                    color=alt.Color('parte:N', scale=alt.Scale(domain=list(CORES_DISP), range=list(CORES_DISP.values())),
                                    legend=alt.Legend(orient='bottom', title=None)),
                    order=alt.Order('parte_ordem:Q'), tooltip=['divisão', 'parte', alt.Tooltip('peças:Q', format=',.0f')],
                ).transform_calculate(parte_ordem=f'indexof({list(CORES_DISP)}, datum.parte)')
                faltas = pd.DataFrame([{'divisão': l['nome'], 'falta': l['falta']} for l in linhas if l['falta'] is not None])
                camadas = [barras]
                if len(faltas):
                    camadas.append(alt.Chart(faltas).mark_tick(color='#c0362c', thickness=3, size=26).encode(
                        y=alt.Y('divisão:N', sort=ordem), x='falta:Q', tooltip=[alt.Tooltip('falta:Q', title='falta para a meta', format=',.0f')]))
                st.altair_chart(alt.layer(*camadas).properties(height=48 * len(linhas) + 40), width='stretch')
            for l in linhas:
                txt = f'**{l["nome"]}**: {C.fmt(l["disp"])} disponíveis'
                if l['falta'] is not None:
                    saldo = l['saldo']
                    txt += f' · falta {C.fmt(l["falta"])} pra meta · ' + (f':green[sobra {C.fmt(saldo)}]' if saldo >= 0 else f':red[faltam {C.fmt(-saldo)} de tela]')
                elif not l['extra']:
                    txt += ' · sem meta'
                st.markdown(txt)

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
            pickers = pickers_ecom(est.get('ultimoBip') or {})
            rows = C.carrinhos_ecom(f['tarefas'])
            for a in C.ANDARES:
                if pickers.get(a) and not any(r['andar'] == a for r in rows):
                    rows.append({'andar': a, 'amarelo': 0, 'azul': 0, 'carrinhos': 0})
            rows.sort(key=lambda r: C.ANDARES.index(r['andar']))
            if not rows:
                st.caption('Sem tarefas de E-commerce para montar agora.')
            else:
                pecas = pecas_ecom(f)
                tab = []
                for r in rows:
                    tab.append({'Andar': r['andar'], 'Carrinhos': int(r['carrinhos']), 'Totes amarelos': int(r['amarelo']),
                                'Totes azuis': int(r['azul']), 'Pickers Ecom (15 min)': pickers.get(r['andar'], 0),
                                'Para limpar': tempo_ecom(r['andar'], pecas, pickers)})
                comum.tabela(tab)

    # ---------------- Sem tela
    hora_atual = agora_h if agora_h in horas else None
    perdas = [{**C.sem_tela(d, est.get('laborHora') or {}, est.get('meiaHora') or {}, producao.get(d) or {}, horas, hora_atual),
               'nome': C.NOME[d]} for d in C.DIVS]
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


def pickers_ecom(ultimo_bip):
    """Pickers do Ecom em cada andar: último bip (de qualquer divisão) no Ecom daquele andar nos últimos 15 min."""
    ult = {}
    for div, ops in (ultimo_bip or {}).items():
        for op, x in (ops or {}).items():
            t = C.ler_data((x or {}).get('ultimo'))
            if t and (op not in ult or t > ult[op][2]):
                ult[op] = (div, (x or {}).get('andar') or '', t)
    agora = agora_local()
    out = {}
    for div, andar, t in ult.values():
        if div == 'ECOM' and andar and (agora - t).total_seconds() <= JANELA_PICKERS_MIN * 60:
            out[andar] = out.get(andar, 0) + 1
    return out


def pecas_ecom(f):
    tarefas = f['tarefas']
    out = {a: {'montar': sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('pecas')) for t in ('B2C', 'PP')), 'progresso': 0} for a in C.ANDARES}
    b2c = ((f.get('em_progresso') or {}).get('lados') or {}).get('B2C')
    if b2c:
        for a, v in (b2c.get('andares') or {}).items():
            if a in out:
                out[a]['progresso'] += C.num((v or {}).get('faltam'))
        import re
        for t in b2c.get('lista') or []:
            if not re.search(r'byorder|_per(_m)?$', t.get('transacao') or '', re.I):
                continue
            ands = [a for a in (t.get('andares') or []) if a in out]
            for a in ands:
                out[a]['progresso'] -= C.num(t.get('faltam')) / len(ands)
    for a in out:
        out[a]['progresso'] = max(0, round(out[a]['progresso']))
        out[a]['total'] = out[a]['montar'] + out[a]['progresso']
    return out


def tempo_ecom(andar, pecas, pickers):
    p = pecas.get(andar) or {'total': 0}
    n = pickers.get(andar, 0)
    if not p['total']:
        return 'nada na tela'
    if not n:
        return 'sem picker'
    fim = previsao_limpa(p['total'], n * REF_ANDAR_ECOM.get(andar, 120))
    if not fim:
        return 'não limpa até 06h'
    m = max(1, round((fim - agora_local()).total_seconds() / 60))
    return f'≈ {C.duracao(m / 60)} ({fim.strftime("%H:%M")})'


def pagina():
    st.title('Visão geral')
    conteudo()
