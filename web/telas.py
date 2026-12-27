# -*- coding: utf-8 -*-
"""Dados de cada tela da web (o que o template desenha). As contas são as mesmas do Streamlit: painel/visao.py e
painel/batchs.py."""
from markupsafe import Markup

from painel import batchs as B
from painel import calculos as C
from painel import servico
from painel import disponivel_html
from painel import visao as V
from painel.servicos import ciclos

from . import dados as D
from . import svg

# ------------------------------------------------------------------ Visão geral


def visao(esc):
    est = D.estado(esc)
    f = D.fotos(esc)
    f['tarefas'] = est.get('tarefas') or {}
    horas = D.horas(esc)
    producao, fonte = C.producao_do_turno(est, f)
    resumo = V.resumo(esc, est, producao, horas, D.peso(esc))
    for r in resumo:
        r['cor'] = C.COR[r['d']]
        r['grafico'] = svg.barras_hora(horas, r['por_hora'], r['meta_hora'] if r['meta'] else None, r['cor'])
    x = V.extras_do_turno(est, f)
    meta_by = C.num((est.get('metaExtra') or {}).get('BYORDER'))
    tem_disp = bool(f['tarefas']) or bool(f.get('em_progresso'))
    disp = C.disponivel(resumo, f, meta_by) if tem_disp else []
    prio = D.guardado('prioridades_resumo', servico.prioridades_resumo)
    ands_prio = [a for a in prio['andares'] if a['total'] > 0]
    cs = f.get('container_size')
    perdas = V.sem_tela(est, producao, horas)
    feito_by = C.num(((x or {}).get('byorder') or {}).get('pecas'))
    return {
        'data_turno': est.get('turno') or '—',
        'fonte': 'QUERY_HOURLY do Dashboard Produção' if fonte == 'dashboard' else 'soma dos operadores (Activity Tracking)',
        'resumo': resumo, 'extras': x,
        'tem_disp': tem_disp, 'disp': disp, 'disp_grafico': Markup(disponivel_html.html(disp)), 'cores_disp': V.CORES_DISP,
        'meta_by': meta_by, 'feito_by': feito_by,
        'prio': ands_prio, 'prio_hora': C.hhmm(prio.get('verificado_em')),
        'prio_total': sum(a['total'] for a in ands_prio), 'prio_feitas': sum(a['feitas'] for a in ands_prio),
        'cs': cs, 'cs_hora': C.hhmm((cs or {}).get('atualizado_em')), 'carrinhos_b2b': C.carrinhos(cs) if cs else [],
        'carrinhos_ecom': V.carrinhos_ecom(est, f),
        'perdas': perdas, 'perdas_reg': any(p['registrado'] for p in perdas),
        'perdas_min': sum(p['min_sem'] for p in perdas), 'perdas_pecas': sum(p['perdidas'] for p in perdas),
    }


# ------------------------------------------------------------------ Batchs

SITUACOES = ['Todos', 'Para montar', 'Com carrinho']


def _cor_idade(t):
    """Classe da idade do batch: verde até 5 h, amarelo até 8 h, vermelho depois (a regra do tempo_desde)."""
    if not t:
        return ''
    return 'ok' if t['min'] <= 300 else ('aviso' if t['min'] <= 480 else 'ruim')


def batchs(andar='Todos', situacao='Todos', busca=''):
    rb = D.foto('resource_batch')
    quando = D.foto_quando('resource_batch')
    if rb is None:
        return {'aguardando': True}
    ciclos.registrar_wr_novas({**rb, 'atualizado_em': quando})
    todos = B.montar_batches(rb, B.coleta_do_pick_cart(D.foto('pick_cart')))
    ciclo = ciclos.wr_ciclo()
    termo = C.termos(busca)
    lista = B.filtrar(todos, andar if andar in C.ANDARES else 'Todos', situacao if situacao in SITUACOES else 'Todos', termo)
    cards = []
    for x in lista:
        idade = C.tempo_desde(x['desde'])
        wrs = x['wr'] + x['outras']
        for w in wrs:
            w['parada'] = B.parada(w, ciclo)
            w['curto'] = B.CURTO.get(w['status'], w['status'])
            w['nova_as'] = C.hhmm(w['depois']) if w['depois'] else ''
        for p in x['picks']:
            p['curto'] = B.CURTO.get(p['status'], p['status'])
        abertos = [c for c in x['totes'] if not c['coletado']]
        cards.append({**x, 'idade': idade, 'idade_cor': _cor_idade(idade), 'wrs': wrs,
                      'paradas': sum(1 for w in wrs if w['parada']), 'por_andar': B.para_montar_por_andar(wrs),
                      'tem_tipo': any(w['tipo'] in ('B2C', 'PP') for w in wrs),
                      'abertos': abertos, 'finalizados': len(x['totes']) - len(abertos)})
    return {
        'aguardando': False, 'cards': cards, 'total': len(todos),
        'para_montar': sum(1 for x in todos if not x['montado']), 'com_carrinho': sum(1 for x in todos if x['montado']),
        'lido': C.hhmm(quando) or '—',
    }
