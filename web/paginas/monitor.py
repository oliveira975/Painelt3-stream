# -*- coding: utf-8 -*-
"""Monitoramento: Pick cart, Resource batch, BY ORDER, Persona, B2B Assigned, Multinível e Liberadas E-com.
As regras são as do Streamlit (painel/pickcart.py, painel/byorder.py)."""
from datetime import timedelta

from painel import byorder as BY
from painel import calculos as C
from painel import cartoes_html as H
from painel import pickcart as PC
from painel.manhattan.consultas import agora_local
from painel.servicos import ciclos
from painel.turno import ESCALAS

from .. import blocos as B
from .. import dados as D
from . import aguardando, andar_pos, lido, tela, tom_idade

ANDAR_OPS = ['Todos'] + C.ANDARES


# ------------------------------------------------------------------ Pick cart (também no Multinível, BY ORDER e Persona)


def _filtros_pc(p, modo, base):
    tipo, ops_tipo = 'Todos', []
    if not modo:
        conta = {x: sum(1 for t in base if PC.tipo_de(t) == x) for x in ('B2B', 'B2C', 'Misto')}
        ops_tipo = [('Todos', 'Todos'), ('B2B', f'B2B ({conta["B2B"]})'), ('B2C', f'B2C ({conta["B2C"]})')] + \
                   ([('Misto', f'Misto ({conta["Misto"]})')] if conta['Misto'] else [])
        tipo = B.escolha(p.q, 'tipo', ops_tipo, 'Todos')
    andar = B.escolha(p.q, 'andar', ANDAR_OPS, 'Todos')
    ops_status = [('Todos', 'Todos')] + [(s, PC.CURTO[s]) for s in PC.STATUS]
    status = B.escolha(p.q, 'status', ops_status, 'Todos')
    busca = p.get('busca')[:300]
    filtros = ([B.f_seg('tipo', ops_tipo, tipo)] if ops_tipo else []) + [
        B.f_seg('andar', ANDAR_OPS, andar), B.f_seg('status', ops_status, status),
        B.f_busca('busca', busca, 'Pick cart, tote ou cross reference')]
    return filtros, tipo, andar, status, C.termos(busca)


