# -*- coding: utf-8 -*-
"""Histórico que no painel React ficava no navegador (lib/batches.js), aqui no servidor e gravado em dados/ciclos.json:
  - ciclo das WRPICK (Ready -> Held -> Ready, "Saiu"), para a tela WRPICK Ready e a marca de parada nos Batchs;
  - WRPICK nova num batch que já estava aqui ("liberada depois");
  - a foto da meia hora da tela Batchs (as WRPICK só mudam na tela às :00 e :30).
Uma thread lê as fotos do coletor a cada 30 s (iniciar), então o histórico corre mesmo com a tela fechada."""
import json
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path

from .. import config
from ..manhattan.consultas import agora_local

PARADA_MIN = 30
CURTO_ST = {'Ready For Assignment': 'Ready', 'Assigned': 'Assigned', 'In Progress': 'In Progress'}
ARQ = Path(config.PASTA_DADOS) / 'ciclos.json'
_trava = threading.RLock()
_estado = {'ciclo': {}, 'wr_vistas': {}, 'foto_meia': None, 'ultima_ciclo': '', 'ultima_wr': ''}
_iniciado = False


def _iso(d):
    return d.strftime('%Y-%m-%dT%H:%M:%S')


def _data(s):
    try:
        return datetime.fromisoformat(str(s)[:19])
    except (TypeError, ValueError):
        return None


def _utc_local(s):
    """Data do Manhattan (UTC, com ou sem Z) -> ISO local."""
    if not s:
        return None
    d = _data(str(s).rstrip('Z'))
    return _iso(d - timedelta(hours=3)) if d else None


def tipo_wr(transacao):
    t = str(transacao or '').upper()
    return 'PP' if t == 'ADIDAS_PICK_CART_PP' else ('B2C' if t == 'ADIDAS_PICK_CART_B2C' else '')


def _carregar():
    try:
        if ARQ.exists():
            d = json.loads(ARQ.read_text(encoding='utf-8'))
            if isinstance(d, dict):
                _estado.update({k: d.get(k, v) for k, v in _estado.items()})
    except (OSError, ValueError):
        pass


def _salvar():
    try:
        ARQ.parent.mkdir(parents=True, exist_ok=True)
        tmp = ARQ.with_suffix('.tmp')
        tmp.write_text(json.dumps(_estado, ensure_ascii=False), encoding='utf-8')
        tmp.replace(ARQ)
    except OSError:
        pass


def _batches_da_tarefa(t):
    return [b for b in dict.fromkeys(list(t.get('batches') or []) + list((t.get('batch_tempo') or {}).keys())
                                     + list((t.get('tote_batch') or {}).values())) if b]


# ------------------------------------------------------------------ ciclo das WRPICK

def registrar_ciclo(rb, held):
    if not rb or not rb.get('andares'):
        return
    with _trava:
        chave = f'{rb.get("atualizado_em") or ""}|{(held or {}).get("atualizado_em") or ""}'
        if chave == _estado['ultima_ciclo']:
            return
        _estado['ultima_ciclo'] = chave
        agora = _iso(agora_local())
        reg = _estado['ciclo']
        em_held = {r[0]: r for r in held['wrpick']} if held and isinstance(held.get('wrpick'), list) else None

        def trocar(r, s, em=agora):
            if r['status'] == s:
                return
            if s == 'Ready' and r['status'] in ('Held', 'Saiu'):
                r['voltas'] = r.get('voltas', 0) + 1
            r['status'], r['desde'] = s, em
            r['hist'] = (r.get('hist') or []) + [{'s': s, 'em': em}]
            r['hist'] = r['hist'][-12:]

        vistas = set()
        for a in rb['andares']:
            for t in a.get('lista') or []:
                tid = str(t.get('tarefa') or '')
                if not tid.upper().startswith('WRPICK'):
                    continue
                vistas.add(tid)
                s = CURTO_ST.get(t.get('status'), t.get('status') or '?')
                bs = list(dict.fromkeys(list(t.get('batches') or []) + list((t.get('batch_tempo') or {}).keys())))
                r = reg.get(tid)
                if not r:
                    at = _utc_local(t.get('atualizada_em'))
                    desde = at if s == 'Ready' and at and at < agora else agora
                    r = reg[tid] = {'andar': a.get('andar') or '', 'tipo': tipo_wr(t.get('transacao')), 'batches': [], 'status': s,
                                    'desde': desde, 'primeiro': desde, 'voltas': 0, 'hist': [{'s': s, 'em': desde}]}
                else:
                    trocar(r, s)
                r['batches'] = list(dict.fromkeys((r.get('batches') or []) + bs))
                r['andar'] = a.get('andar') or r.get('andar')
                r['visto'], r['falta'] = agora, 0
        for tid, r in reg.items():
            if tid in vistas:
                continue
            if em_held is not None and tid in em_held:
                trocar(r, 'Held')
                r['visto'], r['falta'] = agora, 0
                continue
            r['falta'] = r.get('falta', 0) + 1      # duas leituras seguidas sem achar: saiu
            if r['falta'] >= 2 and r['status'] != 'Saiu':
                trocar(r, 'Saiu')
        lim = _iso(agora_local() - timedelta(hours=24))
        lim_saiu = _iso(agora_local() - timedelta(hours=2))
        for tid in [k for k, r in reg.items() if (r.get('visto') or r['desde']) < lim or (r['status'] == 'Saiu' and r['desde'] < lim_saiu)]:
            del reg[tid]
        _salvar()


def wr_ciclo():
    with _trava:
        return json.loads(json.dumps(_estado['ciclo']))


