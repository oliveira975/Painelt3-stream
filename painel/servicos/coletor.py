# -*- coding: utf-8 -*-
"""Coletor em segundo plano: faz o que o Agente T3 fazia, mas lendo o banco e gravando no SQLite local.

A cada ciclo (1, 5 ou 10 min, escolhido na barra lateral; padrão PAINEL_CACHE_S):
  - tarefas para montar (t3_tarefas) e TAREFAS_<div> (labor plan + sem tela por hora)
  - ranking do turno -> manhattan_hora, meia_hora, ultimo_bip; no turno em andamento também
    produção por hora (QUERY_HOURLY; sem ela, o ranking), Top 10, Top 10 hora a hora e pessoas por hora
  - as fotos das telas (em_progresso, resource_batch, ...) na tabela painel
  - E-commerce Ready (ecomReady.js)
"""
import threading
import time
import traceback
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import delete, select

from .. import config, intervalo
from ..db import sessao_local
from ..manhattan import carrinhos, consolidacao, ranking, telas
from ..manhattan.consultas import agora_local, iso
from ..models_local import (LaborHora, LaborPlan, ManhattanHora, MeiaHora, Painel, ProducaoHora, TempoOperador, Top10,
                            Top10Hora, TarefasMontar, UltimoBip, UsersHora)
from ..turno import DIVS, ESCALAS, TURNOS_DASHBOARD, dentro_do_turno, escala_do_relogio, turno_atual
from . import ecom_ready

LIMITE_TELA = {'FTW': 0, 'APP/HDW': 0, 'ECOM': 0}  # o mesmo do manhattan.js do site
QUARTOS = ['00', '15', '30', '45']
FOTOS = [
    ('em_progresso', telas.em_progresso), ('resource_batch', carrinhos.resource_batch), ('container_size', telas.container_size),
    ('b2b_assigned', telas.b2b_assigned),
    ('para_montar', lambda: telas.para_montar('padrao')), ('para_montar_byorder', lambda: telas.para_montar('byorder')),
    ('para_montar_alpar', lambda: telas.para_montar('alpar')), ('para_montar_held', lambda: telas.para_montar('held')),
    ('para_montar_persona', lambda: telas.para_montar('persona')), ('pick_cart', carrinhos.pick_cart),
    ('totes_batch', carrinhos.totes_batch), ('extras_ecom', carrinhos.extras_ecom), ('consolidacao', consolidacao.consolidacao),
]
EXTRAS_A_CADA = 15 * 60  # Bulk/BY ORDER é pesado: a cada 15 min, como no agente

estado = {'rodando': False, 'ultimo_ciclo': None, 'duracao_s': None, 'erros': {}, 'feito': [], 'fonte_producao': None}
_ultimo_extras = 0.0
_ultima_tela = {}  # div -> instante da última leitura (pros segundos sem tela)


def _upsert(s, modelo, chaves, valores):
    obj = s.scalars(select(modelo).filter_by(**chaves)).first()
    if obj is None:
        s.add(modelo(**chaves, **valores))
    else:
        for k, v in valores.items():
            setattr(obj, k, v)


def gravar_foto(chave, dados):
    with sessao_local() as s:
        _upsert(s, Painel, {'chave': chave}, {'dados': dados, 'atualizado_em': datetime.utcnow().replace(microsecond=0)})


def _passo(nome, fn):
    try:
        r = fn()
        estado['erros'].pop(nome, None)
        estado['feito'].append(nome)
        return r
    except Exception as e:  # noqa: BLE001 — um passo que falha não para os outros
        estado['erros'][nome] = f'{type(e).__name__}: {e}'
        print(f'[coletor] {nome}: {e}')
        traceback.print_exc(limit=3)
        return None


# ------------------------------------------------------------------ para montar + sem tela