def pick_cart(p, modo=''):
    """(filtros, blocos). modo: '' (Pick cart), 'multinivel', 'byorder' ou 'persona'."""
    dados = D.foto('pick_cart')
    if dados is None:
        return [], [aguardando()]
    com_coleta, com_aviso = bool(modo), modo in ('byorder', 'persona')
    base = [t for t in dados.get('lista') or []
            if (modo != 'multinivel' or t.get('multinivel')) and (modo != 'byorder' or t.get('byorder')) and (modo != 'persona' or t.get('persona'))]
    base.sort(key=lambda t: andar_pos(t.get('andar')))
    filtros, tipo, andar, status, termo = _filtros_pc(p, modo, base)

    cards = []
    for a in C.ANDARES + sorted({t.get('andar') for t in base if t.get('andar') and t.get('andar') not in C.ANDARES}):
        do_andar = [t for t in base if t.get('andar') == a]
        if not do_andar:
            continue
        tempos = [(C.tempo_desde((t.get('tempo') or {}).get('desde')), t) for t in do_andar]
        tempos = [x for x in tempos if x[0]]
        velho = max(tempos, key=lambda x: x[0]['min'], default=None)
        n_aviso = sum(1 for t in do_andar if C.aviso_byorder(t)) if com_aviso else 0
        cards.append(B.card(a, f'{len(do_andar)} tarefas', f'{C.fmt(sum(len(t.get("totes") or []) for t in do_andar))} totes', linhas=[
            ' · '.join(f'{PC.CURTO[s]} **{sum(1 for t in do_andar if t.get("status") == s)}**' for s in PC.STATUS),
            (f'mais antiga **{velho[0]["texto"]}**' + (f' · {velho[1].get("carrinho")}' if velho[1].get('carrinho') else '')) if velho else '',
            f'{n_aviso} montado(s) abaixo do andar de início' if n_aviso else ''], tom='ruim' if n_aviso else ''))
    if not cards:
        nome = {'multinivel': ' multinível', 'byorder': ' de BY ORDER', 'persona': ' de Persona'}.get(modo, '')
        return filtros, [B.nota(lido('pick_cart')), B.aviso(f'Nenhuma tarefa{nome} com pick cart em aberto.')]

    def acha(t):
        return not termo or C.bate(t.get('carrinho'), termo) or C.bate(t.get('tarefa'), termo) or \
            any(C.bate(c.get('tote'), termo) or C.bate(c.get('olpn'), termo) for c in t.get('totes') or [])

    tarefas = [t for t in base if (andar == 'Todos' or t.get('andar') == andar) and (status == 'Todos' or t.get('status') == status)
               and (modo or tipo == 'Todos' or PC.tipo_de(t) == tipo) and acha(t)]
    linhas, estranhos, usa = [], [], set()
    for t in tarefas:
        slots = PC.ordem_slots(t.get('totes') or [])
        tt = C.tempo_desde((t.get('tempo') or {}).get('desde'))
        aviso = C.aviso_byorder(t) if com_aviso else None
        cel, outros = {}, []
        for s, c, manh in slots:
            fora = PC.fora_do_padrao(c)
            txt = f'{c.get("tote")}{"*" if manh else ""}' + (' ✓' if c.get('coletado') else '')
            if com_coleta and not c.get('coletado'):
                txt += f' · {"/".join(c.get("andares") or []) or "—"}'
            if int(s) <= PC.MAX_COLUNAS:
                cel[s] = B.cel(txt, 'ruim' if fora else ('mudo' if c.get('coletado') else ''), fora or (f'slot no banco: {manh}' if manh else ''), mono=True)
                usa.add(s)
            else:
                outros.append(f'{s} {txt}')
        if any(PC.fora_do_padrao(c) for _, c, _ in slots):
            estranhos.append(t.get('carrinho') or t.get('tarefa'))
        linhas.append({'Andar': B.cel((t.get('andar') or '—') + (f' · começar no {aviso["comeca"]}' if aviso else ''), 'ruim' if aviso else ''),
                       'Tarefa': B.cel(t.get('tarefa'), mono=True), 'Status': PC.CURTO.get(t.get('status'), t.get('status')),
                       'Current user': t.get('usuario') or '—', 'Pick cart': B.cel(t.get('carrinho') or '—', forte=True),
                       'Tempo': B.cel(tt['texto'], tom_idade(tt)) if tt else '—', 'Totes': len(slots),
                       **{f'Slot {k}': v for k, v in cel.items()}, 'Outros': '  |  '.join(outros),
                       'Andares': ', '.join(t.get('andares') or []), 'Montou': t.get('montou') or '—',
                       'Transação': ' · '.join(x for x in (t.get('transacao'), t.get('origem')) if x)})
    slots_cols = [f'Slot {n:02d}' for n in range(1, PC.MAX_COLUNAS + 1) if n <= PC.SLOTS_CARRINHO or f'{n:02d}' in usa]
    cols = ['Andar', 'Tarefa', 'Status', 'Current user', 'Pick cart', 'Tempo', 'Totes'] + slots_cols + \
           (['Outros'] if any(l['Outros'] for l in linhas) else []) + ['Andares', 'Montou', 'Transação']
    blocos = [B.nota(lido('pick_cart')), B.cards(cards, 180),
              B.titulo(f'{len(tarefas)} tarefa(s) · {C.fmt(sum(l["Totes"] for l in linhas))} totes',
                       f'{andar if andar != "Todos" else "todos os andares"} · {PC.CURTO.get(status, "todos os status")}')]
    if estranhos:
        blocos.append(B.aviso(f'{len(estranhos)} carrinho(s) com planned container fora do padrão (tote é T/P + 8 ou 9 dígitos ou TB*; caixa é o '
                              f'Cross Reference do oLPN): {", ".join(map(str, estranhos[:5]))}{"…" if len(estranhos) > 5 else ""}', 'aviso'))
    if not tarefas:
        blocos.append(B.nota('Nenhuma tarefa com esse filtro.'))
        return filtros, blocos
    # na tela: totes dois por linha (slot | planned container), como no front React; a tabela de uma coluna por slot fica embaixo (CSV)
    blocos += [B.html(H.pick_cart(tarefas, lambda t: PC.ordem_slots(t.get('totes') or []), com_coleta, com_aviso, termo)),
               B.nota('Totes dois por linha, na ordem do slot. Amarelo = tote; contorno tracejado = Cross Reference do oLPN (passe o mouse para ver o oLPN); '
                      '⚠ = planned container fora do padrão; slot sublinhado = repetido ou fora do carrinho no banco (foi para o próximo slot livre); '
                      'riscado = já coletado.' + (' Depois do tote: os andares que ainda faltam coletar (✓ = coletado).' if com_coleta else '')
                      + ' Tempo: PICK desde a última atualização da tarefa; as outras desde a criação da oLPN mais velha (verde até 5 h, amarelo até 8 h, vermelho mais).'),
               B.detalhes('Tabela com uma coluna por slot (exportar CSV)',
                          B.tabela(linhas, cols, csv='pick_cart' + ('_' + modo if modo else ''), vazio='Nenhuma tarefa com esse filtro.', compacta=True),
                          id='pc_tabela_' + (modo or 'todos'))]
    return filtros, blocos


