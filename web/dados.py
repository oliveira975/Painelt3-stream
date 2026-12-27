# -*- coding: utf-8 -*-
"""O que as telas da web leem: turno escolhido, estado do turno e fotos do coletor, com um cache curto.

Com o cache, 10 pessoas olhando a mesma tela dão a carga de uma: o estado do turno e as fotos são lidos do SQLite
no máximo uma vez a cada CACHE_S segundos. O Manhattan é lido só pelo coletor."""
import threading
import time

from painel import calculos as C
from painel import intervalo, servico
from painel.manhattan.consultas import agora_local
from painel.turno import ESCALAS, escala_do_relogio

CACHE_S = 5.0
ATUALIZA_S = 30   # as telas se redesenham sozinhas
OPCOES_ESCALA = ['Automático', 'T1', 'T2', 'T3', 'MARSHALL']
FOTOS = ['em_progresso', 'container_size', 'para_montar_held', 'extras_ecom', 'para_montar_byorder', 'para_montar_persona',
         'para_montar_alpar', 'para_montar', 'ecom_ready', 'pick_cart', 'resource_batch', 'consolidacao', 'b2b_assigned',
         'totes_batch', 'fonte_producao', 't1_fonte_producao', 't2_fonte_producao', 'marshall_fonte_producao']

_cache, _trava = {}, threading.Lock()


def guardado(chave, fn):
    """Resultado de fn() guardado por CACHE_S segundos (uma leitura do SQLite para todos que pedirem nesse tempo)."""
    agora = time.monotonic()
    with _trava:
        c = _cache.get(chave)
        if c and agora - c[0] < CACHE_S:
            return c[1]
    v = fn()
    with _trava:
        _cache[chave] = (agora, v)
        if len(_cache) > 200:
            _cache.clear()
    return v


def limpar():
    with _trava:
        _cache.clear()


def escala(escolhida):
    """Turno que a tela mostra: o escolhido (T1/T2/T3) ou o do relógio (troca às 06h08, 15h08, 22h08)."""
    return escolhida if escolhida in ESCALAS else escala_do_relogio()


def estado(esc):
    return guardado(('turno', esc), lambda: servico.turno(esc))


def _foto(chave):
    return guardado(('foto', chave), lambda: servico.painel(chave))


def foto(chave):
    return (_foto(chave) or {}).get('dados')


def foto_quando(chave):
    return (_foto(chave) or {}).get('atualizado_em')


def fotos(esc):
    """As fotos do coletor + o que as contas da Visão geral precisam junto (igual ao paginas/comum.py)."""
    f = {k: foto(k) for k in FOTOS}
    f['fonte_producao'] = f.get('fonte_producao' if esc == 'T3' else ESCALAS[esc]['pre'] + 'fonte_producao')
    f['multi_b2b'] = [m for m in ((f.get('para_montar') or {}).get('multinivel') or []) if m.get('tipo') == 'B2B']
    return f


def horas(esc):
    return ESCALAS[esc]['horas']


def peso(esc):
    pcts = guardado(('meta_horas', esc), lambda: servico.meta_horas(esc)).get('pcts')
    return C.pesos(esc, pcts)


def coletor_info():
    """(ok, texto curto, aviso longo) do coletor do banco."""
    col = guardado('coletor', servico.status_coletor)
    quando = C.ler_data(col.get('ultimo_ciclo'))
    erros = list((col.get('erros') or {}).keys())
    if not quando:
        return False, 'Ainda não leu o banco', ''
    minutos = (agora_local() - quando).total_seconds() / 60
    hora = quando.strftime('%H:%M')
    if minutos >= 2 * intervalo.minutos() + 1:
        return False, f'Parado desde {hora}', f'O coletor do banco está parado há {int(minutos)} min (última leitura às {hora}): as telas param de atualizar.'
    if erros:
        detalhes = '; '.join(f'{k}: {v}' for k, v in (col.get('erros') or {}).items())
        return False, f'Leu às {hora} com erro em: {", ".join(erros)}', f'O coletor leu o banco às {hora}, mas deu erro em: {detalhes}'
    return True, f'Leu o banco às {hora} ({col.get("duracao_s") or "—"} s)', ''
