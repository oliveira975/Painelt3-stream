# -*- coding: utf-8 -*-
"""Análise do turno: projeção, disponível, tarefas para montar, container size, sem tela, hora a hora e Top 10."""
from datetime import timedelta

import altair as alt
import pandas as pd
import streamlit as st

from painel import calculos as C
from painel.manhattan.consultas import agora_local
from painel.turno import ESCALAS

from . import comum

COR_DIV = {'FTW': '#d40511', 'APP/HDW': '#2a78d6', 'ECOM': '#c98500'}


def plural(n, um, varios):
    return f'{C.fmt(n)} {um if n == 1 else varios}'


def bloco_tarefas(titulo, tipos, tarefas, extra_nome=None, extra_foto=None, quando=None):
    """Painel "· tarefas para montar": um card por andar (+ a linha do Alpar/BYOrder com as rotas multinível)."""
    with st.container(border=True):
        st.markdown(f'**{titulo} · tarefas para montar**')
        st.caption('Prontas para atribuir (Ready For Assignment)' + (f' · atualizado {C.hhmm(quando)}' if quando else ''))
        if not quando:
            st.info('⏳ Aguardando o coletor (banco)')
            return
        tot_p = sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('pecas')) for t, _ in tipos for a in C.ANDARES)
        tot_t = sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('tarefas')) for t, _ in tipos for a in C.ANDARES)
        st.markdown(f'**{C.fmt(tot_p)} peças** para montar · {plural(tot_t, "tarefa", "tarefas")}')
        for c, a in zip(st.columns(4), C.ANDARES):
            with c, st.container(border=True):
                ps = [(nome, (tarefas.get(t) or {}).get(a) or {}) for t, nome in tipos]
                p = sum(C.num(x.get('pecas')) for _, x in ps)
                tt = sum(C.num(x.get('tarefas')) for _, x in ps)
                st.markdown(f'**{a}**' + (f' · {plural(tt, "tarefa", "tarefas")}' if p or tt else ''))
                if not p and not tt:
                    st.caption('Nada para montar')
                else:
                    st.markdown(f'### {C.fmt(p)} pç')
                    if len(tipos) > 1:
                        for nome, x in ps:
                            if C.num(x.get('pecas')) or C.num(x.get('tarefas')):
                                st.caption(f'{nome}: {C.fmt(x.get("pecas"))} pç · {plural(C.num(x.get("tarefas")), "tarefa", "tarefas")}')
        if extra_foto:
            cards = C.andares_montar(extra_foto)
            p = sum(c['pecas'] for c in cards)
            t = sum(c['tarefas'] for c in cards)
            if cards:
                st.markdown(f'`{extra_nome}` **{C.fmt(p)} peças** para montar · {plural(t, "tarefa", "tarefas")}'
                            + (f' · lido às {C.hhmm(extra_foto.get("atualizado_em"))}' if extra_foto.get('atualizado_em') else ''))
                for c, card in zip(st.columns(4), cards):
                    with c, st.container(border=True):
                        st.markdown(f'**{card["andar"]}**' + (f' · {plural(card["tarefas"], "tarefa", "tarefas")}' if card['pecas'] else ''))
                        if not card['pecas']:
                            st.caption('Nada para montar')
                            continue
                        st.markdown(f'### {C.fmt(card["pecas"])} pç')
                        for l in card['linhas']:
                            st.caption(f'{l["rota"]}: {C.fmt(l["pecas"])} pç' + (f' · {plural(l["tarefas"], "tarefa", "tarefas")}' if l['tarefas'] else ''))


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo(div_filtro):
    esc = comum.escala()
    est = comum.estado()
    f = comum.fotos()
    f['tarefas'] = est.get('tarefas') or {}
    # As tarefas de BY ORDER (para montar) ficam só na Visão geral: aqui não entram nem no disponível nem no para montar
    sem_by = {**f, 'para_montar_byorder': None}
    horas = comum.horas()
    janta = C.JANTA[esc]
    trabalho = [h for h in horas if h != janta]
    peso = comum.peso()
    producao, _ = C.producao_do_turno(est, f)
    comum.aviso_coletor()
    agora = agora_local()
    agora_h = f'{agora.hour:02d}'
    fechada = lambda h: C.hora_fechada(h, agora_h, horas)  # noqa: E731
    divs = C.DIVS if div_filtro == 'Todas' else [div_filtro]
    metas = {d: C.num((est.get('meta') or {}).get(d)) for d in C.DIVS}

    # ---------------- cards por divisão
    live = {}
    for d in divs:
        hd = {h: C.num((producao.get(d) or {}).get(h)) for h in horas}
        meta = metas[d]
        produzido = sum(hd.values())
        fechadas = [h for h in trabalho if fechada(h)]
        abertas = [h for h in trabalho if not fechada(h)]
        ritmo = sum(hd[h] for h in fechadas) / len(fechadas) if fechadas else None
        proj = None
        if ritmo is not None:
            proj = sum(hd[h] if fechada(h) or h == janta else max(hd[h], ritmo) for h in horas)
        aj = C.meta_ajustada(hd, meta, peso, agora_h)
        base = C.meta_base(meta, peso)
        atual = aj.get(abertas[0]) if abertas else None
        base_atual = base.get(abertas[0]) if abertas else None
        hit = len([h for h in fechadas if hd[h] >= aj.get(h, 0)]) if meta > 0 else None
        ops, slot = C.operadores_agora(est.get('meiaHora') or {}, d, agora)
        live[d] = dict(hd=hd, meta=meta, produzido=produzido, falta=max(meta - produzido, 0), ritmo=ritmo, proj=proj,
                       proj_pct=proj / meta * 100 if meta > 0 and proj is not None else None, aj=aj, atual=atual, base_atual=base_atual,
                       hit=hit, fechadas=len(fechadas), ops=ops, slot=slot)

    x = f.get('extras_ecom') if (f.get('extras_ecom') or {}).get('data_turno') == est.get('turno') else None
    for c, d in zip(st.columns(len(divs)), divs):
        l = live[d]
        with c, st.container(border=True):
            selo = '' if l['proj_pct'] is None else (' · :green[✓ Deve bater a meta]' if l['proj_pct'] >= 100 else ' · :red[✗ Abaixo da meta]')
            st.markdown(f'**{d}**{selo}')
            st.metric('Projeção de fechamento', C.fmt(l['proj']) if l['proj'] is not None else '—',
                      f'{C.fmt(l["proj_pct"])}% da meta ({C.fmt(l["meta"])})' if l['meta'] > 0 and l['proj_pct'] is not None else 'meta não definida',
                      delta_color='off')
            if d == 'ECOM' and x:
                st.caption(f'BULK: **{C.fmt((x.get("bulk") or {}).get("pecas"))}** · BYOrder: **{C.fmt((x.get("byorder") or {}).get("pecas"))}**'
                           + (f' · Persona: **{C.fmt((x.get("persona") or {}).get("pecas"))}**' if x.get('persona') else ''))
            a1, a2 = st.columns(2)
            a1.metric('Produzido', C.fmt(l['produzido']))
            a2.metric('Falta', C.fmt(l['falta']) if l['meta'] > 0 else '—')
            a1.metric('Ritmo/hora', C.fmt(l['ritmo']) if l['ritmo'] is not None else '—')
            delta = None
            if l['atual'] is not None and l['base_atual'] is not None:
                dif = l['atual'] - l['base_atual']
                delta = f'{C.fmt(dif)} da base' if abs(dif) > 0.5 else None
            a2.metric('Meta ajustada/h', C.fmt(l['atual']) if l['atual'] is not None else '—', delta, delta_color='inverse')
            a1.metric('Horas batidas', '—' if l['hit'] is None else f'{l["hit"]}/{l["fechadas"]}')
            a2.metric('Meta/hora', C.fmt(l['meta'] / len(trabalho)) if l['meta'] > 0 else '—')
            st.caption(f'Operadores agora: **{l["ops"] or "—"}**' + (f' (bloco das {l["slot"]})' if l['ops'] else ''))

    # ---------------- disponível
    with st.container(border=True):
        ep = f.get('em_progresso') or {}
        st.markdown('**Disponível · para montar + pick carts**')
        st.caption('Peças prontas para montar + o que falta terminar nas tarefas em andamento (pick carts), por divisão e andar'
                   + (f' · em progresso atualizado {C.hhmm(ep.get("atualizado_em"))}' if ep.get('atualizado_em') else ''))
        if not (est.get('tarefasAtualizado') or ep.get('atualizado_em')):
            st.info('⏳ Aguardando o coletor (banco)')
        else:
            linhas = C.disponivel_linhas(sem_by)
            tab = []
            for r in linhas:
                linha = {'Divisão': r['div'], 'Para montar': C.fmt(r['montar'] + r['alpar']) + (f' (Alpar {C.fmt(r["alpar"])})' if r['alpar'] else ''),
                         'Em progresso': C.fmt(r['progresso']), 'Total': C.fmt(r['total'])}
                for a in C.ANDARES:
                    linha[a] = C.fmt(r['andares'][a]) if a in r['andares'] else '—'
                tab.append(linha)
            tot = {'Divisão': 'Total', 'Para montar': C.fmt(sum(r['montar'] + r['alpar'] for r in linhas)),
                   'Em progresso': C.fmt(sum(r['progresso'] for r in linhas)), 'Total': C.fmt(sum(r['total'] for r in linhas))}
            for a in C.ANDARES:
                tot[a] = C.fmt(sum(r['andares'].get(a, 0) for r in linhas))
            comum.tabela(tab + [tot])

    tarefas_j, alpar_j, _ = C.b2b_multi_no_alpar(f['tarefas'], f.get('para_montar_alpar'), f.get('multi_b2b'))
    bloco_tarefas('B2B', [('B2B', 'B2B')], tarefas_j, 'Alpar', alpar_j, est.get('tarefasAtualizado'))
    bloco_tarefas('E-commerce', [('B2C', 'Regular'), ('PP', 'PP')], tarefas_j, quando=est.get('tarefasAtualizado'))

    # ---------------- container size
    with st.container(border=True):
        cs = f.get('container_size')
        st.markdown('**Container size · caixas para montar**')
        st.caption('oLPNs das tarefas prontas para atribuir, por tamanho de caixa e andar'
                   + (f' · atualizado {C.hhmm((cs or {}).get("atualizado_em"))}' if (cs or {}).get('atualizado_em') else '')
                   + '. Carrinho: caixa 01 e 1.2 = 6, caixa 02 e 03 = 9, caixa 05 = 12 (B2B + ALPAR juntos).')
        if cs is None:
            st.info('⏳ Aguardando o coletor (Container size)')
        else:
            car = C.carrinhos(cs)
            if car:
                for c, r in zip(st.columns(len(car)), car):
                    c.metric(r['andar'], C.fmt(r['carrinhos']), 'carrinhos', delta_color='off')
            tamanhos = list(cs.get('tamanhos') or C.CAIXAS_CARRINHO)
            tipos = list(dict.fromkeys(a.get('tipo') or 'B2B' for a in cs.get('andares') or []))
            algum = False
            for tipo in tipos:
                linhas = []
                for a in C.ANDARES:
                    xs = [z for z in cs.get('andares') or [] if (z.get('tipo') or 'B2B') == tipo and z.get('andar') == a]
                    cel = {t: sum(C.num((z.get('olpns') or {}).get(t)) for z in xs) for t in tamanhos}
                    pecas = sum(C.num((z.get('pecas') or {}).get(t)) for z in xs for t in tamanhos)
                    if sum(cel.values()):
                        linhas.append({'Andar': a, **{'Caixa ' + C.nome_caixa(t): C.fmt(v) if v else '·' for t, v in cel.items()},
                                       'Total': C.fmt(sum(cel.values())), '_t': sum(cel.values()), '_p': pecas})
                if not linhas:
                    continue
                algum = True
                st.markdown(f'*{tipo}* · {C.fmt(sum(l["_t"] for l in linhas))} caixas · {C.fmt(sum(l["_p"] for l in linhas))} peças')
                comum.tabela([{k: v for k, v in l.items() if not k.startswith('_')} for l in linhas])
            if not algum:
                st.caption('Sem caixas B2B/ALPAR para montar agora.')

    # ---------------- sem tela de 15 em 15 min
    with st.container(border=True):
        st.markdown('**Sem tela · de 15 em 15 min**')
        st.caption('Sem tela conta do minuto em que as tarefas para montar chegam a zero. Operadores: quem bipou na divisão em cada bloco de '
                   '30 min. Peças perdidas = operadores do bloco × peças/pessoa/h (Apparel 220, Footwear 160, E-commerce 120) ÷ 60 × minutos sem tela.')
        no_turno = agora_h in horas
        disp_div = {r['div']: r['total'] for r in C.disponivel_linhas(sem_by)}
        tm = C.tarefas_montar(f['tarefas'])
        for c, d in zip(st.columns(len(divs)), divs):
            stl = C.sem_tela(d, est.get('laborHora') or {}, est.get('meiaHora') or {}, producao.get(d) or {}, horas,
                             agora_h if no_turno else None)
            with c, st.container(border=True):
                st.markdown(f'**{d}** · {stl["taxa"]} pç/pessoa/h · sem tela = 0 tarefas')
                if no_turno:
                    disp, pessoas = disp_div.get(d, 0), live[d]['ops'] if d in live else 0
                    ritmo = pessoas * C.TAXA_PADRAO[d]
                    if est.get('tarefasAtualizado') and tm[d] <= 0:
                        st.markdown(f':red[**Sem tela agora**] (nenhuma tarefa de {d} pra montar)')
                    elif ritmo <= 0:
                        st.caption(f'Disponível {C.fmt(disp)} · sem operadores bipando')
                    else:
                        h = disp / ritmo
                        st.markdown(f'Acaba o disponível em **{C.duracao(h)}** (~{(agora + timedelta(hours=h)).strftime("%H:%M")})')
                        st.caption(f'{C.fmt(disp)} peças ÷ ({pessoas} operadores × {stl["taxa"]}) = {C.fmt(ritmo)} pç/h')
                if stl['min_sem']:
                    st.markdown(f':red[Sem tela por **{C.duracao(stl["min_sem"] / 60)}**: ≈ **{C.fmt(stl["perdidas"])}** peças deixadas de bipar]')
                else:
                    st.caption('✔ Não faltou tela no turno' if stl['registrado'] else 'Sem registro da tela neste turno')
                tab = []
                for l in stl['linhas']:
                    tab.append({'Hora': l['hora'] + 'h' + (' ·' if l['aberta'] else ''), 'Op. :00': l['pessoas_a'], 'Op. :30': l['pessoas_b'],
                                'Padrão': C.fmt(l['padrao']), 'Bipado': C.fmt(l['real']), 'Sem tela': f'{l["min_sem"]} min' if l['min_sem'] else '—',
                                'Perdidas': C.fmt(l['perdidas']) if l['perdidas'] else '—'})
                comum.tabela(tab)
                quartos = [q for l in stl['linhas'] for q in l['quartos'] if q['min_sem']]
                if quartos:
                    with st.expander('De 15 em 15 min (só os quartos com tempo sem tela)'):
                        comum.tabela([{'Quarto': q['hora'], 'Operadores': q['operadores'], 'Padrão 15 min': C.fmt(q['padrao']),
                                       'Sem tela': f'{q["min_sem"]} min', 'Perdidas': C.fmt(round(q['perdidas_exatas']))} for q in quartos])

    # ---------------- hora a hora
    with st.container(border=True):
        fixas = {h: v for h, v in (comum.servico.meta_horas(esc).get('pcts') or C.PCTS_PADRAO[esc]).items()}
        st.markdown('**Hora a hora · peças × meta ajustada**')
        st.caption('O que falta (ou sobra) numa hora é redividido entre as horas que restam. ✓ bateu · ✗ não bateu · ● em andamento. '
                   'Horas com % fixa: ' + (', '.join(f'{h}h {v}%' for h, v in fixas.items()) or 'nenhuma') + ' (mude em Configurar › Meta do turno).')
        linhas = []
        for d in divs:
            l = live[d]
            linha = {'Divisão': d}
            for h in horas:
                v, alvo = l['hd'][h], l['aj'].get(h)
                if h == agora_h:
                    marca = '●'
                elif fechada(h):
                    marca = '' if alvo is None else ('✓' if v >= alvo else '✗')
                else:
                    marca = ''
                pct = f' ({round(v / alvo * 100)}%)' if alvo and fechada(h) else ''
                linha[h + 'h'] = f'{marca} {C.fmt(v)}{pct}'.strip() + (f' / {C.fmt(alvo)}' if alvo is not None else '')
            linhas.append(linha)
        comum.tabela(linhas)
        # acumulado em % da meta × ritmo da meta
        idx = horas.index(agora_h) if agora_h in horas else len(horas) - 1
        pontos, ideal = [], 0
        for i, h in enumerate(horas):
            ideal += 100 / len(horas) * peso[h]
            pontos.append({'hora': h + 'h', 'série': 'Ritmo da meta', '%': ideal})
        for d in divs:
            if metas[d] <= 0:
                continue
            acc = 0
            for i, h in enumerate(horas):
                acc += live[d]['hd'][h]
                if i <= idx:
                    pontos.append({'hora': h + 'h', 'série': d, '%': acc / metas[d] * 100})
        if any(p['série'] != 'Ritmo da meta' for p in pontos):
            cores = {**COR_DIV, 'Ritmo da meta': '#98a2b3'}
            dom = [s for s in cores if any(p['série'] == s for p in pontos)]
            st.altair_chart(alt.Chart(pd.DataFrame(pontos)).mark_line(point=True).encode(
                x=alt.X('hora:N', sort=[h + 'h' for h in horas], title=None), y=alt.Y('%:Q', title='% da meta (acumulado)'),
                color=alt.Color('série:N', scale=alt.Scale(domain=dom, range=[cores[s] for s in dom]), legend=alt.Legend(orient='bottom', title=None)),
                strokeDash=alt.condition(alt.datum['série'] == 'Ritmo da meta', alt.value([5, 4]), alt.value([0])),
                tooltip=['série', 'hora', alt.Tooltip('%:Q', format='.0f')]).properties(height=260), width='stretch')
        else:
            st.caption('Defina a meta (Configurar › Meta do turno) para ver o acumulado em % da meta.')

    # ---------------- top 10
    st.markdown('#### Top 10 do turno')
    top10 = C.top10_manh(est.get('manhattanHora') or {}, horas)
    min_agora = agora.minute
    horas_coleta = sum(1 if fechada(h) else (min_agora / 60 if h == agora_h else 0) for h in trabalho)
    for c, d in zip(st.columns(len(divs)), divs):
        rows = top10.get(d) or []
        prod = live[d]['produzido']
        with c, st.container(border=True):
            soma = sum(r['total'] for r in rows)
            st.markdown(f'**{d}**' + (f' · {round(soma / prod * 100)}% do produzido' if prod else ''))
            if not rows:
                st.caption('Sem dados de Top 10 no turno.')
                continue
            comum.tabela([{'#': i + 1, 'Operador': r['user'], 'Peças': C.fmt(r['total']),
                           '% do total': f'{round(r["total"] / prod * 100)}%' if prod else '—',
                           'Pç/h': C.fmt(r['total'] / horas_coleta) if horas_coleta >= 0.25 else '—'} for i, r in enumerate(rows)])


def pagina():
    esc = comum.escala()
    e = ESCALAS[esc]
    st.title('Análise')
    div = st.segmented_control('Divisão', ['Todas'] + C.DIVS, default='Todas', key='analise_div') or 'Todas'
    st.caption(f'Turno atual · {esc} ({e["horas"][0]}h–{e["fim"]:02d}h)')
    conteudo(div)