@tela('pickcart', 'Pick cart')
def t_pick_cart(p):
    filtros, blocos = pick_cart(p)
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ Resource batch


def _rotulo(desde):
    i = C.tempo_desde(desde)
    return f'{C.dia_hora(i["quando"])} (há {i["texto"]})' if i else '—'


@tela('batch', 'Resource batch')
def t_resource_batch(p):
    ops_status = [('Todos', 'Todos')] + [(s, PC.CURTO[s]) for s in PC.STATUS_RB]
    andar = B.escolha(p.q, 'andar', ANDAR_OPS, 'Todos')
    status = B.escolha(p.q, 'status', ops_status, 'Todos')
    busca = p.get('busca')[:300]
    filtros = [B.f_seg('andar', ANDAR_OPS, andar), B.f_seg('status', ops_status, status),
               B.f_busca('busca', busca, 'Pick cart, tote, cross reference ou batch')]
    dados = D.foto('resource_batch')
    if dados is None:
        return {'filtros': filtros, 'blocos': [aguardando()]}
    termo = C.termos(busca)
    ciclos.registrar_wr_novas({**dados, 'atualizado_em': D.foto_quando('resource_batch')})
    coleta = PC.coleta_por_tarefa(D.foto('pick_cart'))
    andares = sorted(dados.get('andares') or [], key=lambda a: andar_pos(a.get('andar')))
    antigos = [{'andar': a.get('andar'), 't': t, 'desde': PC.mais_antigo(t)} for a in andares for t in a.get('lista') or []]
    antigos = [x for x in antigos if x['desde']]
    por_andar = {}
    for x in antigos:
        if x['andar'] not in por_andar or x['desde'] < por_andar[x['andar']]['desde']:
            por_andar[x['andar']] = x
    blocos = [B.nota(lido('resource_batch'))]
    if not andares:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso('Nenhuma tarefa com resource batch em aberto.')]}
    if antigos:
        ordem = sorted(por_andar.values(), key=lambda x: x['desde'])
        destaque = [B.card('Andar com os batches mais antigos', ordem[0]['andar'], _rotulo(ordem[0]['desde']), linhas=[
            ('Depois: ' + ' · '.join(f'{k + 2}º **{x["andar"]}** {C.hhmm(x["desde"])}' for k, x in enumerate(ordem[1:]))) if len(ordem) > 1 else ''],
            tom=tom_idade(C.tempo_desde(ordem[0]['desde'])))]
        for tit, st_ in (('Carrinho Ready com o batch mais antigo', 'Ready For Assignment'), ('Carrinho em progresso com o batch mais antigo', 'In Progress')):
            xs = sorted([x for x in antigos if x['t'].get('status') == st_], key=lambda x: x['desde'])
            if not xs:
                destaque.append(B.card(tit, '', f'Nenhuma tarefa {PC.CURTO[st_]} com batch agora.'))
                continue
            x = xs[0]
            destaque.append(B.card(tit, x['t'].get('carrinho') or 'sem carrinho', _rotulo(x['desde']),
                                   linhas=[f'andar **{x["andar"]}** · {x["t"].get("usuario") or "—"}', f'`{x["t"].get("tarefa")}`']))
        blocos.append(B.cards(destaque, 260))
    cards = []
    for a in andares:
        x = por_andar.get(a.get('andar'))
        cards.append(B.card(a.get('andar'), f'{a.get("tarefas", 0)} tarefas', f'{C.fmt(a.get("pecas_batch"))} pç', linhas=[
            ' · '.join(f'{PC.CURTO[s]} **{(a.get("por_status") or {}).get(s, 0)}**' for s in PC.STATUS_RB),
            (f'mais antigo {C.hhmm(x["desde"])}' + (f' · {x["t"].get("carrinho")}' if x['t'].get('carrinho') else '')) if x else '']))
    blocos.append(B.cards(cards, 180))
    linhas, na_tela = [], []
    for a in andares:
        if andar != 'Todos' and a.get('andar') != andar:
            continue
        for t in a.get('lista') or []:
            if status != 'Todos' and t.get('status') != status:
                continue
            col = coleta.get(t.get('tarefa')) or {}
            if termo and not (C.bate(t.get('carrinho'), termo) or C.bate(t.get('tarefa'), termo) or any(C.bate(b, termo) for b in (t.get('batch_tempo') or {}))
                              or any(C.bate(c, termo) or C.bate((col.get(c) or {}).get('olpn'), termo) for c in t.get('containers') or [])):
                continue
            bt = t.get('batch_tempo') or {}
            ids = sorted(set(bt) | {b for b in (t.get('tote_batch') or {}).values() if b}, key=lambda b: (str((bt.get(b) or {}).get('desde') or '9'), b))
            novas = [f'{b} {C.hhmm(ciclos.liberada_depois(t.get("tarefa"), b))}' for b in ids if ciclos.liberada_depois(t.get('tarefa'), b)]
            totes, pares = [], []
            for slot, c, manh in PC.ordem_slots_rb(t.get('containers') or [], t.get('slots') or {}):
                b = (t.get('tote_batch') or {}).get(c)
                cc = col.get(c) or {}
                desde = (bt.get(b) or {}).get('desde') if b else PC.mais_antigo(t)
                outros = [x for x in cc.get('andares') or [] if x != a.get('andar')] if cc and not cc.get('coletado') else []
                totes.append(f'{slot}{"*" if manh else ""} {c}' + (' ✓' if cc.get('coletado') else '') + (f' [{b} {C.hhmm(desde)}]' if b else '')
                             + (f' (+{"/".join(outros)})' if outros else ''))
                pares.append((slot, c, manh, desde, cc, outros))
            na_tela.append({'andar': a.get('andar'), 't': t, 'totes': pares,
                            'batches': [(b, (bt.get(b) or {}).get('desde')) for b in ids],
                            'novas': [(b, C.hhmm(ciclos.liberada_depois(t.get('tarefa'), b))) for b in ids if ciclos.liberada_depois(t.get('tarefa'), b)]})
            linhas.append({'Andar': a.get('andar'), 'Tarefa': B.cel(t.get('tarefa'), mono=True), 'Status': PC.CURTO.get(t.get('status'), t.get('status')),
                           'Current user': t.get('usuario') or '—', 'Pick cart': B.cel(t.get('carrinho') or '—', forte=True),
                           'Batches': ', '.join(f'{b} ({C.hhmm((bt.get(b) or {}).get("desde")) or "—"})' for b in ids),
                           'Nova no batch': ', '.join(novas), 'Slot · tote [batch criado]': '  |  '.join(totes), 'Totes': len(totes)})
    cols = ['Andar', 'Tarefa', 'Status', 'Current user', 'Pick cart', 'Batches'] + (['Nova no batch'] if any(l['Nova no batch'] for l in linhas) else []) + \
           ['Totes', 'Slot · tote [batch criado]']
    blocos += [B.titulo(f'{len(linhas)} tarefa(s) · {C.fmt(sum(l["Totes"] for l in linhas))} totes'),
               B.html(H.resource_batch(na_tela, termo)) if na_tela else B.nota('Nenhuma tarefa com esse filtro.'),
               B.nota('Totes dois por linha, na ordem do slot, com o horário em que o batch do tote foi criado (verde até 5 h, amarelo até 8 h, '
                      'vermelho mais). Contorno tracejado = Cross Reference do oLPN · ⚠ = fora do padrão · slot sublinhado = repetido ou fora do '
                      'carrinho no banco · riscado/terminado = já coletado · +M2 = o tote ainda tem coleta em outro andar.'),
               B.detalhes('Tabela em texto (exportar CSV)',
                          B.tabela(linhas, cols, csv='resource_batch', vazio='Nenhuma tarefa com esse filtro.', compacta=True), id='rb_tabela')]
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ BY ORDER e Persona


