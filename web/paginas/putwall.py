# -*- coding: utf-8 -*-
"""Putwall: Consolidação, WRPICK Ready e Rastreio de tote (totes de batch e tote avulso)."""
from painel import calculos as C
from painel import servico
from painel import teste_consolidacao as T
from painel.manhattan.consolidacao import testar_batch
from painel.manhattan.consultas import agora_local
from painel.servicos import ciclos

from .. import blocos as B
from .. import dados as D
from . import aguardando, lido, tela

# ------------------------------------------------------------------ Consolidação

SIT = {'consolidacao': ('Em consolidação', 'roxo'), 'pronta': ('Pronta para consolidação', 'ok'),
       'a_caminho': ('A caminho do FLW', 'aviso'), 'picking': ('Picking', '')}
EST_TOTE = {'consolidacao': 'Em consolidação', 'flw': 'No FLW', 'a_caminho': 'A caminho', 'picking': 'Em separação'}


def _hm(t):
    return t[11:16] if t else '—'


def _dm(t):
    return f'{t[8:10]}/{t[5:7]} {t[11:16]}' if t else '—'


def _dur(m):
    return '' if m is None else (f'{m} min' if m < 60 else f'{m // 60}h{m % 60:02d}')


@tela('consolidacao', 'Consolidação')
def t_consolidacao(p):
    ops = [('Todos', 'Todos')] + [(k, v[0]) for k, v in SIT.items()]
    filtro = B.escolha(p.q, 'situacao', ops, 'Todos')
    busca = p.get('busca')[:200].strip().upper()
    filtros = [B.f_seg('situacao', ops, filtro), B.f_busca('busca', busca, 'Batch, FLW, pick cart ou tote')]
    dados = D.foto('consolidacao')
    if dados is None:
        return {'filtros': filtros, 'blocos': [aguardando()]}
    lista = dados.get('batches') or []
    conta = dados.get('contagem') or {}
    blocos = [B.kpis([B.kpi(nome, conta.get(k, 0), tom=tom) for k, (nome, tom) in SIT.items()]),
              B.nota(f'Batches das últimas {dados.get("janela_h", "—")} h · {lido("consolidacao")}')]
    q = busca
    vis = [b for b in lista if (filtro == 'Todos' or b.get('situacao') == filtro) and
           (not q or q in b['batch'].upper() or any(q in c.upper() for c in b.get('carrinhos') or []) or
            any(q in c['local'].upper() for c in b.get('flws') or []) or any(q in t['tote'].upper() for t in b.get('lista_totes') or []))]
    if not vis:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso('Nenhum batch com esse filtro.' if lista else 'Nenhum batch nas últimas horas.')]}
    cards = []
    for b in vis:
        nome, tom = SIT.get(b.get('situacao'), SIT['picking'])
        idade = C.tempo_desde(b.get('batch_desde'), utc=False)
        tot = b.get('totes') or 0
        s = b.get('situacao')
        if s == 'picking':
            det = f'{b.get("tarefas_abertas")} tarefa(s) aberta(s)' + (f' · {b["em_separacao"]} tote(s) em separação' if b.get('em_separacao') else '')
        elif s == 'a_caminho':
            det = f'Picking concluído · faltam {b.get("a_caminho")} tote(s) chegar ao FLW'
        elif s == 'pronta':
            esp = C.idade_min(b.get('pronta_em'))
            det = (f'Todos no FLW desde {_hm(b.get("pronta_em"))}' if b.get('pronta_em') else 'Todos no FLW') + (f' · esperando há {_dur(int(esp))}' if esp is not None else '')
        else:
            det = f'PACK desde {_hm(b.get("consolidacao_em"))}'
        flws = b.get('flws') or []
        cards.append(B.card(f'`{b["batch"]}`', '', nome, tom=tom, extra=idade['texto'] if idade else '', linhas=[
            f'Tarefas {b.get("tarefas", 0) - b.get("tarefas_abertas", 0)}/{b.get("tarefas", 0)} concluídas · Peças {C.fmt(b.get("pecas"))}', det],
            chips=[B.chip(f'{c["local"]}' + (f' · {c["totes"]}' if len(flws) > 1 else '')) for c in flws],
            blocos=[B.progresso(b.get('no_flw', 0) / tot * 100 if tot else 0, f'Totes no FLW **{b.get("no_flw", 0)}/{tot}**'),
                    B.detalhes(f'{tot} tote(s) e {b.get("tarefas", 0)} tarefa(s)',
                               B.tabela([{'Tote': B.cel(t['tote'], mono=True), 'Situação': EST_TOTE.get(t.get('estado'), t.get('estado')),
                                          'Tarefa': ', '.join(t.get('tarefas') or []), 'Carrinho': ', '.join(t.get('carrinhos') or []),
                                          'Último pick': _dm(t.get('ultimo_pick')), 'FLW': f'{t["flw_local"]} {_hm(t.get("flw_em")) if t.get("flw_em") else ""}'.strip() if t.get('flw_local') else '—',
                                          'PACK': f'{t["pack"]} {_hm(t.get("pack_em"))}' if t.get('pack') else '—'} for t in b.get('lista_totes') or []], compacta=True),
                               B.tabela([{'Tarefa': B.cel(t['tarefa'], mono=True), 'Status': t.get('status'), 'Pick cart': t.get('carrinho') or '—',
                                          'Picker': t.get('usuario') or '—', 'Andar': t.get('andar')} for t in b.get('lista_tarefas') or []], compacta=True),
                               id='cons-' + b['batch'])]))
    blocos += [B.cards(cards, 340),
               B.nota('Pronta para consolidação = todas as tarefas do batch concluídas e todos os totes no FLW (Current Location da oLPN do tote em FLW*). '
                      'Em consolidação = apareceu a tarefa PACK* do tote. Batches EXMONO/EXMULT ficam de fora.')]
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ Teste de consolidação de batch


