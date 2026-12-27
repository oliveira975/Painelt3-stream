# -*- coding: utf-8 -*-
"""Notificações: as situações que pedem atenção agora, calculadas das fotos do coletor. Usado pelo Streamlit
(paginas/notificacoes.py) e pela web: coletor, caixas abaixo de 50%, batch mais antigo, andar sem tarefa, sem tela,
tela acabando, picker lento com pick cart, carrinho multinível, pick cart trocado, WRPICK parada e consolidação pronta."""
import re

from painel import calculos as C
from painel import servico
from painel.manhattan.consultas import agora_local
from painel.servicos import ciclos

GRUPOS = {'Coletor / caixas': ('agente', 'caixa'), 'Andar sem tarefa': ('andar',), 'Tela': ('tela', 'acaba'),
          'Pickers': ('cart', 'multi'), 'Batch / carrinho': ('batch', 'troca', 'parada'), 'Consolidação': ('cons',)}


def situacoes(est, f, quando, coletor):
    """Lista de {tipo, titulo, texto, andar, divisao}. est = estado do turno, f = fotos do coletor,
    quando(chave) = hora da foto, coletor = (ok, texto, aviso)."""
    agora = agora_local()
    tarefas = est.get('tarefas') or {}
    r = []

    def add(tipo, titulo, texto, andar='', divisao=''):
        r.append({'tipo': tipo, 'titulo': titulo, 'texto': texto, 'andar': andar, 'divisao': divisao})

    ok, texto, aviso = coletor
    if aviso or not ok:
        add('agente', 'Coletor do banco', aviso or texto)

    idade = lambda iso: 999 if C.idade_min(iso) is None else C.idade_min(iso)  # noqa: E731
    fresco = lambda iso: idade(iso) < 15  # noqa: E731
    cs = f.get('container_size')
    if cs and fresco(quando('container_size')):
        for e in servico.estoque():
            if not e.get('andar'):
                continue
            pede = C.caixas_do_andar(cs, e['andar'])
            for t, p in pede.items():
                tem = (e.get('caixas') or {}).get(t)
                if tem is not None and p > 0 and tem < p * C.LIMITE_CAIXA:
                    add('caixa', f'{e["andar"]}: caixa {C.nome_caixa(t)} abaixo de 50% ({e["nome"]})',
                        f'O Container size pede {C.fmt(p)} caixas {C.nome_caixa(t)} no {e["andar"]} e tem {C.fmt(tem)}. Faltam {C.fmt(p - tem)}.', e['andar'])

    rb = f.get('resource_batch')
    if rb and fresco(quando('resource_batch')):
        itens = sorted([(a.get('andar'), t, d) for a in rb.get('andares') or [] for t in a.get('lista') or []
                        for d in [min([x.get('desde') for x in (t.get('batch_tempo') or {}).values() if x and x.get('desde')], default=None)] if d],
                       key=lambda x: x[2])
        if itens:
            andar, t, d = itens[0]
            i = C.tempo_desde(d)
            vistos = []
            for x in itens:
                if x[0] not in [v[0] for v in vistos]:
                    vistos.append(x)
            add('batch', f'{andar}: andar com os batches mais antigos', f'Batch mais antigo criado às {C.hhmm(d)} (há {i["texto"] if i else "—"}).'
                + (' Depois: ' + ', '.join(f'{k + 2}º {v[0]} {C.hhmm(v[2])}' for k, v in enumerate(vistos[1:])) + '.' if len(vistos) > 1 else ''), andar)
            add('batch', f'Batch mais antigo: {t.get("carrinho") or "sem carrinho"} · {andar}',
                f'Carrinho {t.get("carrinho") or "—"}, andar {andar}, current user {t.get("usuario") or "—"}, tarefa {t.get("tarefa")}.', andar)

    if not est.get('tarefasAtualizado') or not fresco(est.get('tarefasAtualizado')):
        return r
    n = lambda tipo, a: C.num(((tarefas.get(tipo) or {}).get(a) or {}).get('tarefas'))  # noqa: E731
    tem = lambda tipo, a: a in (tarefas.get(tipo) or {})  # noqa: E731
    for a in C.ANDARES:
        if tem('B2B', a) and n('B2B', a) == 0:
            add('andar', f'B2B acabou no {a}', f'Nenhuma tarefa B2B para montar no {a}.', a, C.DIV_ANDAR[a])
        if (tem('B2C', a) or tem('PP', a)) and n('B2C', a) + n('PP', a) == 0:
            add('andar', f'E-commerce acabou no {a}', f'Nenhuma tarefa B2C nem PP para montar no {a}.', a, 'ECOM')

    producao, _ = C.producao_do_turno(est, f)
    qtd = C.tarefas_montar(tarefas)
    prog = C.em_progresso_div(f.get('em_progresso'))
    montar = C.para_montar(tarefas, f.get('para_montar_byorder'))
    metas = est.get('meta') or {}
    for d in C.DIVS:
        feito = sum(C.num(v) for v in (producao.get(d) or {}).values())
        meta = C.num(metas.get(d))
        if qtd[d] <= C.LIMITE_TELA[d]:
            p = prog[d]
            add('tela', f'{C.NOME[d]} sem tela', f'Nenhuma tarefa para montar. Em progresso: {C.fmt(p["total"])} peças em {int(p["tarefas"])} tarefa(s). '
                + ('Sem meta definida.' if not meta else (f'Falta para a meta: {C.fmt(meta - feito)} peças.' if meta > feito else 'A meta já foi batida.')), divisao=d)
            continue
        disp = montar[d]['total'] + prog[d]['total']
        ops, _ = C.operadores_agora(est.get('meiaHora') or {}, d, agora)
        ritmo = ops * C.TAXA_PADRAO[d]
        if ritmo > 0 and disp > 0 and disp / ritmo * 60 < 30:
            add('acaba', f'{C.NOME[d]}: tela acaba em ~{max(1, round(disp / ritmo * 60))} min',
                f'Disponível {C.fmt(disp)} peças (para montar {C.fmt(montar[d]["total"])} + em progresso {C.fmt(prog[d]["total"])}) para {ops} operadores '
                f'no ritmo de {C.TAXA_PADRAO[d]} peças/h.', divisao=d)

    mh = est.get('manhattanHora') or {}
    for c in (f.get('pick_cart') or {}).get('lista') or []:
        i = C.tempo_desde((c.get('tempo') or {}).get('desde'))
        if c.get('status') != 'In Progress' or not c.get('usuario') or not i or i['min'] <= 60:
            continue
        melhor = None
        for d, ops in mh.items():
            hs = [C.num(v) for v in ((ops or {}).get(c['usuario']) or {}).values() if C.num(v) > 0]
            if hs and (not melhor or sum(hs) > melhor[1]):
                melhor = (d, sum(hs), len(hs))
        if not melhor or melhor[0] not in C.TAXA_PADRAO:
            continue
        pph = melhor[1] / melhor[2]
        if pph < C.TAXA_PADRAO[melhor[0]]:
            add('cart', f'{c["usuario"]}: pick cart há {C.duracao(i["min"] / 60)}',
                f'{c.get("carrinho") or "Carrinho"} ({c.get("tarefa")}, {c.get("andar") or "—"}) sem atualizar desde {C.hhmm(i["quando"].isoformat())}. '
                f'{C.NOME[melhor[0]]}: {C.fmt(pph)} peças/h no turno, abaixo do padrão de {C.TAXA_PADRAO[melhor[0]]}.', c.get('andar') or '')

    lados = (f.get('em_progresso') or {}).get('lados') or {}
    multi, por_op = {}, {}
    for lado, x in lados.items():
        for t in (x or {}).get('lista') or []:
            if not t.get('tarefa'):
                continue
            m = multi.setdefault(t['tarefa'], {**t, 'andares': [], 'pecas': 0, 'faltam': 0})
            m['andares'] = list(dict.fromkeys(m['andares'] + list(t.get('andares') or [])))
            m['pecas'] += C.num(t.get('pecas'))
            m['faltam'] += C.num(t.get('faltam'))
            if t.get('usuario'):
                mo = re.match(r'^(M[123T])', str(t.get('origem') or ''), re.I)
                por_op.setdefault(t['usuario'], []).append({**t, 'div': C.LADO_DIV.get(lado), 'andar': mo.group(1).upper() if mo else (t.get('andares') or [''])[0]})
    for t in multi.values():
        if len(t['andares']) < 2:
            continue
        ori = str(t.get('origem') or '')[:2]
        rota = ([ori] if ori in t['andares'] else []) + [a for a in C.ORDEM_BYORDER if a != ori and a in t['andares']]
        add('multi', f'{t.get("usuario") or "Alguém"} iniciou carrinho multinível {" → ".join(rota)}',
            f'{t.get("carrinho") or "Carrinho"} ({t["tarefa"]}): {C.fmt(t["pecas"])} peças, faltam {C.fmt(t["faltam"])}.', ori if ori in t['andares'] else '')
    for op, l in por_op.items():
        if len(l) < 2:
            continue
        l.sort(key=lambda t: (str(C.ler_utc(t.get('atribuida_em')) or ''), str(t.get('tarefa'))))
        nova = l[-1]
        desc = lambda t: f'{t.get("carrinho") or "sem carrinho"} ({t.get("tarefa")}, {t.get("andar") or "—"})'  # noqa: E731
        for velha in l[:-1]:
            add('troca', f'{op} começou outro pick cart', f'Deixou {desc(velha)} em progresso com {C.fmt(velha.get("faltam"))} peças faltando e começou {desc(nova)}. '
                + (f'Na mesma divisão ({C.NOME.get(nova["div"], nova["div"])}).' if velha['div'] == nova['div']
                   else f'Saiu de {C.NOME.get(velha["div"], velha["div"])} e foi para {C.NOME.get(nova["div"], nova["div"])}.'), nova['andar'], nova['div'])

    for tarefa, x in ciclos.wr_ciclo().items():
        m = ciclos.parada_em_ready(tarefa)
        if m:
            add('parada', f'{tarefa} parada em Ready há {C.duracao(m / 60)}', f'Andar {x.get("andar") or "—"} · batch {", ".join(x.get("batches") or []) or "—"}.', x.get('andar') or '')

    for b in (f.get('consolidacao') or {}).get('batches') or []:
        if b.get('situacao') == 'pronta' and idade(b.get('pronta_em')) <= 30:
            add('cons', f'Batch {b["batch"]} pronto para consolidação', f'Todos os {b.get("totes")} totes no FLW desde {str(b.get("pronta_em"))[11:16]}: '
                + ', '.join(c['local'] for c in b.get('flws') or []) + '.')
    return r