def _byorder(p, persona):
    nome = 'Persona' if persona else 'BY ORDER'
    chave = 'para_montar_persona' if persona else 'para_montar_byorder'
    marca = 'persona' if persona else 'byorder'
    d = D.foto(chave) or {}
    lista_c = (D.foto('pick_cart') or {}).get('lista') or []
    blocos = [B.nota(f'Para montar lido às {C.hhmm(D.foto_quando(chave)) or "—"} · carrinhos às {C.hhmm(D.foto_quando("pick_cart")) or "—"}')]
    errados = [(t, C.aviso_byorder(t)) for t in lista_c if t.get(marca)]
    errados = [x for x in errados if x[1]]
    if errados:
        blocos.append(B.aviso(f'{len(errados)} carrinho(s) {nome} montado(s) abaixo do andar de início: ' + '; '.join(
            f'{t.get("carrinho") or ""} montado no **{a["montado"]}**, tem coleta no **{a["comeca"]}** ({t.get("tarefa")}' + (f', {t["usuario"]}' if t.get('usuario') else '') + ')'
            for t, a in errados), 'ruim'))
    elif lista_c and not any(marca in t for t in lista_c):
        blocos.append(B.nota(f'O coletor ainda não marcou quais carrinhos são de {nome}.'))
    andares, grupos, wr_linhas = BY.resumo(d)
    tt, tp = sum(a['st'] + a['mt'] for a in andares), sum(a['sp'] + a['mp'] for a in andares)
    cards = [B.card(a['andar'], f'{C.fmt(a["st"] + a["mt"])} tarefas', f'{C.fmt(a["sp"] + a["mp"])} pç',
                    linhas=[f'Simples **{C.fmt(a["st"])}** · {C.fmt(a["sp"])} pç', f'Multinível **{C.fmt(a["mt"])}** · {C.fmt(a["mp"])} pç']) for a in andares]
    blocos.append(B.secao(f'Para montar · {C.fmt(tt)} tarefas · {C.fmt(tp)} peças', B.cards(cards, 180),
                          B.tabela(grupos, mono=('Task groups',), vazio=f'Nada de {nome} para montar.') if grupos else B.nota(f'Nada de {nome} para montar.'),
                          B.detalhes(f'Todas as WRPICK ({len(wr_linhas)})', B.tabela(wr_linhas, csv='wrpick_' + marca, mono=('WRPICK',), compacta=True),
                                     id='wr-' + marca) if wr_linhas else None))
    filtros, pc = pick_cart(p, marca)
    blocos.append(B.secao(f'Carrinhos {nome} montados', *pc))
    return {'filtros': filtros, 'blocos': blocos}