@tela('teste-consolidacao', 'Teste de consolidação de batch', cada=60, coletor=False)
def t_teste_consolidacao(p):
    lista = T.batches(D.foto('consolidacao'))
    outro = p.get('busca')[:60].strip().upper()
    escolhido = B.escolha(p.q, 'batch', lista, lista[0] if lista else '')
    batch = outro or escolhido
    filtros = ([B.f_select('batch', lista, escolhido, 'Batch')] if lista else []) + [B.f_busca('busca', outro, 'Ou digite outro batch')]
    blocos = [B.nota(T.NOTA)]
    if not batch:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso('Digite um batch.')]}
    try:
        r = testar_batch(batch)
    except Exception as e:  # noqa: BLE001
        return {'filtros': filtros, 'blocos': blocos + [B.aviso(f'Erro ao consultar o banco: {e}', 'ruim')]}
    if not r:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso(T.nao_achou(batch), 'aviso')]}
    nome, tom = SIT[r['batch']['situacao']]
    blocos.append(B.kpis([B.kpi('Situação do batch', nome, sub=batch, tom=tom), B.kpi('Totes', r['totes']), B.kpi('No FLW pela query', r['no_flw']),
                          B.kpi('Local trocado', r['trocados'], dica='A query voltou um local diferente do da chegada'),
                          B.kpi('Sem Current Location', r['sem_local'], tom='aviso' if r['sem_local'] else '')]))
    if r['codigo_interno']:
        blocos.append(B.aviso(T.COD_INTERNO, 'ruim'))
    blocos.append(B.secao(f'Totes do batch `{batch}`', B.tabela(T.tabela(r, EST_TOTE), csv=f'teste_consolidacao_{batch}', mono=('Tote', 'oLPN'),
                                                               tom_linha=lambda l: 'aviso' if l['Trocou'] else ''), hora=f'banco · {C.hhmm(r["lido_em"])}'))
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ WRPICK Ready

FILTROS_WR = [('ready', 'Em Ready'), ('paradas', 'Paradas'), ('held', 'Em Held'), ('voltaram', 'Voltaram p/ Ready'), ('todas', 'Todas')]


