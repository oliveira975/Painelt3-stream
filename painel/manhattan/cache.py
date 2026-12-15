# -*- coding: utf-8 -*-
"""Cache em memória com tempo de vida, uma consulta por vez em cada chave (as telas pedem juntas)."""
import threading
import time

from .. import config

_dados = {}
_travas = {}
_trava_geral = threading.Lock()


def _trava(chave):
    with _trava_geral:
        return _travas.setdefault(chave, threading.Lock())


def guardado(chave, calcular, ttl=None):
    """Devolve o valor guardado se tem menos de ttl segundos; senão calcula (só uma thread por chave)."""
    ttl = config.CACHE_S if ttl is None else ttl
    v = _dados.get(chave)
    if v and time.time() - v[0] < ttl:
        return v[1]
    with _trava(chave):
        v = _dados.get(chave)
        if v and time.time() - v[0] < ttl:
            return v[1]
        valor = calcular()
        _dados[chave] = (time.time(), valor)
        return valor


def ultimo(chave):
    """(quando, valor) guardado, sem recalcular."""
    return _dados.get(chave)


def esquecer(prefixo=''):
    for k in list(_dados):
        if k.startswith(prefixo):
            _dados.pop(k, None)