@tela('byorder', 'BY ORDER')
def t_byorder(p):
    return _byorder(p, False)


@tela('persona', 'Persona')
def t_persona(p):
    return _byorder(p, True)


# ------------------------------------------------------------------ B2B Assigned


@tela('b2bassigned', 'B2B Assigned')
def t_b2b_assigned(p):
    dados = D.foto('b2b_assigned')
    if dados is None:
        return {'blocos': [aguardando()]}
    andares = dados.get('andares') or []
    ops = ['Todos'] + [a['andar'] for a in andares]
    filtro = B.escolha(p.q, 'andar', ops, 'Todos')
    blocos = [B.nota(lido('b2b_assigned') + ' · B2B (Adidas_Pick_Cart) em Assigned, últimos 14 dias')]
    if not andares:
        return {'blocos': blocos + [B.aviso('Nenhuma tarefa B2B em Assigned agora.')]}
    blocos.append(B.cards([B.card(f'{a["andar"]} · {a.get("operadores", 0)} operador(es)', a.get('tarefas', 0), 'tarefas em Assigned',
                                  linhas=[f'Endereços {C.fmt(a.get("enderecos"))} · Peças {C.fmt(a.get("pecas"))} · Pç/end. '
                                          + (f'{a["pecas"] / a["enderecos"]:.1f}'.replace('.', ',') if a.get('enderecos') else '—')]) for a in andares], 220))
    linhas = []
    for g in [a for a in andares if filtro == 'Todos' or a['andar'] == filtro]:
        for t in g.get('lista') or []:
            linhas.append({'Andar': g['andar'], 'Tarefa': B.cel(t.get('tarefa'), mono=True), 'Origem': t.get('origem') or '—', 'Operador': t.get('usuario') or '—',
                           'Atribuída em': C.dia_hora(C.ler_utc(t.get('atribuida_em'))), 'Andares do picking': ', '.join(t.get('andares_picking') or []) or '—',
                           'Endereços': C.num(t.get('enderecos')), 'Peças': C.num(t.get('pecas'))})
    blocos += [B.titulo(f'{len(linhas)} tarefa(s) · {C.fmt(sum(l["Endereços"] for l in linhas))} endereços · {C.fmt(sum(l["Peças"] for l in linhas))} pç'),
               B.tabela(linhas, csv='b2b_assigned'),
               B.nota('Endereços = paradas físicas (várias linhas no mesmo endereço contam uma vez). Andar da tarefa = onde ela começa.')]
    return {'filtros': [B.f_seg('andar', ops, filtro)], 'blocos': blocos}


