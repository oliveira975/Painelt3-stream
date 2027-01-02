# -*- coding: utf-8 -*-
"""Painel e Análise: Notificações, Análise, Produtividade, Pickers por andar, Ranking Top 10 e Prioridades."""
import json
from datetime import timedelta
from pathlib import Path

from painel import analise as AN
from painel import calculos as C
from painel import notificacoes as N
from painel import prioridades as PR
from painel import produtividade as PD
from painel import produtividade_html as PH
from painel import servico
from painel.manhattan.consultas import agora_local
from painel.turno import ESCALAS

from .. import blocos as B
from .. import dados as D
from .. import svg
from . import acao, tela

# ------------------------------------------------------------------ Notificações

ICONE = {'agente': 'pulso', 'caixa': 'caixa', 'andar': 'camadas', 'tela': 'grafico', 'acaba': 'relogio', 'cart': 'carrinho', 'multi': 'escada',
         'batch': 'cesto', 'troca': 'atualizar', 'parada': 'relogio', 'cons': 'check'}
TOM_NOT = {'agente': 'ruim', 'caixa': 'ruim', 'andar': 'aviso', 'tela': 'ruim', 'acaba': 'aviso', 'cons': 'ok'}


def situacoes(esc):
    def quando(k):
        return D.foto_quando(k)
    return D.guardado(('notificacoes', esc), lambda: N.situacoes(D.estado(esc), D.fotos(esc), quando, D.coletor_info()))


@tela('notificacoes', 'Notificações')
def t_notificacoes(p):
    lista = situacoes(p.esc)
    conta = {g: sum(1 for s in lista if s['tipo'] in tipos) for g, tipos in N.GRUPOS.items()}
    ops = [('Todas', f'Todas ({len(lista)})')] + [(g, f'{g} ({n})') for g, n in conta.items()]
    grupo = B.escolha(p.q, 'tipo', ops, 'Todas')
    busca = p.get('busca')[:200].strip().lower()
    vis = [s for s in lista if (grupo == 'Todas' or s['tipo'] in N.GRUPOS[grupo]) and (not busca or busca in f'{s["titulo"]} {s["texto"]}'.lower())]
    blocos = [B.nota('O que pede atenção agora, recalculado a cada 30 s com os dados do coletor.')]
    if not vis:
        blocos.append(B.aviso('Nada pedindo atenção agora.' if not lista else 'Nenhuma situação com esse filtro.', 'ok' if not lista else 'info'))
    else:
        blocos.append(B.lista([B.item(s['titulo'], s['texto'], s['andar'], ICONE.get(s['tipo'], 'sino'), TOM_NOT.get(s['tipo'], '')) for s in vis]))
    return {'filtros': [B.f_seg('tipo', ops, grupo), B.f_busca('busca', busca, 'Buscar')], 'blocos': blocos, 'usa_coletor': False}


# ------------------------------------------------------------------ Análise

COR_DIV = {'FTW': '#d40511', 'APP/HDW': '#2a78d6', 'ECOM': '#c98500'}


def _plural(n, um, varios):
    return f'{C.fmt(n)} {um if n == 1 else varios}'


def _bloco_tarefas(titulo, tipos, tarefas, extra_nome=None, extra_foto=None, quando=None):
    if not quando:
        return B.secao(f'{titulo} · tarefas para montar', B.aviso('Aguardando o coletor (banco).'))
    tot_p = sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('pecas')) for t, _ in tipos for a in C.ANDARES)
    tot_t = sum(C.num(((tarefas.get(t) or {}).get(a) or {}).get('tarefas')) for t, _ in tipos for a in C.ANDARES)
    cards = []
    for a in C.ANDARES:
        ps = [(nome, (tarefas.get(t) or {}).get(a) or {}) for t, nome in tipos]
        pc, tt = sum(C.num(x.get('pecas')) for _, x in ps), sum(C.num(x.get('tarefas')) for _, x in ps)
        linhas = [f'{nome}: {C.fmt(x.get("pecas"))} pç · {_plural(C.num(x.get("tarefas")), "tarefa", "tarefas")}'
                  for nome, x in ps if len(tipos) > 1 and (C.num(x.get('pecas')) or C.num(x.get('tarefas')))]
        cards.append(B.card(a, f'{C.fmt(pc)} pç' if pc or tt else '', _plural(tt, 'tarefa', 'tarefas') if pc or tt else 'Nada para montar', linhas=linhas))
    blocos = [B.nota(f'**{C.fmt(tot_p)} peças** para montar · {_plural(tot_t, "tarefa", "tarefas")}'), B.cards(cards, 160)]
    if extra_foto:
        cs = C.andares_montar(extra_foto)
        if cs:
            blocos.append(B.nota(f'**{extra_nome}** · {C.fmt(sum(c["pecas"] for c in cs))} peças para montar · {_plural(sum(c["tarefas"] for c in cs), "tarefa", "tarefas")}'
                                 + (f' · lido às {C.hhmm(extra_foto.get("atualizado_em"))}' if extra_foto.get('atualizado_em') else '')))
            blocos.append(B.cards([B.card(c['andar'], f'{C.fmt(c["pecas"])} pç' if c['pecas'] else '',
                                          _plural(c['tarefas'], 'tarefa', 'tarefas') if c['pecas'] else 'Nada para montar',
                                          linhas=[f'{l["rota"]}: {C.fmt(l["pecas"])} pç' + (f' · {_plural(l["tarefas"], "tarefa", "tarefas")}' if l['tarefas'] else '')
                                                  for l in c['linhas']] if c['pecas'] else []) for c in cs], 160))
    return B.secao(f'{titulo} · tarefas para montar', *blocos, hora=f'atualizado {C.hhmm(quando)}', dica='Prontas para atribuir (Ready For Assignment)')


