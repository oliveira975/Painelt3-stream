# -*- coding: utf-8 -*-
"""Rotas /api — os mesmos contratos do worker do site-v2 (painel-t3-v2), sem login, IA, WhatsApp, rádio e push."""
import base64
import itertools
import os
import re
import threading
import uuid
from datetime import datetime

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from sqlalchemy import delete, select

from .. import config, intervalo
from ..db import sessao_local
from ..manhattan import buscas, telas
from ..manhattan.cache import esquecer
from ..models_local import (Cartaz, ProducaoHora, EstoqueCaixas, ManhattanHora, Meta, MetaHoras, Ocorrencia,
                            Oculto, Painel, Pessoa, ProdPicker, RegistroPosicao, Top10, Top10Hora, UltimoBip, agora)
from ..servicos import coletor
from ..servicos.estado import estado_turno
from ..turno import DIVS, ESCALAS, escala as nome_escala, turno_atual, turno_da_meta

api = APIRouter(prefix='/api')
USUARIO = 'local'  # sem login: tudo fica no nome do "dono" local
eh_data = lambda s: isinstance(s, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', s) is not None  # noqa: E731
eh_hora = lambda s: isinstance(s, str) and re.fullmatch(r'([01]\d|2[0-3]):[0-5]\d', s) is not None  # noqa: E731


def erro(msg, status=400):
    return JSONResponse({'erro': msg}, status_code=status)


def esc_de(request: Request):
    """Turno dos dados: ?escala=, cabeçalho X-Escala ou o cookie escala (o seletor do site). Sem nada: o turno que está rodando (T1/T2/T3)."""
    return nome_escala(request.query_params.get('escala') or request.headers.get('x-escala') or request.cookies.get('escala'))


async def corpo(request: Request):
    try:
        return await request.json()
    except Exception:  # noqa: BLE001
        return None


def _iso_z(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S') + 'Z' if dt else None


# ------------------------------------------------------------------ papel e estado do turno

@api.get('/papel')
def papel(request: Request):
    return {'editar': True, 'meta': True, 'ferramentas': True, 'restrito': '', 'manhattan': True, 'papel': 'dono',
            'email': '', 'nome': 'Local', 'cargo': '', 'turno': esc_de(request), 'escala': esc_de(request), 'local': True, 'demo': config.DEMO}


@api.get('/turno')
def turno(request: Request, turno: str | None = None):
    """Estado do turno (o que o t3-supabase.js montava lendo o Supabase)."""
    esc = esc_de(request)
    e = estado_turno(esc, turno if eh_data(turno) else None)
    e['escala'] = esc
    e['coletor'] = {k: coletor.estado_publico().get(k) for k in ('ultimo_ciclo', 'duracao_s', 'erros', 'fonte_producao')}
    e['coletor']['intervalo_min'] = intervalo.minutos()
    return e


@api.post('/meta')
async def salvar_meta(request: Request):
    esc = esc_de(request)
    c = await corpo(request)
    meta = c and c.get('meta')
    if not isinstance(meta, dict):
        return erro('corpo inválido')
    valores = {}
    for d in DIVS + ['BYORDER']:
        if meta.get(d) is None:
            continue
        try:
            n = int(meta[d])
        except (TypeError, ValueError):
            return erro(f'meta inválida em {d}')
        if n != meta[d] and str(n) != str(meta[d]) or not 0 <= n <= 1_000_000:
            return erro(f'meta inválida em {d}')
        valores[d] = n
    if not valores:
        return erro('nenhuma meta')
    t = turno_da_meta(esc)
    with sessao_local() as s:
        for d, n in valores.items():
            m = s.scalars(select(Meta).filter_by(escala=esc, data_turno=t, divisao=d)).first()
            if m:
                m.meta = n
            else:
                s.add(Meta(escala=esc, data_turno=t, divisao=d, meta=n))
    return {'ok': True, 'turno': t}


@api.post('/top10-hora')
async def salvar_top10_hora(request: Request):
    esc = esc_de(request)
    c = await corpo(request)
    if not c or c.get('divisao') not in DIVS or not isinstance(c.get('operador'), str) or not c['operador'] \
            or c.get('hora') not in ESCALAS[esc]['horas']:
        return erro('corpo inválido')
    n = c.get('pecas')
    if not isinstance(n, int) or not 0 <= n <= 1_000_000:
        return erro('peças inválidas')
    t = turno_atual(esc)
    with sessao_local() as s:
        r = s.scalars(select(Top10Hora).filter_by(escala=esc, data_turno=t, divisao=c['divisao'], operador=c['operador'], hora=c['hora'])).first()
        if r:
            r.pecas = n
        else:
            s.add(Top10Hora(escala=esc, data_turno=t, divisao=c['divisao'], operador=c['operador'], hora=c['hora'], pecas=n))
    return {'ok': True, 'turno': t}


@api.put('/ocultos')
async def salvar_ocultos(request: Request):
    """Operadores ocultos no Ranking (a lista toda)."""
    c = await corpo(request)
    lista = c.get('ocultos') if isinstance(c, dict) else c
    if not isinstance(lista, list):
        return erro('corpo inválido')
    with sessao_local() as s:
        s.execute(delete(Oculto))
        vistos = set()
        for o in lista:
            if isinstance(o, dict) and o.get('divisao') in DIVS and isinstance(o.get('operador'), str):
                k = (o['divisao'], o['operador'])
                if k not in vistos:
                    vistos.add(k)
                    s.add(Oculto(divisao=k[0], operador=k[1]))
    return {'ok': True}


# ------------------------------------------------------------------ fotos do Manhattan

CHAVES_PAINEL = ['em_progresso', 'resource_batch', 'container_size', 'b2b_assigned', 'agente', 'para_montar', 'para_montar_byorder',
                 'para_montar_alpar', 'para_montar_held', 'pick_cart', 'extras_ecom', 'para_montar_persona', 'totes_batch', 'consolidacao',
                 'fonte_producao', 'ecom_ready', 't1_fonte_producao', 't2_fonte_producao']


@api.get('/painel')
def painel(chave: str = ''):
    if chave not in CHAVES_PAINEL:
        return erro('chave inválida')
    with sessao_local() as s:
        p = s.get(Painel, chave)
        if not p:
            return {'dados': None, 'atualizado_em': None}
        dados = dict(p.dados) if isinstance(p.dados, dict) else p.dados
        quando = _iso_z(p.atualizado_em)
    if chave == 'ecom_ready' and dados:
        dados.pop('vistos', None)
    if chave == 'para_montar' and dados:
        dados.pop('ecom', None)
    return {'dados': dados, 'atualizado_em': quando}


@api.post('/painel/atualizar')
def painel_atualizar():
    """Lê o banco de novo agora (sem esperar o próximo ciclo do coletor)."""
    esquecer()
    threading.Thread(target=coletor.ciclo, daemon=True).start()
    return {'ok': True}


@api.get('/intervalo')
def ler_intervalo():
    """De quanto em quanto tempo o coletor lê o Manhattan (o mesmo seletor da barra lateral do Streamlit)."""
    return {'min': intervalo.minutos(), 'opcoes': intervalo.OPCOES_MIN}


@api.put('/intervalo')
async def salvar_intervalo(request: Request):
    d = await corpo(request)
    try:
        intervalo.salvar(d.get('min'))
    except (TypeError, ValueError):
        return erro('intervalo inválido (1, 5 ou 10 min)')
    return {'min': intervalo.minutos()}


@api.get('/coletor')
def status_coletor():
    return {**coletor.estado_publico(), 'demo': config.DEMO}


# ------------------------------------------------------------------ buscas (aba Ferramentas): síncronas

_pedidos = {}
_ids = itertools.count(1)
_trava = threading.Lock()


def _codigos(txt, padrao=r'^[A-Z0-9_-]{3,40}$'):
    return list(dict.fromkeys(x for x in re.split(r'[\s,;]+', str(txt or '').upper()) if re.fullmatch(padrao, x)))


def _executar_busca(c):
    tipo = c.get('tipo')
    if tipo == 'container':
        container = str(c.get('container') or '').strip().upper()
        if not re.fullmatch(r'[A-Z0-9_-]{3,40}', container):
            raise buscas.ErroBusca('Container inválido.')
        return buscas.planned_container(container, 'todos' if c.get('status') == 'todos' else '3000')
    if tipo == 'monitor':
        tarefas = _codigos(c.get('tarefas'))
        return buscas.rastrear_tarefas(tarefas)
    if tipo == 'endereco':
        locais = _codigos(c.get('locais'), r'^[A-Z0-9][A-Z0-9-]{0,39}$')
        if len(locais) > 20:
            raise buscas.ErroBusca('No máximo 20 endereços por busca.')
        return buscas.enderecos(','.join(locais), c.get('andar') if c.get('andar') in ('MT', 'M1', 'M2', 'M3') else '')
    if tipo == 'tote':
        totes = _codigos(c.get('totes'))
        if len(totes) > 100:
            raise buscas.ErroBusca('No máximo 100 totes por busca.')
        try:
            horas = max(1, min(72, round(float(c.get('horas') or 12))))
        except (TypeError, ValueError):
            horas = 12
        return buscas.rastrear_totes(totes, horas)
    raise buscas.ErroBusca('tipo de busca inválido')


@api.post('/busca')
async def busca_criar(request: Request):
    c = await corpo(request) or {}
    pid = next(_ids)
    p = {'id': pid, 'tipo': c.get('tipo'), 'params': c, 'status': 'ok', 'resposta': None, 'erro': None,
         'criado_em': _iso_z(datetime.utcnow())}
    try:
        p['resposta'] = _executar_busca(c)
    except buscas.ErroBusca as e:
        return erro(str(e))
    except Exception as e:  # noqa: BLE001
        p['status'], p['erro'] = 'erro', f'{type(e).__name__}: {e}'
    p['respondido_em'] = _iso_z(datetime.utcnow())
    with _trava:
        _pedidos[pid] = p
        for velho in sorted(_pedidos)[:-50]:
            _pedidos.pop(velho)
    return p


@api.get('/busca')
def busca_ver(id: str = ''):
    if not id.isdigit():
        return erro('id inválido')
    p = _pedidos.get(int(id))
    return p or erro('pedido não encontrado', 404)


# ------------------------------------------------------------------ ocorrências

TIPOS_OCORRENCIA = ['Sistema fora', 'Falta de reposição', 'Falta de pessoas', 'Remanejamento', 'Equipamento', 'Outro']


def _ocorr(o):
    return {'id': o.id, 'data_turno': o.data_turno, 'divisao': o.divisao, 'inicio': o.inicio, 'fim': o.fim, 'tipo': o.tipo,
            'descricao': o.descricao, 'criado_em': _iso_z(o.criado_em)}


@api.get('/ocorrencias')
def ocorrencias(de: str = '', ate: str = ''):
    if not eh_data(de) or not eh_data(ate):
        return erro('período inválido')
    with sessao_local() as s:
        lista = s.scalars(select(Ocorrencia).where(Ocorrencia.data_turno >= de, Ocorrencia.data_turno <= ate)
                          .order_by(Ocorrencia.data_turno, Ocorrencia.inicio))
        return {'ocorrencias': [_ocorr(o) for o in lista]}


@api.post('/ocorrencias')
async def ocorrencia_nova(request: Request):
    c = await corpo(request)
    if not c or not eh_data(c.get('data_turno')) or not eh_hora(c.get('inicio')) or (c.get('fim') is not None and not eh_hora(c['fim'])) \
            or c.get('tipo') not in TIPOS_OCORRENCIA or (c.get('divisao') is not None and c['divisao'] not in DIVS) \
            or not isinstance(c.get('descricao') or '', str):
        return erro('ocorrência inválida')
    with sessao_local() as s:
        s.add(Ocorrencia(data_turno=c['data_turno'], divisao=c.get('divisao'), inicio=c['inicio'], fim=c.get('fim'), tipo=c['tipo'],
                         descricao=str(c.get('descricao') or '')[:300]))
    return {'ok': True}


@api.delete('/ocorrencias')
async def ocorrencia_apagar(request: Request):
    c = await corpo(request)
    if not c or not isinstance(c.get('id'), int):
        return erro('id inválido')
    with sessao_local() as s:
        s.execute(delete(Ocorrencia).where(Ocorrencia.id == c['id']))
    return {'ok': True}


# ------------------------------------------------------------------ produtividade (cartazes) e tabela colada

ARQ_DIV = {'APP/HDW': 'apparel', 'FTW': 'footwear', 'ECOM': 'ecommerce'}


@api.get('/produtividade/turnos')
def produtividade_turnos(request: Request):
    esc = esc_de(request)
    with sessao_local() as s:
        linhas = s.execute(select(Cartaz.data_turno, Cartaz.divisao, Cartaz.atualizado_em).where(Cartaz.escala == esc)).all()
    por = {}
    for dt, div, quando in linhas:
        por.setdefault(dt, []).append({'divisao': div, 'v': int(quando.timestamp() * 1000) if quando else 0})
    datas = sorted(por, reverse=True)[:10]
    ordem = list(ARQ_DIV)
    return {'turnos': [{'data_turno': d, 'cartazes': sorted(por[d], key=lambda c: ordem.index(c['divisao']))} for d in datas]}


@api.get('/produtividade/imagem')
def produtividade_imagem(request: Request, data_turno: str = '', divisao: str = ''):
    if not eh_data(data_turno) or divisao not in ARQ_DIV:
        return erro('divisão ou data inválida')
    with sessao_local() as s:
        c = s.scalars(select(Cartaz).filter_by(escala=esc_de(request), data_turno=data_turno, divisao=divisao)).first()
        if not c:
            return erro('cartaz não encontrado', 404)
        return Response(c.imagem, media_type='image/jpeg', headers={'Cache-Control': 'private, max-age=300'})


@api.get('/produtividade')
def produtividade_salvos(request: Request, data_turno: str = ''):
    if not eh_data(data_turno):
        return erro('data_turno inválida')
    with sessao_local() as s:
        divs = set(s.scalars(select(Cartaz.divisao).filter_by(escala=esc_de(request), data_turno=data_turno)))
    return {'salvos': [d for d in ARQ_DIV if d in divs]}


@api.post('/produtividade')
async def produtividade_salvar(request: Request):
    esc = esc_de(request)
    c = await corpo(request)
    if not c or c.get('divisao') not in ARQ_DIV or not eh_data(c.get('data_turno')):
        return erro('divisão ou data inválida')
    m = isinstance(c.get('imagem'), str) and re.match(r'^data:image/jpeg;base64,(.+)$', c['imagem'], re.S)
    if not m or len(m.group(1)) > 6.5 * 1024 * 1024:
        return erro('imagem inválida ou grande demais')
    img = base64.b64decode(m.group(1))
    with sessao_local() as s:
        x = s.scalars(select(Cartaz).filter_by(escala=esc, data_turno=c['data_turno'], divisao=c['divisao'])).first()
        if x:
            x.imagem, x.atualizado_em = img, agora()
        else:
            s.add(Cartaz(escala=esc, data_turno=c['data_turno'], divisao=c['divisao'], imagem=img))
    return {'ok': True, 'arquivo': f"{ESCALAS[esc]['pasta']}{c['data_turno']}/{ARQ_DIV[c['divisao']]}.jpg"}


@api.delete('/produtividade')
async def produtividade_apagar(request: Request):
    c = await corpo(request)
    if not c or c.get('divisao') not in ARQ_DIV or not eh_data(c.get('data_turno')):
        return erro('divisão ou data inválida')
    with sessao_local() as s:
        s.execute(delete(Cartaz).where(Cartaz.escala == esc_de(request), Cartaz.data_turno == c['data_turno'],
                                       Cartaz.divisao == c['divisao']))
    return {'ok': True}


@api.post('/produtividade/sincronizar')
async def produtividade_sincronizar(request: Request):
    """Tabela de produtividade colada (Power BI): vira o Top 10 hora a hora e fica no histórico (prod_picker)."""
    esc = esc_de(request)
    c = await corpo(request)
    if not c or c.get('divisao') not in DIVS or not eh_data(c.get('data_turno')) or not isinstance(c.get('linhas'), list) \
            or not isinstance(c.get('horas'), list):
        return erro('corpo inválido')
    horas = [h for h in c['horas'] if h in ESCALAS[esc]['horas']]
    if not horas:
        return erro(f"nenhuma hora do {ESCALAS[esc]['nome']} ({ESCALAS[esc]['horas'][0]}h–{ESCALAS[esc]['horas'][-1]}h) na tabela")
    pecas = lambda v: v if isinstance(v, int) and 0 <= v <= 100000 else 0  # noqa: E731
    por_user = {}
    for l in c['linhas']:
        if isinstance(l, dict) and isinstance(l.get('user'), str) and isinstance(l.get('valores'), dict):
            por_user[l['user'].strip().lower()] = l['valores']
    total = lambda v: sum(pecas(v.get(h)) for h in horas)  # noqa: E731
    top = sorted([(u, v) for u, v in por_user.items() if total(v) > 0], key=lambda x: -total(x[1]))[:10]
    if not top:
        return erro('tabela sem peças')
    nomes = {u for u, _ in top}
    dt, div = c['data_turno'], c['divisao']
    with sessao_local() as s:
        grade = s.scalars(select(Top10Hora).filter_by(escala=esc, data_turno=dt, divisao=div)).all()
        no_ranking = s.scalars(select(Top10.operador).filter_by(escala=esc, data_turno=dt, divisao=div)).all()
        grafia = {o.strip().lower(): o for o in list(no_ranking) + [g.operador for g in grade]}
        saem = sorted({g.operador for g in grade if g.operador.strip().lower() not in nomes})
        if saem:
            s.execute(delete(Top10Hora).where(Top10Hora.escala == esc, Top10Hora.data_turno == dt, Top10Hora.divisao == div,
                                              Top10Hora.operador.in_(saem)))
        ajustados = [grafia.get(u, u) for u, _ in top]
        existentes = {(g.operador, g.hora): g for g in grade if g.operador not in saem}
        for (u, v), nome in zip(top, ajustados):
            for h in horas:
                g = existentes.get((nome, h))
                if g:
                    g.pecas = pecas(v.get(h))
                else:
                    s.add(Top10Hora(escala=esc, data_turno=dt, divisao=div, operador=nome, hora=h, pecas=pecas(v.get(h))))
        s.execute(delete(ProdPicker).where(ProdPicker.escala == esc, ProdPicker.data_turno == dt, ProdPicker.divisao == div))
        for op, v in por_user.items():
            for h in horas:
                if pecas(v.get(h)) > 0:
                    s.add(ProdPicker(escala=esc, data_turno=dt, divisao=div, operador=op, hora=h, pecas=pecas(v.get(h))))
    return {'ok': True, 'ajustados': len(ajustados), 'naoAchados': saem}


# ------------------------------------------------------------------ % da meta por hora

@api.get('/meta-horas')
def meta_horas(request: Request, escala: str | None = None):
    esc = nome_escala(escala or esc_de(request))
    with sessao_local() as s:
        l = s.get(MetaHoras, esc)
        return {'escala': esc, 'horas': ESCALAS[esc]['horas'], 'pcts': l.pcts if l else None,
                'atualizado_em': _iso_z(l.atualizado_em) if l else None, 'atualizado_por': l.atualizado_por if l else None, 'pode': True}


@api.put('/meta-horas')
async def meta_horas_salvar(request: Request):
    c = await corpo(request)
    esc = nome_escala((c or {}).get('escala') or esc_de(request))
    horas = ESCALAS[esc]['horas']
    p = c and c.get('pcts')
    if not isinstance(p, dict):
        return erro('corpo inválido')
    pcts = {}
    for h, v in p.items():
        if h not in horas:
            return erro(f'hora {h} fora do turno')
        if v is None or v == '':
            continue
        try:
            n = float(v)
        except (TypeError, ValueError):
            return erro(f'porcentagem inválida às {h}h')
        if not 0 <= n <= 400:
            return erro(f'porcentagem inválida às {h}h')
        pcts[h] = round(n * 10) / 10
    if all(h in pcts for h in horas) and sum(pcts[h] for h in horas) <= 0:
        return erro('a soma das porcentagens não pode ser zero')
    with sessao_local() as s:
        l = s.get(MetaHoras, esc)
        if l:
            l.pcts, l.atualizado_em, l.atualizado_por = pcts, agora(), USUARIO
        else:
            s.add(MetaHoras(escala=esc, pcts=pcts, atualizado_por=USUARIO))
    return {'ok': True, 'escala': esc, 'pcts': pcts}


# ------------------------------------------------------------------ leituras que o site-v2 fazia direto no Supabase

@api.get('/manhattan-hora')
def manhattan_hora(request: Request, data_turno: str = ''):
    """Linhas {divisao, operador, hora, pecas} do turno (manhattan_hora). ?escala=T1|T2|T3"""
    if not eh_data(data_turno):
        return erro('data_turno inválido')
    esc = esc_de(request)
    with sessao_local() as s:
        q = select(ManhattanHora).where(ManhattanHora.escala == esc, ManhattanHora.data_turno == data_turno)
        return {'linhas': [{'divisao': r.divisao, 'operador': r.operador, 'hora': r.hora, 'pecas': r.pecas} for r in s.scalars(q)]}


@api.get('/producao-hora')
def producao_hora(request: Request, data_turno: str = ''):
    """Linhas {divisao, hora, pecas} do turno (t3_producao_hora)."""
    if not eh_data(data_turno):
        return erro('data_turno inválido')
    esc = esc_de(request)
    with sessao_local() as s:
        q = select(ProducaoHora).where(ProducaoHora.escala == esc, ProducaoHora.data_turno == data_turno)
        return {'linhas': [{'divisao': r.divisao, 'hora': r.hora, 'pecas': r.pecas} for r in s.scalars(q)]}


# ------------------------------------------------------------------ caixas no andar, monitor, prioridades

ANDARES_CAIXA = ['MT', 'M1', 'M2', 'M3']


def _pedido_container_size(andar):
    """Caixas (oLPNs por tamanho) que o Container size pede agora no andar (B2B + ALPAR)."""
    with sessao_local() as s:
        p = s.get(Painel, 'container_size')
        dados = p.dados if p else None
    total = {}
    for l in (dados or {}).get('andares') or []:
        if l.get('andar') == andar:
            for k, v in (l.get('olpns') or {}).items():
                total[k] = total.get(k, 0) + int(v or 0)
    return total


def _estoque_json(e):
    usadas = {}
    if e.andar:
        agora_pede = _pedido_container_size(e.andar)
        for k, v in (e.base or {}).items():
            u = max(0, int(v) - int(agora_pede.get(k, 0)))
            if u:
                usadas[k] = u
    caixas = {k: max(0, int(v) - usadas.get(k, 0)) for k, v in (e.caixas or {}).items()}
    return {'nome': e.nome, 'andar': e.andar, 'caixas': caixas, 'usadas': usadas, 'informado_em': _iso_z(e.informado_em),
            'atualizado_em': _iso_z(e.atualizado_em)}


@api.get('/estoque')
def estoque():
    with sessao_local() as s:
        linhas = s.scalars(select(EstoqueCaixas).order_by(EstoqueCaixas.andar, EstoqueCaixas.nome)).all()
        todos = [_estoque_json(e) for e in linhas]
    meu = next((l for l in todos if l['nome'] == USUARIO), None)
    return {'meu': meu, 'todos': [{**l, 'id': 'eu' if l['nome'] == USUARIO else l['nome']} for l in todos if l['andar']]}


@api.post('/estoque')
async def estoque_salvar(request: Request):
    c = await corpo(request)
    if not isinstance(c, dict):
        return erro('corpo inválido')
    andar = c.get('andar') if c.get('andar') in ANDARES_CAIXA else None
    nome = str(c.get('nome') or USUARIO)[:80]
    caixas = {}
    for k, v in (c.get('caixas') or {}).items():
        try:
            n = int(float(v))
        except (TypeError, ValueError):
            continue
        if re.fullmatch(r'C\d{2}', k) and 0 <= n < 100000:
            caixas[k] = n
    base = _pedido_container_size(andar) if andar else {}
    with sessao_local() as s:
        e = s.get(EstoqueCaixas, nome)
        if e is None:
            e = EstoqueCaixas(nome=nome)
            s.add(e)
        e.andar, e.caixas, e.base, e.informado_em, e.atualizado_em = andar, caixas, base, agora(), agora()
        s.flush()
        meu = _estoque_json(e)
    return {'ok': True, 'meu': meu}


STATUS_PRIO = ['ready', 'assigned', 'prog', 'feita', 'cancelada', 'nao', '']


@api.get('/prioridades')
def prioridades():
    with sessao_local() as s:
        p = s.get(Painel, 'prioridades')
        return (p.dados if p and p.dados else {'tarefas': []})


@api.post('/prioridades')
async def prioridades_salvar(request: Request):
    c = await corpo(request)
    if not c or not isinstance(c.get('tarefas'), list):
        return erro('corpo inválido')
    txt = lambda v, n: None if v in (None, '') else str(v)[:n]  # noqa: E731
    vistas, tarefas = set(), []
    for x in c['tarefas']:
        x = x if isinstance(x, dict) else {}
        t = str(x.get('t') or '').upper()
        if not re.fullmatch(r'[A-Z0-9_-]{3,40}', t) or t in vistas:
            continue
        vistas.add(t)
        picks = []
        for p in (x.get('picks') if isinstance(x.get('picks'), list) else [])[:4]:
            p = p if isinstance(p, dict) else {}
            if txt(p.get('tarefa'), 40):
                picks.append({'tarefa': txt(p.get('tarefa'), 40), 'carrinho': txt(p.get('carrinho'), 40), 'usuario': txt(p.get('usuario'), 60),
                              'status': p.get('status') if p.get('status') in STATUS_PRIO else '',
                              'totes': [str(z)[:40] for z in (p.get('totes') if isinstance(p.get('totes'), list) else [])[:12]]})
        ruas = []
        for r in (x.get('ruas') if isinstance(x.get('ruas'), list) else [])[:40]:
            try:
                n = float(r)
            except (TypeError, ValueError):
                continue
            if n.is_integer() and 0 <= n < 100000:
                ruas.append(int(n))
        tarefas.append({'t': t, 'local': txt(x.get('local'), 40), 'andar': x.get('andar') if x.get('andar') in ANDARES_CAIXA else None,
                        'status': x.get('status') if x.get('status') in STATUS_PRIO else '', 'bruto': txt(x.get('bruto'), 40),
                        'usuario': txt(x.get('usuario'), 60), 'carrinho': txt(x.get('carrinho'), 40), 'mudou': txt(x.get('mudou'), 30),
                        'picks': picks, 'cross': [str(z)[:40] for z in (x.get('cross') if isinstance(x.get('cross'), list) else [])[:12]],
                        'ruas': ruas})
        if len(tarefas) >= 1000:
            break
    dados = {'tarefas': tarefas, 'colado_em': txt(c.get('colado_em'), 30), 'verificado_em': txt(c.get('verificado_em'), 30), 'por': USUARIO}
    with sessao_local() as s:
        p = s.get(Painel, 'prioridades')
        if p:
            p.dados, p.atualizado_em = dados, agora()
        else:
            s.add(Painel(chave='prioridades', dados=dados))
    return {'ok': True}


@api.get('/prioridades/resumo')
def prioridades_resumo():
    dados = prioridades()
    por = {}
    for x in dados.get('tarefas') or []:
        if not x or not x.get('andar') or x.get('status') == 'cancelada':
            continue
        a = por.setdefault(x['andar'], {'andar': x['andar'], 'total': 0, 'feitas': 0, 'prog': 0, 'ready': 0})
        a['total'] += 1
        if x['status'] == 'feita':
            a['feitas'] += 1
        elif x['status'] in ('prog', 'assigned'):
            a['prog'] += 1
        elif x['status'] == 'ready':
            a['ready'] += 1
    return {'andares': [por[a] for a in ANDARES_CAIXA if a in por], 'verificado_em': dados.get('verificado_em')}


# ------------------------------------------------------------------ ocorrência de posição (aba Endereços)

OBS = ['Posição vazia', 'Sem cabeceira', 'Peça errada na posição', 'Outros']
IMG_TIPOS = {'image/png': 'png', 'image/jpeg': 'jpg', 'image/webp': 'webp'}
PASTA_FOTOS = os.path.join(config.PASTA_DADOS, 'fotos')


@api.get('/ocorr-pos/pickers')
def ocorr_pickers():
    with sessao_local() as s:
        lista = [{'name': p.name, 'login': p.login} for p in s.scalars(select(Pessoa).filter_by(role='picker', active=True).order_by(Pessoa.name))]
    return {'pickers': lista, 'responsavel': 'LOCAL', 'naLista': True}


@api.post('/ocorr-pos/pickers')
async def ocorr_picker_novo(request: Request):
    c = await corpo(request) or {}
    name = re.sub(r'\s+', ' ', str(c.get('name') or '').strip()).upper()
    login = str(c.get('login') or '').strip().lower()
    if not 3 <= len(name) <= 120 or not re.fullmatch(r"[^\W\d_ ][\w .'-]*", name) or re.search(r'\d|_', name):
        return erro('Digite o nome completo (só letras).')
    if login and not re.fullmatch(r'[a-z0-9._-]{1,60}', login):
        return erro('Login inválido (ex.: nome.sobrenome).')
    with sessao_local() as s:
        todos = s.scalars(select(Pessoa).filter_by(role='picker')).all()
        if login:
            dono = next((p for p in todos if p.active and (p.login or '').lower() == login and p.name.lower() != name.lower()), None)
            if dono:
                return erro(f'Esse login já é de {dono.name}.', 409)
        igual = next((p for p in todos if p.name.lower() == name.lower()), None)
        if igual:
            reativado, ja = not igual.active, igual.active
            igual.active = True
            if login and not igual.login:
                igual.login = login
            return {'picker': {'name': igual.name, 'login': igual.login}, 'reativado': reativado, 'jaExistia': ja}
        s.add(Pessoa(name=name, login=login or None, role='picker', active=True))
    return JSONResponse({'picker': {'name': name, 'login': login or None}, 'novo': True}, status_code=201)


@api.post('/ocorr-pos')
async def ocorr_pos(picker: str = Form(''), address: str = Form(''), obs: list[str] = Form([]), obs_other: str = Form(''),
                    photo: UploadFile | None = File(None)):
    picker, address, obs_other = picker.strip(), address.strip().upper(), obs_other.strip()
    obs = [o for o in OBS if o in obs]
    if not picker:
        return erro('Escolha o picker.')
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{2,59}', address):
        return erro('Endereço inválido.')
    if not obs:
        return erro('Marque ao menos uma observação.')
    if 'Outros' in obs and not obs_other:
        return erro('Descreva a observação em “Outros”.')
    if photo is None or photo.content_type not in IMG_TIPOS:
        return erro('Falta o print (PNG, JPG ou WEBP).')
    dados = await photo.read()
    if len(dados) > 10 * 1024 * 1024:
        return erro('A imagem passa de 10 MB.')
    with sessao_local() as s:
        p = s.scalars(select(Pessoa).filter_by(role='picker', active=True, name=picker)).first()
        if not p:
            return erro('Picker não está na lista de ativos.')
        mes = datetime.utcnow().strftime('%Y-%m')
        caminho = f'{mes}/{uuid.uuid4()}.{IMG_TIPOS[photo.content_type]}'
        os.makedirs(os.path.join(PASTA_FOTOS, mes), exist_ok=True)
        with open(os.path.join(PASTA_FOTOS, caminho), 'wb') as fh:
            fh.write(dados)
        r = RegistroPosicao(picker=p.name, coord='LOCAL', address=address, obs=obs, obs_other=obs_other[:300] if 'Outros' in obs else '',
                            photo_path=caminho)
        s.add(r)
        s.flush()
        rid = r.id
    return JSONResponse({'ok': True, 'id': rid, 'coord': 'LOCAL', 'enderecoCadastrado': True}, status_code=201)


@api.get('/ocorr-pos')
def ocorr_pos_lista():
    with sessao_local() as s:
        return {'registros': [{'id': r.id, 'picker': r.picker, 'address': r.address, 'obs': r.obs, 'obs_other': r.obs_other,
                               'photo_path': r.photo_path, 'criado_em': _iso_z(r.criado_em)}
                              for r in s.scalars(select(RegistroPosicao).order_by(RegistroPosicao.id.desc()).limit(200))]}


# ------------------------------------------------------------------ rotas do site-v2 que não existem nesta versão

@api.api_route('/{resto:path}', methods=['GET', 'POST', 'PUT', 'DELETE'])
def nao_tem(resto: str):
    fora = ('sugestoes', 'ia-uso', 'ler-foto', 'envio', 'radio', 'push', 'usuarios', 'minha-senha', 'online', 'agentes')
    if resto.split('/')[0] in fora:
        return erro('Não existe na versão local (sem IA, WhatsApp, rádio, push e login).', 404)
    return erro('rota não encontrada', 404)