# ------------------------------------------------------------------ Multinível


def _rota(m):
    ands = [a for a in C.ANDARES if (m.get('andares') or {}).get(a)]
    return ' → '.join(x for x in [m.get('andar_origem')] + [a for a in ands if a != m.get('andar_origem')] if x)


@tela('multinivel', 'Multinível')
def t_multinivel(p):
    filtros, pc = pick_cart(p, 'multinivel')
    pm, alp = D.foto('para_montar') or {}, D.foto('para_montar_alpar') or {}
    lista = [m for m in pm.get('multinivel') or [] if m.get('tipo') == 'B2B'] + [m for m in alp.get('multinivel') or [] if m.get('tipo') == 'ALPAR']
    linhas = []
    for m in lista:
        ands = {a: x for a, x in (m.get('andares') or {}).items() if x}
        linha = {'Tipo': 'Alpar' if m.get('tipo') == 'ALPAR' else 'B2B', 'Tarefa': B.cel(m.get('tarefa'), mono=True), 'Andar origem': m.get('andar_origem'),
                 'Rota': _rota(m), 'Task group': m.get('grupo')}
        for a in C.ANDARES:
            linha[a] = f'{C.fmt(ands[a].get("pecas"))} pç · {ands[a].get("enderecos")} end.' if a in ands else '—'
        linha['Peças'] = sum(C.num(x.get('pecas')) for x in ands.values())
        linha['Endereços'] = sum(C.num(x.get('enderecos')) for x in ands.values())
        linhas.append(linha)
    nb = sum(1 for m in lista if m.get('tipo') == 'B2B')
    blocos = [B.secao('Pick carts com coleta em mais de um andar', *pc),
              B.secao(f'B2B e Alpar multinível para montar · {nb} B2B · {len(lista) - nb} Alpar · {C.fmt(sum(l["Peças"] for l in linhas))} pç',
                      B.tabela(linhas, csv='multinivel', vazio='Nenhuma tarefa B2B ou Alpar para montar com coleta em mais de um andar.'),
                      hora=f'lido às {C.hhmm(D.foto_quando("para_montar")) or C.hhmm(D.foto_quando("para_montar_alpar")) or "—"}')]
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ Liberadas E-com