@tela('wrready', 'WRPICK Ready')
def t_wr_ready(p):
    f = B.escolha(p.q, 'situacao', FILTROS_WR, 'ready')
    andar = B.escolha(p.q, 'andar', ['Todos'] + C.ANDARES, 'Todos')
    busca = p.get('busca')[:300]
    filtros = [B.f_seg('situacao', FILTROS_WR, f), B.f_seg('andar', ['Todos'] + C.ANDARES, andar), B.f_busca('busca', busca, 'WRPICK ou batch')]
    if D.foto('resource_batch') is None:
        return {'filtros': filtros, 'blocos': [aguardando()]}
    held = D.foto('para_montar_held')
    agora = agora_local()
    todas = []
    for tarefa, r in ciclos.wr_ciclo().items():
        d = C.ler_data(r['desde'])
        m = max(0, int((agora - d).total_seconds() // 60)) if d else 0
        todas.append({'tarefa': tarefa, **r, 'min': m, 'parada': r['status'] == 'Ready' and m >= ciclos.PARADA_MIN})
    conta = {'ready': sum(x['status'] == 'Ready' for x in todas), 'paradas': sum(x['parada'] for x in todas),
             'held': sum(x['status'] == 'Held' for x in todas), 'voltaram': sum(x['status'] == 'Ready' and x.get('voltas', 0) > 0 for x in todas),
             'todas': len(todas)}
    blocos = [B.kpis([B.kpi(r, conta[k], tom='ruim' if k == 'paradas' and conta[k] else '') for k, r in FILTROS_WR]),
              B.nota(f'{lido("resource_batch")} · parada = em Ready há {ciclos.PARADA_MIN} min ou mais sem mudar de status (aparece marcada na tela Batchs) '
                     '· histórico gravado no servidor (últimas 24 h)')]
    if held is not None and not isinstance(held.get('wrpick'), list):
        blocos.append(B.aviso('A lista das WRPICK em Held não veio: uma WRPICK que some aparece como "Saiu" e, se voltar pra Ready, conta como volta.', 'aviso'))
    termo = C.termos(busca)
    lista = [x for x in todas if
             (f != 'ready' or x['status'] == 'Ready') and (f != 'paradas' or x['parada']) and (f != 'held' or x['status'] == 'Held') and
             (f != 'voltaram' or (x['status'] == 'Ready' and x.get('voltas', 0) > 0)) and (andar == 'Todos' or x.get('andar') == andar) and
             (not termo or C.bate(x['tarefa'], termo) or any(C.bate(b, termo) for b in x.get('batches') or []))]
    lista.sort(key=lambda x: (not x['parada'], -x['min'], x['tarefa']))
    dur = lambda m: f'{m // 60}h{m % 60:02d}' if m >= 60 else f'{m} min'  # noqa: E731
    linhas = [{'Parada': 'parada' if x['parada'] else '', 'Tarefa': B.cel(x['tarefa'], mono=True), 'Tipo': x.get('tipo') or '', 'Andar': x.get('andar') or '—',
               'Batch': ', '.join(x.get('batches') or []) or '—', 'Status agora': f'{x["status"]} · há {dur(x["min"])}',
               'Ciclo': ' → '.join(f'{h["s"]} {C.hhmm(h["em"])}' for h in x.get('hist') or []) + (f'  ({x["voltas"]}× voltou pra Ready)' if x.get('voltas') else '')}
              for x in lista]
    blocos.append(B.tabela(linhas, csv='wrpick_ready', vazio='Nenhuma WRPICK com esse filtro.', tom_linha=lambda l: 'ruim' if l['Parada'] else ''))
    return {'filtros': filtros, 'blocos': blocos}


# ------------------------------------------------------------------ Rastreio de tote

ESTADOS = {'a_caminho': 'A caminho', 'em_separacao': 'Em separação', 'aguardando': 'Aguardando', 'putwall': 'No putwall', 'sem_pick': 'Saiu sem pick'}
TOM_EST = {'a_caminho': 'aviso', 'putwall': 'ok', 'sem_pick': 'ruim'}
ROT_AVULSO = {'putwall': 'No putwall', 'a_caminho': 'A caminho', 'sem_registro': 'Sem registro'}
FASE = {'MakePickCart': 'carrinho montado', 'Pick': 'em separação'}


def _quando(iso):
    d = C.ler_data(iso)
    if not d:
        return '—'
    return d.strftime('%H:%M') if d.date() == agora_local().date() else d.strftime('%d/%m %H:%M')


def _ha(iso):
    d = C.ler_data(iso)
    if not d:
        return ''
    m = round((agora_local() - d).total_seconds() / 60)
    return 'agora' if m < 1 else (f'há {m} min' if m < 60 else f'há {m // 60}h{m % 60:02d}')


def _de_batch(p, filtro, termo):
    tb = D.foto('totes_batch')
    if tb is None:
        return [aguardando()]
    blocos = [B.nota('Totes T* das tarefas com resource batch, acompanhados pelo coletor até chegar no putwall · ' + lido('totes_batch'))]
    if tb.get('erro'):
        blocos.append(B.aviso(f'Última leitura do banco: {tb["erro"]}', 'ruim'))
    todos = tb.get('totes') or []
    conta = {k: sum(1 for e in todos if e.get('estado') == k) for k in ESTADOS}
    blocos.append(B.kpis([B.kpi('Todos', len(todos))] + [B.kpi(r, conta[k], tom=TOM_EST.get(k, '') if conta[k] else '') for k, r in ESTADOS.items()]))
    lista = [e for e in todos if (filtro == 'Todas' or e.get('estado') == filtro) and
             (not termo or any(C.bate(v, termo) for v in [e.get('tote'), e.get('tarefa'), e.get('carrinho'), e.get('separador'), e.get('target')]
                               + list(e.get('batches') or [])))]
    linhas = []
    for e in lista:
        sit = ESTADOS.get(e.get('estado'), e.get('estado'))
        if e.get('estado') == 'putwall' and e.get('chegada'):
            sit += f' · chegou{" em " + e["local_chegada"] if e.get("local_chegada") else ""} às {_quando(e["chegada"])} ({_ha(e["chegada"])})'
        elif e.get('estado') == 'a_caminho' and e.get('ultimo_pick'):
            sit += f' · último pick {_quando(e["ultimo_pick"])} ({_ha(e["ultimo_pick"])})'
        put = (f'{e["target"]} · {e.get("usuario_putwall") or ""} · {e.get("tarefa_putwall") or ""} {_quando(e.get("hora_putwall"))}' if e.get('target')
               else ('chegou, sem tarefa OBPW ainda' if e.get('estado') == 'putwall' else '—'))
        linhas.append({'Tote': B.cel(e.get('tote'), mono=True), 'Situação': B.cel(sit, TOM_EST.get(e.get('estado'), '')), 'Putwall (target · usuário)': put,
                       'Tarefa · andar · carrinho': f'{e.get("tarefa")} · {e.get("andar") or "—"}' + (f' · {e["carrinho"]}' if e.get('carrinho') else '')
                       + f' · {e.get("status_tarefa") if e.get("aberta") else "tarefa fechada"}',
                       'Batch': ', '.join(e.get('batches') or []), 'Separador': e.get('separador') or '—', 'Picks': e.get('picks') or 0})
    blocos += [B.titulo(f'{len(lista)} tote(s)', ESTADOS.get(filtro, 'todas as situações')),
               B.tabela(linhas, csv='totes_batch', vazio='Nenhum tote nesse filtro.')]
    return blocos


def _avulso(p):
    totes = C.termos(p.get('totes'))[:100]
    try:
        horas = max(1, min(72, int(p.get('horas') or 12)))
    except ValueError:
        horas = 12
    form = B.form([B.campo('hidden', 'aba', valor='avulso'),
                   B.campo('search', 'totes', 'Totes (vários: espaço ou vírgula)', ' '.join(totes), placeholder='Bipe ou cole os totes'),
                   B.campo('number', 'horas', 'Últimas horas', horas, min=1, max=72)], botoes=[('', 'Rastrear', True)])
    blocos = [B.secao('Tote avulso', form, sub='Busca no Activity Tracking e nas OBPW* (target FLW*) se o tote chegou no putwall. Consulta o banco na hora.')]
    if not totes:
        return blocos
    try:
        r = servico.buscar_totes(' '.join(totes), horas)
    except servico.ErroEntrada as e:
        return blocos + [B.aviso(str(e), 'ruim')]
    except Exception as e:  # noqa: BLE001
        return blocos + [B.aviso(f'Erro ao consultar o banco: {e}', 'ruim')]
    res = {d['tote']: d for d in (r or {}).get('totes') or []}
    ordem = {'a_caminho': 0, 'sem_registro': 1, 'putwall': 2}
    linhas, hist = [], []
    for i, t in sorted(enumerate(totes), key=lambda x: (ordem.get((res.get(x[1]) or {}).get('status'), 1), x[0])):
        d = res.get(t) or {}
        st_ = ROT_AVULSO.get(d.get('status'), d.get('status') or '—')
        if d.get('status') == 'putwall' and d.get('chegada'):
            st_ += f' · {"em " + d["local_chegada"] + " " if d.get("local_chegada") else ""}às {_quando(d["chegada"])} ({_ha(d["chegada"])})'
        elif d.get('status') == 'a_caminho' and FASE.get((d.get('ultimo') or {}).get('tipo')):
            st_ += ' · ' + FASE[d['ultimo']['tipo']]
        u, pw = d.get('ultimo') or {}, d.get('putwall') or {}
        linhas.append({'Tote': B.cel(t, mono=True), 'Status': B.cel(st_, TOM_EST.get(d.get('status'), '')),
                       'Putwall (target · usuário)': f'{pw.get("target")} · {pw.get("usuario")} · {pw.get("tarefa")} {_quando(pw.get("hora"))}' if pw else '—',
                       'Último movimento': (f'{_quando(u.get("hora"))} {_ha(u.get("hora"))} · {u.get("usuario") or ""} · '
                                            + ' · '.join(x for x in (u.get('tipo'), u.get('transacao')) if x) + (f' → {u["destino"]}' if u.get('destino') else '')) if u else '—',
                       'Registros': d.get('registros', '')})
        if d.get('historico'):
            hist.append(B.detalhes(f'Histórico de {t}' + (f' · {len(d["historico"])} mais recentes de {d["registros"]}' if d.get('registros', 0) > len(d['historico']) else ''),
                                   B.tabela([{'Quando': _quando(h.get('hora')), 'Usuário': h.get('usuario'), 'Movimento': ' · '.join(x for x in (h.get('tipo'), h.get('transacao')) if x),
                                              'Origem': h.get('origem'), 'Destino': h.get('destino'), 'Tarefa': h.get('tarefa'), 'Qtd': h.get('quantidade')}
                                             for h in d['historico']], compacta=True), id='hist-' + t))
    return blocos + [B.nota(f'Banco consultado às {agora_local().strftime("%H:%M:%S")} · últimas {horas} h'), B.tabela(linhas, csv='rastreio_totes')] + hist


@tela('rastreio', 'Rastreio de tote')
def t_rastreio(p):
    aba = B.escolha(p.q, 'aba', [('batch', 'Totes de batch → putwall'), ('avulso', 'Tote avulso')], 'batch')
    filtros = [B.f_seg('aba', [('batch', 'Totes de batch → putwall'), ('avulso', 'Tote avulso')], aba, recarrega=True)]
    if aba == 'avulso':
        return {'filtros': filtros, 'blocos': _avulso(p), 'cada': 0}
    ops = [('Todas', 'Todas')] + list(ESTADOS.items())
    filtro = B.escolha(p.q, 'situacao', ops, 'Todas')
    busca = p.get('busca')[:300]
    filtros += [B.f_seg('situacao', ops, filtro), B.f_busca('busca', busca, 'Tote, tarefa, batch, carrinho…')]
    return {'filtros': filtros, 'blocos': _de_batch(p, filtro, C.termos(busca))}


