# -*- coding: utf-8 -*-
"""De quanto em quanto tempo o coletor lê o banco do Manhattan: 1, 5 ou 10 min, escolhido na barra lateral.
Vale para todo mundo (o coletor é um só) e fica gravado no banco local, na tabela painel (chave config_intervalo)."""
import time
from datetime import datetime

from . import config
from .db import sessao_local
from .models_local import Painel

OPCOES_MIN = [1, 5, 10]
CHAVE = 'config_intervalo'
_cache = {'min': None, 'quando': 0.0}


def padrao_min():
    """Sem escolha gravada: o PAINEL_CACHE_S do .env (60 s = 1 min), arredondado para a opção mais perto."""
    m = config.CACHE_S / 60
    return min(OPCOES_MIN, key=lambda o: abs(o - m))


def minutos():
    if time.time() - _cache['quando'] < 5 and _cache['min']:
        return _cache['min']
    m = None
    try:
        with sessao_local() as s:
            p = s.get(Painel, CHAVE)
            m = int((p.dados or {}).get('min')) if p and isinstance(p.dados, dict) else None
    except Exception:  # noqa: BLE001
        m = None
    m = m if m in OPCOES_MIN else padrao_min()
    _cache.update(min=m, quando=time.time())
    return m


def segundos():
    return minutos() * 60


def salvar(m):
    m = int(m)
    if m not in OPCOES_MIN:
        raise ValueError('intervalo inválido')
    with sessao_local() as s:
        p = s.get(Painel, CHAVE)
        if p is None:
            s.add(Painel(chave=CHAVE, dados={'min': m}, atualizado_em=datetime.utcnow().replace(microsecond=0)))
        else:
            p.dados = {'min': m}
            p.atualizado_em = datetime.utcnow().replace(microsecond=0)
    _cache.update(min=m, quando=time.time())