def _grupo(t):
    import re
    t = t or ''
    if re.search('bulk', t, re.I):
        return 'Bulk'
    if re.search('by ?order', t, re.I):
        return 'BY ORDER'
    if re.search('multi', t, re.I):
        return 'Multi'
    return 'Single' if re.search('single', t, re.I) else 'Outro'


def _inicio_turno(esc):
    a = agora_local()
    ini = a.replace(hour=ESCALAS[esc]['inicio'], minute=ESCALAS[esc].get('ini_min', 0), second=0, microsecond=0)
    return ini if a >= ini else ini - timedelta(days=1)


def _pivo(regs, linhas_ord, cols_ord, total_linha='No turno'):
    """regs: (linha, coluna, valor) -> lista de dicionários com Total por linha e a linha de total."""
    m = {}
    for l, c, v in regs:
        m.setdefault(l, {}).setdefault(c, 0)
        m[l][c] += v
    out = []
    for l in linhas_ord:
        if l not in m:
            continue
        r = {'': l, **{c: int(m[l].get(c, 0)) for c in cols_ord}}
        r['Total'] = sum(r[c] for c in cols_ord)
        out.append(r)
    if out:
        tot = {'': total_linha, **{c: sum(r[c] for r in out) for c in cols_ord}}
        tot['Total'] = sum(tot[c] for c in cols_ord)
        out.append({k: (B.cel(v, forte=True) if k else v) for k, v in tot.items()})
    return out