def parada_em_ready(tarefa):
    r = _estado['ciclo'].get(tarefa)
    if not r or r.get('status') != 'Ready':
        return 0
    d = _data(r['desde'])
    m = int((agora_local() - d).total_seconds() // 60) if d else 0
    return m if m >= PARADA_MIN else 0


# ------------------------------------------------------------------ WRPICK nova num batch

def registrar_wr_novas(rb):
    if not rb or not rb.get('andares'):
        return
    with _trava:
        lida = f'{rb.get("atualizado_em") or ""}'
        if lida == _estado['ultima_wr']:
            return
        _estado['ultima_wr'] = lida
        agora = _iso(agora_local())
        reg = _estado['wr_vistas']
        por_batch, criacao = {}, {}
        for a in rb['andares']:
            for t in a.get('lista') or []:
                tid = str(t.get('tarefa') or '')
                if not tid.upper().startswith('WRPICK'):
                    continue
                for b in dict.fromkeys(list(t.get('batches') or []) + list((t.get('batch_tempo') or {}).keys())):
                    cr = ((t.get('batch_tempo') or {}).get(b) or {}).get('desde')
                    if cr and (b not in criacao or cr < criacao[b]):
                        criacao[b] = cr
                    por_batch.setdefault(b, []).append(tid)
        for b, l in por_batch.items():
            r = reg.get(b)
            if not r or (r.get('criado') and criacao.get(b) and r['criado'] != criacao[b]):
                reg[b] = {'desde': agora, 'visto': agora, 'criado': criacao.get(b, ''), 'wr': {w: None for w in l}}
                continue
            for w in l:
                if w not in r['wr']:
                    r['wr'][w] = agora
            r['visto'] = agora
            r['criado'] = r.get('criado') or criacao.get(b, '')
        lim = _iso(agora_local() - timedelta(hours=24))
        for b in [k for k, r in reg.items() if r['visto'] < lim]:
            del reg[b]
        _salvar()


def liberada_depois(tarefa, batch):
    """WRPICK que entrou num batch que já estava aqui: a hora em que apareceu (ISO local) ou None."""
    if not batch or not str(tarefa or '').upper().startswith('WRPICK'):
        return None
    r = _estado['wr_vistas'].get(batch)
    return (r.get('wr') or {}).get(tarefa) if r else None


def batch_desde(batch):
    r = _estado['wr_vistas'].get(batch)
    return r.get('desde') if r else None


# ------------------------------------------------------------------ foto da meia hora (tela Batchs)

def _eh_pick(t):
    return str(t.get('tarefa') or '').upper().startswith('PICK')


def dados_da_meia_hora(dados):
    """WRPICK e batches da foto da primeira leitura da meia hora + PICK* de agora (só dos batches da foto)."""
    if not dados or not dados.get('andares'):
        return dados
    agora = agora_local()
    marca = _iso(agora.replace(minute=0 if agora.minute < 30 else 30, second=0, microsecond=0))
    with _trava:
        f = _estado['foto_meia']
        if not f or f.get('marca') != marca:
            bs = {b for a in dados['andares'] for t in a.get('lista') or [] for b in _batches_da_tarefa(t)}
            f = _estado['foto_meia'] = {'marca': marca, 'lida': dados.get('atualizado_em') or _iso(agora), 'batches': sorted(bs),
                                        'andares': [{'andar': a.get('andar'), 'lista': [t for t in a.get('lista') or [] if not _eh_pick(t)]}
                                                    for a in dados['andares']]}
            _salvar()
        f = json.loads(json.dumps(f))
    na_foto = set(f['batches'])
    wr_foto = {str(t.get('tarefa') or '') for a in f['andares'] for t in a['lista']}
    por_andar = {a['andar']: list(a['lista']) for a in f['andares']}
    aguardando, novos = {}, set()
    for a in dados['andares']:
        for t in a.get('lista') or []:
            bs = _batches_da_tarefa(t)
            if not any(b in na_foto for b in bs):
                novos.update(bs)
                continue
            if _eh_pick(t):
                por_andar.setdefault(a.get('andar'), []).append(t)
            elif str(t.get('tarefa') or '') not in wr_foto:
                for b in bs:
                    if b in na_foto:
                        aguardando.setdefault(b, []).append(str(t.get('tarefa') or ''))
    prox = _data(marca) + timedelta(minutes=30)
    return {**dados, 'andares': [{'andar': k, 'lista': v} for k, v in por_andar.items()], 'foto_lida': f['lida'],
            'proxima': prox.strftime('%H:%M'), 'aguardando': aguardando, 'batches_novos': len(novos)}


# ------------------------------------------------------------------ thread

def _ler(chave):
    from .. import servico
    p = servico.painel(chave)
    d = p.get('dados')
    if isinstance(d, dict):
        d = {**d, 'atualizado_em': p.get('atualizado_em')}
    return d


def _laco():
    ultima = ''
    while True:
        try:
            rb, held = _ler('resource_batch'), _ler('para_montar_held')
            chave = f'{(rb or {}).get("atualizado_em")}|{(held or {}).get("atualizado_em")}'
            if rb and chave != ultima:
                ultima = chave
                registrar_ciclo(rb, held)
                registrar_wr_novas(rb)
        except Exception:  # noqa: BLE001 - o histórico nunca derruba o app
            pass
        time.sleep(30)


def iniciar():
    global _iniciado
    with _trava:
        if _iniciado:
            return
        _iniciado = True
        _carregar()
    threading.Thread(target=_laco, name='ciclos', daemon=True).start()