@tela('analise', 'Análise')
def t_analise(p):
    esc = p.esc
    div_f = B.escolha(p.q, 'div', ['Todas'] + C.DIVS, 'Todas')
    filtros = [B.f_seg('div', ['Todas'] + C.DIVS, div_f)]
    est = D.estado(esc)
    f = D.fotos(esc)
    f['tarefas'] = est.get('tarefas') or {}
    sem_by = {**f, 'para_montar_byorder': None}   # BY ORDER para montar fica só na Visão geral
    horas = D.horas(esc)
    janta = C.JANTA[esc]
    trabalho = [h for h in horas if h != janta]
    peso = D.peso(esc)
    producao, _ = C.producao_do_turno(est, f)
    agora = agora_local()
    agora_h = f'{agora.hour:02d}'
    fechada = lambda h: C.hora_fechada(h, agora_h, horas)  # noqa: E731
    divs = C.DIVS if div_f == 'Todas' else [div_f]
    metas = {d: C.num((est.get('meta') or {}).get(d)) for d in C.DIVS}
    live = AN.ao_vivo(esc, est, producao, horas, peso, divs, agora)
    blocos = []

    # ---- cards por divisão
    x = f.get('extras_ecom') if (f.get('extras_ecom') or {}).get('data_turno') == est.get('turno') else None
    cards = []
    for d in divs:
        l = live[d]
        estado = '' if l['proj_pct'] is None else ('Deve bater a meta' if l['proj_pct'] >= 100 else 'Abaixo da meta')
        hb = '—' if l['hit'] is None else f"{l['hit']}/{l['fechadas']}"
        dif = (l['atual'] - l['base_atual']) if l['atual'] is not None and l['base_atual'] is not None else 0
        linhas = [f'Produzido **{C.fmt(l["produzido"])}** · Falta **{C.fmt(l["falta"]) if l["meta"] > 0 else "—"}**',
                  f'Ritmo/hora **{C.fmt(l["ritmo"]) if l["ritmo"] is not None else "—"}** · Meta/hora **{C.fmt(l["meta"] / len(trabalho)) if l["meta"] > 0 else "—"}**',
                  f'Meta ajustada/h **{C.fmt(l["atual"]) if l["atual"] is not None else "—"}**' + (f' ({"+" if dif > 0 else ""}{C.fmt(dif)} da base)' if abs(dif) > 0.5 else ''),
                  f'Horas batidas **{hb}**',
                  f'Operadores agora **{l["ops"] or "—"}**' + (f' (bloco das {l["slot"]})' if l['ops'] else '')]
        if d == 'ECOM' and x:
            linhas.append(f'BULK **{C.fmt((x.get("bulk") or {}).get("pecas"))}** · BYOrder **{C.fmt((x.get("byorder") or {}).get("pecas"))}**'
                          + (f' · Persona **{C.fmt((x.get("persona") or {}).get("pecas"))}**' if x.get('persona') else ''))
        cards.append(B.card(C.NOME.get(d, d), C.fmt(l['proj']) if l['proj'] is not None else '—',
                            f'projeção · {C.fmt(l["proj_pct"])}% da meta ({C.fmt(l["meta"])})' if l['meta'] > 0 and l['proj_pct'] is not None else 'projeção · meta não definida',
                            linhas=linhas, extra=estado, tom='' if not estado else ('ok' if l['proj_pct'] >= 100 else 'ruim')))
    blocos.append(B.cards(cards, 280))

    # ---- disponível
    ep = f.get('em_progresso') or {}
    if not (est.get('tarefasAtualizado') or ep.get('atualizado_em')):
        disp = [B.aviso('Aguardando o coletor (banco).')]
    else:
        linhas = C.disponivel_linhas(sem_by)
        tab = []
        for r in linhas:
            l = {'Divisão': r['div'], 'Para montar': C.fmt(r['montar'] + r['alpar']) + (f' (Alpar {C.fmt(r["alpar"])})' if r['alpar'] else ''),
                 'Em progresso': r['progresso'], 'Total': B.cel(r['total'], forte=True)}
            for a in C.ANDARES:
                l[a] = r['andares'][a] if a in r['andares'] else '—'
            tab.append(l)
        tot = {'Divisão': 'Total', 'Para montar': C.fmt(sum(r['montar'] + r['alpar'] for r in linhas)), 'Em progresso': sum(r['progresso'] for r in linhas),
               'Total': B.cel(sum(r['total'] for r in linhas), forte=True)}
        for a in C.ANDARES:
            tot[a] = sum(r['andares'].get(a, 0) for r in linhas)
        disp = [B.tabela(tab + [tot])]
    blocos.append(B.secao('Disponível · para montar + pick carts', *disp, hora=f'em progresso {C.hhmm(ep.get("atualizado_em"))}' if ep.get('atualizado_em') else '',
                          dica='Peças prontas para montar + o que falta terminar nas tarefas em andamento (pick carts), por divisão e andar'))

    tarefas_j, alpar_j, _ = C.b2b_multi_no_alpar(f['tarefas'], f.get('para_montar_alpar'), f.get('multi_b2b'))
    blocos.append(B.colunas([_bloco_tarefas('B2B', [('B2B', 'B2B')], tarefas_j, 'Alpar', alpar_j, est.get('tarefasAtualizado'))],
                            [_bloco_tarefas('E-commerce', [('B2C', 'Regular'), ('PP', 'PP')], tarefas_j, quando=est.get('tarefasAtualizado'))]))

    # ---- container size
    cs = f.get('container_size')
    if cs is None:
        cont = [B.aviso('Aguardando o coletor (Container size).')]
    else:
        car = C.carrinhos(cs)
        cont = [B.kpis([B.kpi(r['andar'], r['carrinhos'], 'carrinhos') for r in car])] if car else []
        tamanhos = list(cs.get('tamanhos') or C.CAIXAS_CARRINHO)
        for tipo in dict.fromkeys(a.get('tipo') or 'B2B' for a in cs.get('andares') or []):
            linhas, tt, tp = [], 0, 0
            for a in C.ANDARES:
                xs = [z for z in cs.get('andares') or [] if (z.get('tipo') or 'B2B') == tipo and z.get('andar') == a]
                cel = {t: sum(C.num((z.get('olpns') or {}).get(t)) for z in xs) for t in tamanhos}
                pecas = sum(C.num((z.get('pecas') or {}).get(t)) for z in xs for t in tamanhos)
                if sum(cel.values()):
                    linhas.append({'Andar': a, **{'Caixa ' + C.nome_caixa(t): v if v else '·' for t, v in cel.items()}, 'Total': B.cel(sum(cel.values()), forte=True)})
                    tt, tp = tt + sum(cel.values()), tp + pecas
            if linhas:
                cont.append(B.tabela(linhas, titulo=f'**{tipo}** · {C.fmt(tt)} caixas · {C.fmt(tp)} peças'))
        if len(cont) <= 1:
            cont.append(B.nota('Sem caixas B2B/ALPAR para montar agora.'))
    blocos.append(B.secao('Container size · caixas para montar', *cont, hora=f'atualizado {C.hhmm((cs or {}).get("atualizado_em"))}' if (cs or {}).get('atualizado_em') else '',
                          dica='oLPNs das tarefas prontas para atribuir, por tamanho de caixa e andar. Carrinho: caixa 01 e 1.2 = 6, caixa 02 e 03 = 9, caixa 05 = 12 (B2B + ALPAR juntos).'))

    # ---- sem tela
    no_turno = agora_h in horas
    disp_div = {r['div']: r['total'] for r in C.disponivel_linhas(sem_by)}
    tm = C.tarefas_montar(f['tarefas'])
    colunas = []
    for d in divs:
        stl = C.sem_tela(d, est.get('laborHora') or {}, est.get('meiaHora') or {}, producao.get(d) or {}, horas, agora_h if no_turno else None)
        bl = []
        if no_turno:
            dsp, pessoas = disp_div.get(d, 0), live[d]['ops']
            ritmo = pessoas * C.TAXA_PADRAO[d]
            if est.get('tarefasAtualizado') and tm[d] <= 0:
                bl.append(B.aviso(f'**Sem tela agora** (nenhuma tarefa de {d} pra montar)', 'ruim'))
            elif ritmo <= 0:
                bl.append(B.nota(f'Disponível {C.fmt(dsp)} · sem operadores bipando'))
            else:
                h = dsp / ritmo
                bl.append(B.nota(f'Acaba o disponível em **{C.duracao(h)}** (~{(agora + timedelta(hours=h)).strftime("%H:%M")}) · '
                                 f'{C.fmt(dsp)} peças ÷ ({pessoas} operadores × {stl["taxa"]}) = {C.fmt(ritmo)} pç/h'))
        if stl['min_sem']:
            bl.append(B.aviso(f'Sem tela por **{C.duracao(stl["min_sem"] / 60)}**: ≈ **{C.fmt(stl["perdidas"])}** peças deixadas de bipar', 'ruim'))
        else:
            bl.append(B.nota('Não faltou tela no turno.' if stl['registrado'] else 'Sem registro da tela neste turno.'))
        bl.append(B.tabela([{'Hora': l['hora'] + 'h' + (' ·' if l['aberta'] else ''), 'Op. :00': l['pessoas_a'], 'Op. :30': l['pessoas_b'],
                             'Padrão': l['padrao'], 'Bipado': l['real'], 'Sem tela': f'{l["min_sem"]} min' if l['min_sem'] else '—',
                             'Perdidas': l['perdidas'] if l['perdidas'] else '—'} for l in stl['linhas']], compacta=True))
        quartos = [q for l in stl['linhas'] for q in l['quartos'] if q['min_sem']]
        if quartos:
            bl.append(B.detalhes('De 15 em 15 min (só os quartos com tempo sem tela)',
                                 B.tabela([{'Quarto': q['hora'], 'Operadores': q['operadores'], 'Padrão 15 min': q['padrao'], 'Sem tela': f'{q["min_sem"]} min',
                                            'Perdidas': round(q['perdidas_exatas'])} for q in quartos], compacta=True), id='quartos-' + d))
        colunas.append([B.titulo(C.NOME.get(d, d), f'{stl["taxa"]} pç/pessoa/h')] + bl)
    blocos.append(B.secao('Sem tela · de 15 em 15 min', B.colunas(*colunas),
                          dica='Sem tela conta do minuto em que as tarefas para montar chegam a zero. Operadores: quem bipou na divisão em cada bloco de 30 min. '
                               'Peças perdidas = operadores do bloco × peças/pessoa/h (Apparel 220, Footwear 160, E-commerce 120) ÷ 60 × minutos sem tela.'))

    # ---- hora a hora
    fixas = servico.meta_horas(esc).get('pcts') or C.PCTS_PADRAO[esc]
    linhas = []
    for d in divs:
        l = live[d]
        linha = {'Divisão': C.NOME.get(d, d)}
        for h in horas:
            v, alvo = l['hd'][h], l['aj'].get(h)
            tom = ''
            if h == agora_h:
                marca = '● '
            elif fechada(h) and alvo is not None:
                marca, tom = '', ('ok' if v >= alvo else 'ruim')
            else:
                marca = ''
            pct = f' ({round(v / alvo * 100)}%)' if alvo and fechada(h) else ''
            linha[h + 'h'] = B.cel(f'{marca}{C.fmt(v)}{pct}' + (f' / {C.fmt(alvo)}' if alvo is not None else ''), tom)
        linhas.append(linha)
    idx = horas.index(agora_h) if agora_h in horas else len(horas) - 1
    series, ideal, s_ideal = {}, 0, []
    for h in horas:
        ideal += 100 / len(horas) * peso[h]
        s_ideal.append(ideal)
    for d in divs:
        if metas[d] <= 0:
            continue
        acc, s = 0, []
        for i, h in enumerate(horas):
            acc += live[d]['hd'][h]
            s.append(acc / metas[d] * 100 if i <= idx else None)
        series[C.NOME.get(d, d)] = s
    graf = []
    if series:
        series['Ritmo da meta'] = s_ideal
        cores = {C.NOME.get(d, d): c for d, c in COR_DIV.items()}
        cores['Ritmo da meta'] = '#98a2b3'
        graf = [B.html(svg.linhas_pct(horas, series, cores, tracejada=('Ritmo da meta',))),
                B.html('<div class="legenda">' + ''.join(f'<span><i style="background:{cores[n]}"></i>{n}</span>' for n in series) + '</div>')]
    else:
        graf = [B.nota('Defina a meta (Configurar › Meta do turno) para ver o acumulado em % da meta.')]
    blocos.append(B.secao('Hora a hora · peças × meta ajustada', B.tabela(linhas), *graf,
                          dica='O que falta (ou sobra) numa hora é redividido entre as horas que restam. Verde bateu, vermelho não bateu, ● em andamento. '
                               'Horas com % fixa: ' + (', '.join(f'{h}h {v}%' for h, v in fixas.items()) or 'nenhuma') + ' (mude em Configurar › Meta do turno).'))

    # ---- top 10
    top10 = C.top10_manh(est.get('manhattanHora') or {}, horas)
    horas_coleta = sum(1 if fechada(h) else (agora.minute / 60 if h == agora_h else 0) for h in trabalho)
    cols = []
    for d in divs:
        rows, prod = top10.get(d) or [], live[d]['produzido']
        soma = sum(r['total'] for r in rows)
        cols.append([B.titulo(C.NOME.get(d, d), f'{round(soma / prod * 100)}% do produzido' if prod else ''),
                     B.tabela([{'#': i + 1, 'Operador': r['user'], 'Peças': r['total'], '% do total': f'{round(r["total"] / prod * 100)}%' if prod else '—',
                                'Pç/h': r['total'] / horas_coleta if horas_coleta >= 0.25 else '—'} for i, r in enumerate(rows)],
                              vazio='Sem dados de Top 10 no turno.', compacta=True)])
    blocos.append(B.secao('Top 10 do turno', B.colunas(*cols)))
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ Produtividade