@tela('liberadas', 'Liberadas E-com', cada=60)
def t_liberadas(p):
    esc = p.esc
    horas = ESCALAS[esc]['horas']
    blocos = []
    # ---- tarefas liberadas por hora
    d = D.foto('ecom_ready')
    sec = []
    if d is None:
        sec.append(aguardando('o coletor (lista das WRPICK do E-commerce no Para montar)'))
    else:
        ini = _inicio_turno(esc)
        ini_k, fim_k = ini.strftime('%Y-%m-%dT%H'), (ini + timedelta(hours=len(horas))).strftime('%Y-%m-%dT%H')
        cel, hs = {}, set()
        for k, c in (d.get('coortes') or {}).items():
            h, a = (k.split('|') + [''])[:2]
            if not ini_k <= h < fim_k:
                continue
            hs.add(h)
            x = cel.setdefault(a, {}).setdefault(h, {'caiu': 0, 'pc': 0})
            x['caiu'] += C.num(c.get('caiu'))
            x['pc'] += C.num(c.get('pc'))
        if not cel:
            sec.append(B.nota('Nenhuma tarefa do E-commerce liberada neste turno ainda.'))
        else:
            linhas = []
            for a in C.ANDARES + sorted(set(cel) - set(C.ANDARES)):
                if a not in cel:
                    continue
                l = {'Andar': a}
                for h in sorted(hs):
                    x = cel[a].get(h)
                    l[h[11:13] + 'h'] = f'{C.fmt(x["caiu"])} ({C.fmt(x["pc"])} pç)' if x and x['caiu'] else '—'
                l['No turno'] = B.cel(f'{C.fmt(sum(x["caiu"] for x in cel[a].values()))} ({C.fmt(sum(x["pc"] for x in cel[a].values()))} pç)', forte=True)
                linhas.append(l)
            sec += [B.tabela(linhas, csv='liberadas'), B.nota('Tarefas (e peças) liberadas em cada hora, em cada andar. A hora é a da liberação no banco.')]
        libs = [x for x in d.get('liberacoes') or [] if (C.ler_data(x.get('em')) or ini) >= ini][-8:][::-1]
        if libs:
            sec.append(B.titulo('Liberações', f'{d.get("min_aviso") or 10}+ tarefas de uma vez num andar'))
            sec.append(B.lista([B.item(f'{C.hhmm(x.get("em"))} · {x.get("andar")} · {C.fmt(x.get("tarefas"))} tarefas · {C.fmt(x.get("pecas"))} pç',
                                       x.get('texto') or '') for x in libs]))
    blocos.append(B.secao('Tarefas liberadas por hora', *sec))

    # ---- peças do turno por tipo
    x = D.foto('extras_ecom') or {}
    c = x.get('criterios')
    sec = []
    filtros = []
    if not c:
        sec.append(aguardando('o coletor (conta as tarefas por tipo a cada 15 min)'))
    else:
        tem_pecas = isinstance(c.get('linhas'), list)
        do_crit = c['linhas'] if tem_pecas else [[t, '—', h, n, 0] for t, v in (c.get('por_tipo') or {}).items() for h, n in (v.get('por_hora') or {}).items()]
        byo = x.get('byorder') or {}
        bip = ([['BY ORDER', k.split('|')[0], k.split('|')[1], 1, pc] for k, pc in (byo.get('por_andar_hora') or {}).items()] if byo.get('por_andar_hora')
               else [['BY ORDER', '—', h, 1, pc] for h, pc in (byo.get('por_hora') or {}).items()])
        bip += [['Bulk', '—', h, 1, pc] for h, pc in ((x.get('bulk') or {}).get('por_hora') or {}).items()]
        brutas = [l for l in do_crit if _grupo(l[0]) not in ('BY ORDER', 'Bulk')] + ([l for l in bip if C.num(l[4]) > 0] if tem_pecas else [])
        if not brutas:
            sec.append(B.nota(f'O banco não tem o Picking task criteria nas {C.fmt(c.get("sem_criterio"))} WRPICK montadas no turno.' if c.get('sem_criterio')
                              else 'Nenhuma tarefa do E-commerce montada neste turno ainda.'))
        else:
            regs = [{'grupo': _grupo(l[0]), 'andar': l[1], 'hora': l[2], 'v': C.num(l[4] if tem_pecas else l[3]), 'pc': C.num(l[4])} for l in brutas]
            andares = [a for a in C.ANDARES if any(r['andar'] == a for r in regs)]
            sel = B.escolha(p.q, 'andar', ['Todos'] + andares, 'Todos')
            filtros = [B.f_seg('andar', ['Todos'] + andares, sel)]
            base = regs if sel == 'Todos' else [r for r in regs if r['andar'] == sel and r['grupo'] != 'Bulk']
            ordem = [g for g in ['Multi', 'Single', 'BY ORDER', 'Bulk', 'Outro'] if any(r['grupo'] == g for r in base)]
            tab = _pivo([(r['hora'], r['grupo'], r['v']) for r in base], [h for h in horas], ordem)
            for r in tab:
                r[''] = r[''] + 'h' if r[''] != 'No turno' else r['']
            tot = tab[-1] if tab else {}
            sec.append(B.nota(' · '.join(f'**{(tot.get(g) or {}).get("v", 0)}**{" pç" if tem_pecas else ""} {g}' for g in ordem) + (f' · no {sel}' if sel != 'Todos' else '')))
            sec.append(B.tabela([{('Hora' if k == '' else k): v for k, v in r.items()} for r in tab], csv='ecom_por_tipo'))
            if tem_pecas:
                pa = _pivo([(r['andar'], r['grupo'], r['pc']) for r in regs if r['grupo'] != 'Bulk' and r['andar'] != '—'],
                           C.ANDARES + sorted({r['andar'] for r in regs} - set(C.ANDARES) - {'—'}),
                           [g for g in ['Multi', 'Single', 'BY ORDER', 'Outro'] if any(r['grupo'] == g and r['andar'] != '—' for r in regs)], 'Total')
                if pa:
                    sec.append(B.tabela([{('Andar' if k == '' else k): v for k, v in r.items()} for r in pa], titulo='Por andar · no turno'))
            sec.append(B.nota(('Peças bipadas no turno, pela hora e pelo andar do bip. Multi e Single pelo criteria da WRPICK de cada peça; BY ORDER e Bulk '
                               'são os mesmos números dos painéis deles; o Bulk não é do mezanino e fica fora do andar.' if tem_pecas
                               else 'Quantidade de tarefas pela hora em que foram concluídas.')
                              + (f' {C.fmt(c["sem_criterio"])} sem criteria não entram.' if c.get('sem_criterio') else '')
                              + (f' Atualizado {C.hhmm(c.get("atualizado_em"))}.' if c.get('atualizado_em') else '')))
    blocos.append(B.secao('Peças do turno por tipo', *sec))
    return {'filtros': filtros, 'blocos': blocos}

