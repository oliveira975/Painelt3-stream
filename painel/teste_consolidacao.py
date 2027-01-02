# -*- coding: utf-8 -*-
"""Teste de consolidação de batch: textos e tabela da tela, iguais no Streamlit, na web e no Flask."""
from .manhattan.consolidacao import TESTE_H

NOTA = ('Mesma regra da tela Consolidação, para um batch só e lida do banco na hora (só leitura). **Antes** é o FLW da chegada pelo Activity '
        'Tracking; **Current Location** é o que a query volta da oLPN e é o que vale: o tote está no FLW quando ele começa com FLW.')
COD_INTERNO = ('O Current Location veio como código interno, e o endereço dele é um FLW: a regra da Consolidação (começa com FLW) não '
               'reconhece esses totes. Mande uma captura desta tela para ajustar a regra.')


def batches(foto):
    """Os batches da foto da Consolidação, na ordem da tela."""
    return [b['batch'] for b in (foto or {}).get('batches') or []]


def nao_achou(batch):
    return f'O batch {batch} não tem tarefas criadas nas últimas {TESTE_H} h. Confira o número.'


def tabela(r, estados):
    return [{'Tote': x['tote'], 'oLPN': x['olpn'] or '—', 'Status oLPN': x['status'] or '—', 'Antes (chegada)': x['antes'] or '—',
             'Current Location (query)': (x['local'] or '—') + (f" ({x['endereco']})" if x['endereco'] and x['endereco'] != x['local'] else ''),
             'Trocou': 'sim' if x['local'] and x['mudou'] else '', 'No FLW': 'sim' if x['no_flw'] else 'não',
             'Situação': estados.get(x['estado'], x['estado'])} for x in r['linhas']]