MOSTRAR = [('Todos', 'Todos'), ('10', 'Top 10'), ('20', 'Top 20')]


def linhas_cores(div, df):
    """Linhas da tabela por operador, com a cor da faixa em cada hora."""
    cols_h = [c for c in df.columns if c.endswith('h') and c[:-1].isdigit()]
    linhas = []
    for r in df.to_dict('records'):
        l = {'Operador': r['Operador']}
        for c in cols_h:
            v = r[c]
            v = None if v != v else v
            fx = PD.faixa(div, v)
            l[c] = B.cel(round(v) if v else '', '' if fx is None else f'f{fx}')
        l['Total'] = B.cel(int(r['Total']), forte=True)
        m = r['Média/h']
        l['Média/h'] = '' if m != m else round(m)
        for c in PD.COLUNAS_EFET:
            if c in df.columns:
                l[c] = '' if r[c] is None or r[c] != r[c] else r[c]
        linhas.append(l)
    return linhas


@tela('produtividade', 'Produtividade', cada=60)
def t_produtividade(p):
    return tela_produtividade(p)


def tela_produtividade(p, fixa=''):
    """fixa: só esta divisão, com a efetividade, sem o filtro e sem a colagem do Power BI (/prod)."""
    esc = p.esc
    datas = servico.turnos_gravados(esc, 30)
    atual = D.estado(esc).get('turno')
    if atual and atual not in datas:
        datas = [atual] + datas
    if not datas:
        return {'blocos': [B.aviso('Nenhum turno gravado ainda.')]}
    ops_data = [(d, f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == atual else '')) for d in datas]
    data = B.escolha(p.q, 'data', ops_data, datas[0])
    ops_div = [(d, C.NOME[d]) for d in ['APP/HDW', 'FTW', 'ECOM']]
    div = fixa or B.escolha(p.q, 'div', ops_div, 'APP/HDW')
    so = B.escolha(p.q, 'top', MOSTRAR, 'Todos')
    filtros = [B.f_select('data', ops_data, data, 'Turno')] + ([] if fixa else [B.f_seg('div', ops_div, div)]) + [B.f_seg('top', MOSTRAR, so)]
    horas = ESCALAS[esc]['horas']
    mh = servico.manhattan_hora(esc, data)
    prod = {}
    for r in servico.producao_hora(esc, data):
        prod.setdefault(r['divisao'], {})[r['hora']] = r['pecas']
    todos = PD.tabela_div(div, mh, horas)
    if fixa:
        todos = PD.com_efetividade(todos, PD.efetividade(mh, servico.tempo_operador(esc, data), esc, data), PD.SO_EFET)
    df = None if todos is None else (todos if so == 'Todos' else todos.head(int(so)))
    blocos = [B.nota('Peças por operador em cada hora (Activity Tracking gravado pelo coletor), no cartaz do site. Símbolos pelas faixas '
                     'do Power BI: ◆ abaixo · ▲ perto · ● verde na meta · ● preto acima.')]
    if df is None:
        blocos.append(B.aviso('Sem dados deste turno.'))
    else:
        tot_div = sum((prod.get(div) or {}).values())
        # cartaz como no site: resumo, legenda das faixas, ranking com medalhas e o Total em preto
        blocos.append(B.html(PH.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}')))
        if fixa:
            blocos.append(B.nota(PD.NOTA_EFET if PD.SO_EFET[0] in df.columns else PD.SEM_EFET))
        if tot_div:
            blocos.append(B.nota(f'Peças da divisão no hora a hora do turno: {C.fmt(tot_div)} (a soma dos operadores acima pode diferir).'))
        blocos.append(B.detalhes('Tabela com as cores (exportar CSV)',
                                 B.tabela(linhas_cores(div, df), csv=f'produtividade_{div.replace("/", "-")}_{data}', compacta=True), id='prod_tabela'))
    if fixa:
        return {'filtros': filtros, 'blocos': blocos}
    form = B.form([B.campo('hidden', 'data', valor=data),
                   B.campo('select', 'div', 'Divisão', div, [(d, C.NOME[d]) for d in ['APP/HDW', 'FTW', 'ECOM']]),
                   B.campo('textarea', 'txt', 'Tabela', placeholder='Cole aqui a matriz copiada do Power BI', linhas=7)],
                  acao='/acoes/produtividade/powerbi', metodo='post', botoes=[('', 'Ajustar o Top 10', True)], linha=False)
    blocos.append(B.detalhes('Colar a tabela do Power BI (acerta o Top 10 hora a hora)',
                             B.nota('No Power BI, Ctrl+C na matriz "Produtividade Picking" e cole aqui. Os 10 maiores viram o Top 10 hora a hora deste turno '
                                    'e a tabela fica guardada no histórico.'), form, id='powerbi'))
    return {'filtros': filtros, 'blocos': blocos, 'usa_coletor': False}


@acao('produtividade', 'powerbi')
def a_powerbi(p, form):
    div = form.get('div')
    if div not in C.DIVS:
        raise servico.ErroEntrada('Divisão inválida.')
    lido = PD.ler_power_bi(form.get('txt'))
    if not lido:
        raise servico.ErroEntrada('Não reconheci a tabela: precisa da linha de cabeçalho com as horas e a coluna Total.')
    r = servico.sincronizar_produtividade(p.esc, div, form.get('data') or D.estado(p.esc).get('turno'), lido['horas'], lido['linhas'])
    D.limpar()
    return f'Top 10 hora a hora = Top 10 da tabela ({r["ajustados"]} operadores)' + \
        (' · saíram da grade: ' + ', '.join(r['nao_achados']) if r['nao_achados'] else '')


# ------------------------------------------------------------------ Pickers por andar

ORDEM_AND = ['M3', 'M2', 'M1', 'MT']
DIVS_ANDAR = {'M3': ['APP/HDW', 'ECOM'], 'M2': ['APP/HDW', 'ECOM'], 'M1': ['FTW', 'ECOM'], 'MT': ['FTW', 'ECOM']}
ROTULO = {'APP/HDW': 'Appl', 'FTW': 'FTW', 'ECOM': 'Ecom'}
JANELAS = [('15', '15 min'), ('30', '30 min'), ('60', '1 hora'), ('0', 'Turno todo')]


@tela('andares', 'Pickers por andar', cada=20)
def t_andares(p):
    jan = B.escolha(p.q, 'janela', JANELAS, '30')
    janela = int(jan)
    busca = p.get('busca')[:60].strip().upper()
    filtros = [B.f_seg('janela', JANELAS, jan, 'Sem bipar há no máximo'), B.f_busca('busca', busca, 'Buscar login')]
    ultimo = D.estado(p.esc).get('ultimoBip') or {}
    agora = agora_local()
    m = {}
    for div, ops in ultimo.items():
        for op, x in (ops or {}).items():
            t = C.ler_data((x or {}).get('ultimo'))
            if t and (op not in m or t > m[op]['t']):
                m[op] = {'op': op, 'div': div, 'andar': (x or {}).get('andar') or '', 't': t}
    pessoas = list(m.values())
    for x in pessoas:
        x['min'] = max(0, int((agora - x['t']).total_seconds() // 60))
    ativos = [x for x in pessoas if not janela or x['min'] <= janela]
    recente = max((x['t'] for x in pessoas), default=None)
    blocos = [B.nota(f'{len(ativos)} picker(s) · cada um no andar e na divisão do último bip' + (f' (bipou nos últimos {janela} min)' if janela else '')
                     + f' · último bip às {recente.strftime("%H:%M") if recente else "—"}')]
    if not pessoas:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso('Ainda não chegou nenhum bip do turno.')]}
    if not any(x['andar'] for x in pessoas):
        blocos.append(B.aviso('O andar do último bip ainda não chegou.', 'aviso'))

    def chip(x, nome=None):
        tom = 'ok' if x['min'] <= 5 else ('aviso' if x['min'] <= 15 else 'ruim')
        txt = f'{nome or x["op"]} · {x["min"]} min' if x['min'] else f'{nome or x["op"]} · agora'
        return B.chip(txt, tom + (' achado' if busca and busca in x['op'].upper() else ''), mono=False)

    cards = []
    for andar in ORDEM_AND:
        do_andar = [x for x in ativos if x['andar'] == andar]
        divs = DIVS_ANDAR[andar] + sorted({x['div'] for x in do_andar} - set(DIVS_ANDAR[andar]))
        bl = []
        for d in divs:
            lst = sorted([x for x in do_andar if x['div'] == d], key=lambda x: x['op'])
            bl += [B.titulo(f'{ROTULO.get(d, d)} · {len(lst)}'), B.chips([chip(x) for x in lst]) if lst else B.nota('ninguém')]
        cards.append(B.card(andar, len(do_andar), 'picker(s)', blocos=bl))
    blocos.append(B.cards(cards, 240))
    sem = sorted([x for x in ativos if x['andar'] not in ORDEM_AND], key=lambda x: x['op'])
    if sem:
        blocos.append(B.secao(f'Sem andar · {len(sem)}', B.chips([chip(x, f'{x["op"]} ({ROTULO.get(x["div"], x["div"])})') for x in sem])))
    return {'filtros': filtros, 'blocos': blocos, 'usa_coletor': False}


# ------------------------------------------------------------------ Ranking Top 10

CARTAZ = Path(__file__).resolve().parents[2] / 'static' / 'cartaz.html'


def html_cartaz(esc):
    est = D.estado(esc)
    f = D.fotos(esc)
    horas = D.horas(esc)
    producao, _ = C.producao_do_turno(est, f)
    ocultos = {(o['divisao'], o['operador']) for o in est.get('ocultos') or []}
    todos = {d: sorted([{'user': u, 'total': sum(C.num(v.get(h)) for h in horas)} for u, v in ((est.get('manhattanHora') or {}).get(d) or {}).items()],
                       key=lambda x: -x['total']) for d in C.DIVS}
    visiveis = {d: [x for x in todos[d] if x['total'] > 0 and (d, x['user']) not in ocultos][:10] for d in C.DIVS}
    h = CARTAZ.read_text(encoding='utf-8')
    h = h.replace('const HORAS = ["22", "23", "00", "01", "02", "03", "04", "05"];', f'const HORAS = {json.dumps(horas)};')
    dados = json.dumps({'producao': producao, 'top10': visiveis}, ensure_ascii=False).replace('</', '<\\/')
    return h.replace('parent.postMessage({ cartazPronto: true }, "*");', f'render({dados});')


@tela('ranking', 'Ranking Top 10', cada=0)
def t_ranking(p):
    est = D.estado(p.esc)
    ocultos = {(o['divisao'], o['operador']) for o in est.get('ocultos') or []}
    campos = []
    for d in C.DIVS:
        ops = sorted(((est.get('manhattanHora') or {}).get(d) or {}).keys() | {o for dd, o in ocultos if dd == d})
        campos.append(B.campo('checks', 'oc_' + d.replace('/', '_'), C.NOME[d], [o for dd, o in ocultos if dd == d], ops))
    blocos = [B.html('<iframe class="cartaz" src="/cartaz" title="Cartaz do Ranking Top 10" data-recarrega="60"></iframe>'),
              B.detalhes('Ocultar operadores do cartaz',
                         B.nota('Quem estiver marcado sai do Top 10 do cartaz (o próximo sobe). Vale até ser desmarcado.'),
                         B.form(campos, acao='/acoes/ranking/ocultos', metodo='post', botoes=[('', 'Salvar ocultos', True)], linha=False), id='ocultos')]
    return {'blocos': blocos, 'usa_coletor': False}


@acao('ranking', 'ocultos')
def a_ocultos(p, form):
    escolha = [(d, o) for d in C.DIVS for o in form.getlist('oc_' + d.replace('/', '_'))]
    servico.salvar_ocultos(escolha)
    D.limpar()
    return f'Ocultos salvos ({len(escolha)}).'


# ------------------------------------------------------------------ Prioridades


@tela('prioridades', 'Prioridades', cada=60)
def t_prioridades(p):
    dados = servico.prioridades()
    tarefas = dados.get('tarefas') or []
    ops = [('Todas', 'Todas')] + [(PR.ST[s], PR.ST[s]) for s in PR.ORDEM if s]
    filtro = B.escolha(p.q, 'status', ops, 'Todas')
    q = p.get('busca')[:200].strip().upper()
    filtros = [B.f_seg('status', ops, filtro), B.f_busca('busca', q, 'Tarefa, oLPN, PICK, endereço, carrinho ou usuário')]
    colar = B.form([B.campo('textarea', 'txt', 'A tabela Status / Task / Source location do Manhattan, ou só as WRPICK separadas por vírgula', linhas=6)],
                   acao='/acoes/prioridades/colar', metodo='post', linha=False,
                   botoes=[('add', 'Adicionar à lista', True), ('sub', 'Substituir a lista', False), ('limpar', 'Limpar a lista', False)])
    topo = [B.detalhes('Colar a lista de prioridades', colar, id='colar') if tarefas else B.secao('Colar a lista de prioridades', colar),
            B.form([], acao='/acoes/prioridades/verificar', metodo='post', botoes=[('', 'Verificar agora', False)])]
    if not tarefas:
        return {'topo': topo, 'filtros': filtros, 'blocos': [B.aviso('Nenhuma lista colada.')], 'usa_coletor': False}
    blocos = []
    idade = C.idade_min(dados.get('verificado_em'))
    if (idade is None or idade * 60 >= PR.INTERVALO_S - 5) and any(PR.rastreando(x) for x in tarefas):
        try:
            dados = PR.verificar(dados)
            tarefas = dados['tarefas']
        except Exception as e:  # noqa: BLE001
            blocos.append(B.aviso(f'Não verifiquei: {e}', 'ruim'))
    blocos.append(B.nota(f'{len(tarefas)} tarefas · colada às {C.hhmm(dados.get("colado_em")) or "—"} · verificado às {C.hhmm(dados.get("verificado_em")) or "—"} '
                         f'(verifica sozinho a cada {PR.INTERVALO_S // 60} min com a tela aberta)'))
    andares = [a for a in C.ANDARES if any(x.get('andar') == a for x in tarefas)] + (['?'] if any(not x.get('andar') for x in tarefas) else [])
    cards = []
    for a in andares:
        xs = [x for x in tarefas if (x.get('andar') or '?') == a and x.get('status') != 'cancelada']
        feitas = sum(1 for x in xs if x.get('status') == 'feita')
        pct = feitas / len(xs) if xs else 0
        cards.append(B.card(a, f'{round(pct * 100)}%', f'{feitas} de {len(xs)} completadas', tom='ok' if pct >= 1 else ('aviso' if pct >= .5 else 'ruim'),
                            linhas=[' · '.join(f'{PR.ST[s]} **{sum(1 for x in xs if x.get("status") == s)}**' for s in ('ready', 'assigned', 'prog'))],
                            blocos=[B.progresso(pct * 100)]))
    blocos.append(B.cards(cards, 200))
    linhas = []
    for x in sorted(tarefas, key=lambda x: (C.ANDARES.index(x['andar']) if x.get('andar') in C.ANDARES else 9, PR.ORDEM.index(x.get('status') or ''), x['t'])):
        if filtro != 'Todas' and PR.ST.get(x.get('status') or '') != filtro:
            continue
        if q and not PR.busca_bate(x, q):
            continue
        st_ = x.get('status') or ''
        r = PR.rastreio(x)
        linhas.append({'Andar': x.get('andar') or '?', 'Tarefa': B.cel(x['t'], mono=True),
                       'Status': B.cel(PR.ST.get(st_, st_), {'feita': 'ok', 'prog': 'aviso', 'nao': 'ruim', 'cancelada': 'mudo'}.get(st_, '')),
                       'Endereço': x.get('local') or '—', 'Usuário': r['Usuário'],
                       'PICK': B.cel(r['PICK'], mono=True) if r['PICK'] else '',
                       'Pick cart': r['Pick cart'], 'Status PICK': r['Status PICK'], 'Mudou às': C.hhmm(x.get('mudou'))})
    blocos.append(B.tabela(linhas, csv='prioridades', vazio='Nenhuma tarefa com esse filtro.'))
    ready = [x for x in tarefas if x.get('status') == 'ready']
    if ready:
        dets = []
        for a in [a for a in C.ANDARES if any(x.get('andar') == a for x in ready)]:
            gs = PR.grupos_rua([x for x in ready if x.get('andar') == a])[:8]
            dets.append(B.detalhes(f'{a} · {sum(1 for x in ready if x.get("andar") == a)} Ready',
                                   *[[B.nota(f'*{g["rot"]}* · {len(g["lista"])} tarefa(s)'),
                                      B.codigo(','.join(x['t'] for x in g['lista'] if x['t'].startswith('WRPICK')) or '—')] for g in gs], id='ruas-' + a))
        blocos.append(B.secao('Ready agrupadas por rua', *dets, sub='Para montar o carrinho junto.'))
    return {'topo': topo, 'filtros': filtros, 'blocos': blocos, 'usa_coletor': False}


@acao('prioridades', 'colar')
def a_colar(p, form):
    botao = form.get('botao')
    if botao == 'limpar':
        servico.salvar_prioridades({'tarefas': []})
        return 'Lista limpa.'
    n = PR.colar(form.get('txt'), 'sub' if botao == 'sub' else 'add')
    try:
        PR.verificar(servico.prioridades())
    except Exception as e:  # noqa: BLE001
        return f'{n} tarefa(s) lidas; a verificação no banco falhou: {e}'
    return f'{n} tarefa(s) lidas e verificadas no banco.'


@acao('prioridades', 'verificar')
def a_verificar(p, form):
    PR.verificar(servico.prioridades())
    return 'Verificado agora.'