def tarefas_montar():
    v = telas.para_montar('padrao')
    agora_utc = datetime.utcnow().replace(microsecond=0)
    por_div = {d: 0 for d in DIVS}
    with sessao_local() as s:
        for tipo, andares in v['tipos'].items():
            for andar, x in andares.items():
                div = ('APP/HDW' if andar in ('M2', 'M3') else 'FTW' if andar in ('M1', 'MT') else None) if tipo == 'B2B' else \
                      ('ECOM' if tipo == 'B2C' else None)
                if div:
                    por_div[div] += x['tarefas']
                _upsert(s, TarefasMontar, {'tipo': tipo, 'andar': andar},
                        {'tarefas': x['tarefas'], 'enderecos': x['enderecos'], 'pecas': x['pecas'],
                         'quantidades': x.get('quantidades') or {}, 'atualizado_em': agora_utc})
        for d, n in por_div.items():
            _upsert(s, LaborPlan, {'chave': f'TAREFAS_{d}'}, {'pecas': n, 'atualizado_em': agora_utc})
    _sem_tela(por_div)
    return v


def _sem_tela(por_div):
    """Por hora do turno que está rodando (T1, T2 ou T3): a menor e a última quantidade de tarefas e os segundos
    com tela <= limite (por quarto). As horas dos três não se cruzam, então a chave (dia do turno, hora) basta."""
    agora = agora_local()
    esc = escala_do_relogio(agora)
    turno = turno_atual(esc, agora)
    hora = f'{agora.hour:02d}'
    if hora not in ESCALAS[esc]['horas']:
        return
    quarto = QUARTOS[agora.minute // 15]
    with sessao_local() as s:
        for d, n in por_div.items():
            chave = f'TAREFAS_{d}'
            antes = _ultima_tela.get(d)
            _ultima_tela[d] = time.time()
            lh = s.scalars(select(LaborHora).filter_by(data_turno=turno, chave=chave, hora=hora)).first()
            if lh is None:
                lh = LaborHora(data_turno=turno, chave=chave, hora=hora, pecas_min=n, pecas_ultima=n, seg_sem_tela=0, seg_quartos={})
                s.add(lh)
            lh.pecas_min = n if lh.pecas_min is None else min(lh.pecas_min, n)
            lh.pecas_ultima = n
            if n <= LIMITE_TELA[d] and antes:
                seg = int(min(time.time() - antes, 3 * intervalo.segundos()))  # leitura parada não conta horas a fio
                lh.seg_sem_tela = (lh.seg_sem_tela or 0) + seg
                q = dict(lh.seg_quartos or {})
                q[quarto] = int(q.get(quarto, 0)) + seg
                lh.seg_quartos = q
            lh.visto_em = datetime.utcnow()


def labor_plan():
    r = ranking.labor_plan()
    agora_utc = datetime.utcnow().replace(microsecond=0)
    with sessao_local() as s:
        for k, v in r.items():
            obj = s.get(LaborPlan, k)
            if obj is None:
                s.add(LaborPlan(chave=k, pecas=v, atualizado_em=agora_utc))
            elif obj.pecas != v:
                obj.pecas, obj.atualizado_em = v, agora_utc
    return r


# ------------------------------------------------------------------ turno (ranking -> tabelas)

# ------------------------------------------------------------------ persistência do turno
#
# Regras (o que já está gravado é o que a tela mostra, inclusive depois de reiniciar o app):
#   1. Nada do turno é apagado por um ciclo: as linhas novas se juntam às gravadas pela chave única.
#   2. Contadores (peças, pessoas) nunca diminuem: fica o maior entre o gravado e o lido. Uma leitura que
#      falhou no meio, voltou vazia ou pegou só a soma dos bipes não derruba o produzido.
#   3. Uma consulta que deu erro não grava nada daquele passo (o erro aparece no status do coletor).
#   4. Linha repetida na mesma leitura vira uma só (somada ou a maior) — nunca dá erro de chave única.

def _mesclar(s, modelo, esc, turno, chave, linhas, maximos=(), trocar=()):
    """Junta `linhas` às gravadas de (esc, turno) pela `chave` (colunas além de escala/data_turno).
    `maximos`: colunas que ficam com o maior valor; `trocar`: colunas que ficam com o valor novo."""
    novas = {}
    for l in linhas:
        k = tuple(l[c] for c in chave)
        if k in novas:
            for c in maximos:
                novas[k][c] = max(novas[k][c] or 0, l[c] or 0)
            for c in trocar:
                novas[k][c] = l[c]
        else:
            novas[k] = dict(l)
    gravadas = {tuple(getattr(r, c) for c in chave): r
                for r in s.scalars(select(modelo).where(modelo.escala == esc, modelo.data_turno == turno))}
    for k, l in novas.items():
        r = gravadas.get(k)
        if r is None:
            s.add(modelo(escala=esc, data_turno=turno, **l))
            continue
        for c in maximos:
            if (l[c] or 0) > (getattr(r, c) or 0):
                setattr(r, c, l[c])
        for c in trocar:
            setattr(r, c, l[c])


def ler_turno(esc):
    e = ESCALAS[esc]
    v = ranking.ranking_turno(e['inicio'], e['fim'], ini_m=e.get('ini_min', 0), esc=esc)
    turno = v['turno']['inicio'][:10]
    horas_turno = ESCALAS[esc]['horas']
    mh, meia, ult = [], [], []
    for divisao, x in v['divisoes'].items():
        d = ranking.NOME_DIV[divisao]
        for op in x['operadores']:
            for h, p in op['por_hora'].items():
                if p > 0:
                    mh.append({'divisao': d, 'operador': op['user'], 'hora': h, 'pecas': p})
            if op.get('ultimo'):
                ult.append({'divisao': d, 'operador': op['user'], 'ultimo': op['ultimo'], 'pecas': op['pecas'], 'andar': op.get('andar_ultimo')})
    for divisao, linhas in v['meia_hora'].items():
        for l in linhas:
            if l['operadores'] or l['pecas']:
                meia.append({'divisao': ranking.NOME_DIV[divisao], 'slot': l['slot'], 'operadores': l['operadores'], 'pecas': l['pecas']})
    with sessao_local() as s:
        _mesclar(s, ManhattanHora, esc, turno, ('divisao', 'operador', 'hora'), mh, maximos=('pecas',))
        _mesclar(s, TempoOperador, esc, turno, ('operador',), [{'operador': u, **x} for u, x in v['tempos'].items()],
                 trocar=('primeiro', 'ultimo', 'lido_em', 'seg_coletando', 'seg_refeicao'))
        _mesclar(s, MeiaHora, esc, turno, ('divisao', 'slot'), meia, maximos=('operadores', 'pecas'))
        _mesclar(s, UltimoBip, esc, turno, ('divisao', 'operador'), ult, maximos=('pecas',), trocar=('ultimo', 'andar'))
    # O agente só gravava durante o turno (o Dashboard Produção devolvia outra coisa depois). Aqui as consultas
    # são da janela fixa do turno, então recalcular depois que ele fecha dá o mesmo número.
    if turno == turno_atual(esc):
        _sync_turno(esc, v, turno, horas_turno)
    return v


def _sync_turno(esc, v, turno, horas_turno):
    producao, top10 = [], {}
    for divisao, x in v['divisoes'].items():
        d = ranking.NOME_DIV[divisao]
        for h, p in x['por_hora'].items():
            if h in horas_turno:
                producao.append({'divisao': d, 'hora': h, 'pecas': p})
        lista = []
        for o in x['operadores']:
            horas = sum(1 for h, p in o['por_hora'].items() if h in horas_turno and p > 0)
            if o['pecas'] > 0:
                lista.append((o['user'], o['pecas'], horas, o['por_hora']))
        lista.sort(key=lambda t: -t[1])
        top10[d] = lista[:10]
    # Produção: a QUERY_HOURLY do Dashboard Produção é a principal (sem ela, a soma dos operadores)
    fonte = 'manhattan'
    try:
        ini, fim = ranking.janela_dados(ESCALAS[esc]['inicio'], ESCALAS[esc]['fim'], ini_m=ESCALAS[esc].get('ini_min', 0))
        dash = ranking.producao_hora(ini, min(fim, agora_local()), ranking.filtro_turno(esc, ini))
        estado['erros'].pop('producao_hora_' + esc, None)
        linhas = [{'divisao': d, 'hora': h, 'pecas': p} for d in DIVS for h, p in dash.get(d, {}).items() if h in horas_turno]
        if any(l['pecas'] for l in linhas):
            producao, fonte = linhas, 'dashboard'
    except Exception as e:  # noqa: BLE001
        # a consulta principal falhou: não grava a soma dos bipes por cima (é bem menor); fica o que já está gravado
        estado['erros']['producao_hora_' + esc] = f'{type(e).__name__}: {e}'
        producao, fonte = [], 'mantido'
    if fonte != 'mantido':  # mantido: a fonte gravada continua a mesma
        if esc == escala_do_relogio():
            estado['fonte_producao'] = fonte
        gravar_foto(ESCALAS[esc]['pre'] + 'fonte_producao', {'fonte': fonte, 'data_turno': turno})
    hora_agora = f'{agora_local().hour:02d}'
    with sessao_local() as s:
        _mesclar(s, ProducaoHora, esc, turno, ('divisao', 'hora'), producao, maximos=('pecas',))
        for d, lista in top10.items():
            if not lista:
                continue  # sem dados não apaga o ranking
            s.execute(delete(Top10).where(Top10.escala == esc, Top10.data_turno == turno, Top10.divisao == d))
            vistos = set()
            for u, t, h, _ in lista:
                if u not in vistos:
                    vistos.add(u)
                    s.add(Top10(escala=esc, data_turno=turno, divisao=d, operador=u, total=t, horas=h))
        # Top 10 hora a hora: a hora aberta sempre; uma hora fechada só se ainda não está gravada (ajustes ficam)
        if True:
            # fora do turno: todas as horas (só as que ainda não estão gravadas)
            idx = horas_turno.index(hora_agora) if hora_agora in horas_turno and dentro_do_turno(esc) else len(horas_turno) - 1
            gravadas = {(r.divisao, r.operador, r.hora): r for r in s.scalars(
                select(Top10Hora).where(Top10Hora.escala == esc, Top10Hora.data_turno == turno))}
            for d, lista in top10.items():
                for u, _, _, por_hora in lista:
                    for h in horas_turno[:idx + 1]:
                        r = gravadas.get((d, u, h))
                        if r is None:
                            r = Top10Hora(escala=esc, data_turno=turno, divisao=d, operador=u, hora=h, pecas=por_hora.get(h, 0))
                            s.add(r)
                            gravadas[(d, u, h)] = r   # operador repetido na lista não entra duas vezes
                        elif h == hora_agora and por_hora.get(h, 0) > (r.pecas or 0):
                            r.pecas = por_hora.get(h, 0)
        # Pessoas por hora: o maior dos dois blocos de 30 min
        ph = defaultdict(int)
        for divisao, linhas in v['meia_hora'].items():
            for l in linhas:
                h = l['slot'][:2]
                if h in horas_turno:
                    k = (ranking.NOME_DIV[divisao], h)
                    ph[k] = max(ph[k], l['operadores'])
        _mesclar(s, UsersHora, esc, turno, ('divisao', 'hora'),
                 [{'divisao': d, 'hora': h, 'operadores': o} for (d, h), o in ph.items() if o > 0], maximos=('operadores',))


# ------------------------------------------------------------------ ciclo

_trava_ciclo = threading.Lock()


def ciclo():
    """Uma leitura completa do banco. A trava faz uma leitura esperar a outra (a automática e a do botão
    nunca gravam ao mesmo tempo)."""
    with _trava_ciclo:
        _ciclo()


def _ciclo():
    global _ultimo_extras
    t0 = time.time()
    estado['feito'] = []
    if not config.DEMO:
        # banco fora do ar: um erro só, em vez de esperar o tempo esgotar em cada passo (nada gravado é tocado)
        try:
            from sqlalchemy import text
            from ..db import manhattan
            with manhattan.connect() as con:
                con.execute(text('SELECT 1'))
            estado['erros'].pop('banco', None)
        except Exception as e:  # noqa: BLE001
            estado['erros'] = {'banco': f'sem conexão com o banco do Manhattan: {type(e).__name__}: {e}'}
            estado['ultimo_ciclo'] = iso(agora_local())
            estado['duracao_s'] = round(time.time() - t0, 1)
            return
    _passo('tarefas', tarefas_montar)
    _passo('labor_plan', labor_plan)
    for esc in TURNOS_DASHBOARD:
        _passo('turno_' + esc.lower(), lambda esc=esc: ler_turno(esc))
    for chave, fn in FOTOS:
        if chave == 'extras_ecom' and time.time() - _ultimo_extras < EXTRAS_A_CADA:
            continue
        dados = _passo(chave, fn)
        if dados is not None:
            gravar_foto(chave, dados)
            if chave == 'extras_ecom':
                _ultimo_extras = time.time()
    _passo('ecom_ready', lambda: ecom_ready.atualizar(turno_atual(escala_do_relogio()), esc=escala_do_relogio()))
    estado['ultimo_ciclo'] = iso(agora_local())
    estado['duracao_s'] = round(time.time() - t0, 1)
    gravar_foto('agente', {'ok': not estado['erros'], 'em': estado['ultimo_ciclo'], 'duracao_s': estado['duracao_s'],
                           'feito': estado['feito'], 'erros': estado['erros'], 'local': True})


def _laco():
    while True:
        inicio = time.time()
        try:
            ciclo()
        except Exception:  # noqa: BLE001
            traceback.print_exc()
        # espera o intervalo escolhido; olha a escolha a cada 5 s (trocar para menos já vale no próximo olhar)
        while time.time() - inicio < max(5, intervalo.segundos()):
            time.sleep(5)


def estado_publico():
    """O estado do coletor para as telas. Se quem coleta é o outro processo (Streamlit x site web), vem do registro
    'agente' que ele grava no banco local a cada ciclo."""
    if estado['rodando'] or not estado.get('outro_processo'):
        return dict(estado)
    with sessao_local() as s:
        p = s.get(Painel, 'agente')
        a = dict(p.dados) if p and isinstance(p.dados, dict) else {}
    return {**estado, 'ultimo_ciclo': a.get('em'), 'duracao_s': a.get('duracao_s'), 'erros': a.get('erros') or {},
            'feito': a.get('feito') or []}


_arquivo_trava = None


def _pegar_trava():
    """Um coletor só por pasta de dados, mesmo com o Streamlit e o site web rodando juntos: quem pega a trava
    (dados/coletor.lock) lê o Manhattan; o outro processo só lê o banco local. A trava solta quando o processo sai."""
    global _arquivo_trava
    import os
    f = open(os.path.join(config.PASTA_DADOS, 'coletor.lock'), 'a+')
    try:
        if os.name == 'nt':
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        return False
    _arquivo_trava = f
    return True


def _esperar_trava():
    """Outro processo coleta: tenta a trava a cada 30 s e assume o coletor quando ele fechar."""
    while not _pegar_trava():
        time.sleep(30)
    estado['outro_processo'] = False
    estado['rodando'] = True
    print('[coletor] o outro processo fechou; este passou a ler o banco.')
    _laco()


def iniciar():
    with _trava_iniciar:
        if estado['rodando'] or estado.get('outro_processo'):
            return
        if _pegar_trava():
            estado['rodando'] = True
            threading.Thread(target=_laco, name='coletor', daemon=True).start()
            return
        estado['outro_processo'] = True   # outro processo já coleta: este só mostra o que ele grava
        print('[coletor] outro processo já lê o banco nesta pasta de dados; este só lê o banco local.')
        threading.Thread(target=_esperar_trava, name='coletor-espera', daemon=True).start()


_trava_iniciar = threading.Lock()
