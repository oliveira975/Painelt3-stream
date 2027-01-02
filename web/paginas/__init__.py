# -*- coding: utf-8 -*-
"""Telas da web montadas com os blocos de web/blocos.py. Cada tela se registra com @tela('chave', 'Título'):

    @tela('pickcart', 'Pick cart')
    def pick_cart(p):           # p.q = parâmetros do endereço, p.esc = turno
        return {'filtros': [...], 'blocos': [...]}

A página inteira é /<chave> e o miolo /parcial/<chave> (relido a cada `cada` segundos; 0 = só quando muda um filtro).
Ações (formulários POST) se registram com @acao('chave', 'nome') e voltam para a tela com uma mensagem."""
from dataclasses import dataclass, field

from painel import calculos as C
from painel import intervalo

from .. import blocos as B
from .. import dados as D

TELAS, ACOES = {}, {}


@dataclass
class Tela:
    chave: str
    titulo: str
    fn: object
    cada: int
    coletor: bool


@dataclass
class Pedido:
    q: dict
    esc: str
    multi: dict = field(default_factory=dict)   # parâmetros repetidos (checkbox): nome -> [valores]
    host: str = ''

    def get(self, nome, padrao=''):
        return self.q.get(nome, padrao)

    def lista(self, nome):
        return self.multi.get(nome) or []


def tela(chave, titulo, cada=D.ATUALIZA_S, coletor=True):
    def reg(fn):
        TELAS[chave] = Tela(chave, titulo, fn, cada, coletor)
        return fn
    return reg


def acao(chave, nome):
    def reg(fn):
        ACOES[(chave, nome)] = fn
        return fn
    return reg


# ------------------------------------------------------------------ o que várias telas usam


def lido(*chaves):
    """'Banco lido às 10:15 · atualiza a cada 1 min' das fotos do coletor."""
    h = next((C.hhmm(D.foto_quando(k)) for k in chaves if D.foto_quando(k)), '') or '—'
    return f'Banco lido às {h} · atualiza a cada {intervalo.minutos()} min'


def aguardando(nome='o coletor'):
    return B.aviso(f'Aguardando {nome}. A primeira leitura do banco leva até 1 minuto.', 'info')


def andar_pos(a):
    return C.ANDARES.index(a) if a in C.ANDARES else 99


def tom_idade(t):
    """Classe da idade: verde até 5 h, amarelo até 8 h, vermelho depois (a regra do tempo_desde)."""
    if not t:
        return ''
    return 'ok' if t['min'] <= 300 else ('aviso' if t['min'] <= 480 else 'ruim')


def idade_cel(iso, utc=True):
    t = C.tempo_desde(iso, utc)
    return B.cel(t['texto'], tom_idade(t)) if t else '—'


from . import analise, ferramentas, monitor, produtividade_app, putwall  # noqa: E402,F401  (registram as telas)
