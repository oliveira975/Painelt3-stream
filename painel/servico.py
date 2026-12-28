# -*- coding: utf-8 -*-
"""O que as páginas leem e gravam (era a API /api do servidor FastAPI): funções simples, chamadas direto
pelo Streamlit. Tudo do Manhattan é só leitura; o que se grava fica no banco local (SQLite)."""
import base64
import re
from datetime import datetime

from sqlalchemy import delete, select

from . import config, intervalo
from .db import sessao_local
from .manhattan import buscas
from .manhattan.cache import esquecer
from .models_local import (Cartaz, EstoqueCaixas, ManhattanHora, Meta, MetaHoras, Oculto, Painel, Pessoa, ProdPicker,
                           ProducaoHora, RegistroPosicao, TempoOperador, Top10, Top10Hora, agora)
from .servicos import coletor
from .servicos.estado import estado_turno
from .turno import DIVS, ESCALAS, escala as nome_escala, turno_atual, turno_da_meta

USUARIO = 'local'
eh_data = lambda s: isinstance(s, str) and re.fullmatch(r'\d{4}-\d{2}-\d{2}', s) is not None  # noqa: E731


class ErroEntrada(ValueError):
    """Dado digitado inválido (a página mostra a mensagem)."""


def _iso_z(dt):
    return dt.strftime('%Y-%m-%dT%H:%M:%S') + 'Z' if dt else None


# ------------------------------------------------------------------ turno e fotos

def turno(esc, data_turno=None):
    esc = nome_escala(esc)
    e = estado_turno(esc, data_turno if eh_data(data_turno) else None)
    e['escala'] = esc
    e['coletor'] = {k: coletor.estado_publico().get(k) for k in ('ultimo_ciclo', 'duracao_s', 'erros', 'fonte_producao')}
    e['coletor']['intervalo_min'] = intervalo.minutos()
    return e


CHAVES_PAINEL = ['em_progresso', 'resource_batch', 'container_size', 'b2b_assigned', 'agente', 'para_montar', 'para_montar_byorder',
                 'para_montar_alpar', 'para_montar_held', 'pick_cart', 'extras_ecom', 'para_montar_persona', 'totes_batch', 'consolidacao',
                 'fonte_producao', 'ecom_ready', 't1_fonte_producao', 't2_fonte_producao', 'marshall_fonte_producao']


def painel(chave):
    """Foto gravada pelo coletor: {'dados', 'atualizado_em'}."""
    if chave not in CHAVES_PAINEL:
        raise ErroEntrada('chave inválida')
    with sessao_local() as s:
        p = s.get(Painel, chave)
        if not p:
            return {'dados': None, 'atualizado_em': None}
        dados = dict(p.dados) if isinstance(p.dados, dict) else p.dados
        quando = _iso_z(p.atualizado_em)
    if chave == 'ecom_ready' and dados:
        dados.pop('vistos', None)
    return {'dados': dados, 'atualizado_em': quando}


def ler_banco_agora():
    """Lê o banco agora, sem esperar o próximo ciclo do coletor, e só volta quando a leitura terminou
    (se a leitura automática estiver no meio, espera ela e lê de novo). Devolve os erros da leitura."""
    esquecer()
    coletor.ciclo()
    return dict(coletor.estado.get('erros') or {})


def status_coletor():
    return {**coletor.estado_publico(), 'demo': config.DEMO}


# ------------------------------------------------------------------ meta

def salvar_meta(esc, meta, data_turno=None):
    esc = nome_escala(esc)
    valores = {}
    for d in DIVS + ['BYORDER']:
        v = meta.get(d)
        if v in (None, ''):
            continue
        try:
            n = int(v)
        except (TypeError, ValueError):
            raise ErroEntrada(f'meta inválida em {d}')
        if not 0 <= n <= 1_000_000:
            raise ErroEntrada(f'meta inválida em {d}')
        valores[d] = n
    if not valores:
        raise ErroEntrada('nenhuma meta')
    t = data_turno if eh_data(data_turno) else turno_da_meta(esc)
    with sessao_local() as s:
        for d, n in valores.items():
            m = s.scalars(select(Meta).filter_by(escala=esc, data_turno=t, divisao=d)).first()
            if m:
                m.meta = n
            else:
                s.add(Meta(escala=esc, data_turno=t, divisao=d, meta=n))
    return t


def metas_do_turno(esc, data_turno=None):
    esc = nome_escala(esc)
    t = data_turno if eh_data(data_turno) else turno_da_meta(esc)
    with sessao_local() as s:
        return t, {m.divisao: m.meta for m in s.scalars(select(Meta).filter_by(escala=esc, data_turno=t))}


def meta_horas(esc):
    esc = nome_escala(esc)
    with sessao_local() as s:
        l = s.get(MetaHoras, esc)
        return {'escala': esc, 'horas': ESCALAS[esc]['horas'], 'pcts': l.pcts if l else None,
                'atualizado_em': _iso_z(l.atualizado_em) if l else None}


def salvar_meta_horas(esc, p):
    esc = nome_escala(esc)
    horas = ESCALAS[esc]['horas']
    pcts = {}
    for h, v in p.items():
        if h not in horas:
            raise ErroEntrada(f'hora {h} fora do turno')
        if v is None or v == '':
            continue
        try:
            n = float(v)
        except (TypeError, ValueError):
            raise ErroEntrada(f'porcentagem inválida às {h}h')
        if not 0 <= n <= 400:
            raise ErroEntrada(f'porcentagem inválida às {h}h')
        pcts[h] = round(n * 10) / 10
    if all(h in pcts for h in horas) and sum(pcts[h] for h in horas) <= 0:
        raise ErroEntrada('a soma das porcentagens não pode ser zero')
    with sessao_local() as s:
        l = s.get(MetaHoras, esc)
        if l:
            l.pcts, l.atualizado_em, l.atualizado_por = pcts, agora(), USUARIO
        else:
            s.add(MetaHoras(escala=esc, pcts=pcts, atualizado_por=USUARIO))
    return pcts


# ------------------------------------------------------------------ ranking: ocultos e ajuste do top 10

def salvar_ocultos(lista):
    with sessao_local() as s:
        s.execute(delete(Oculto))
        vistos = set()
        for d, op in lista:
            if d in DIVS and op and (d, op) not in vistos:
                vistos.add((d, op))
                s.add(Oculto(divisao=d, operador=op))


def salvar_top10_hora(esc, divisao, operador, hora, pecas):
    esc = nome_escala(esc)
    if divisao not in DIVS or not operador or hora not in ESCALAS[esc]['horas']:
        raise ErroEntrada('dados inválidos')
    if not isinstance(pecas, int) or not 0 <= pecas <= 1_000_000:
        raise ErroEntrada('peças inválidas')
    t = turno_atual(esc)
    with sessao_local() as s:
        r = s.scalars(select(Top10Hora).filter_by(escala=esc, data_turno=t, divisao=divisao, operador=operador, hora=hora)).first()
        if r:
            r.pecas = pecas
        else:
            s.add(Top10Hora(escala=esc, data_turno=t, divisao=divisao, operador=operador, hora=hora, pecas=pecas))


def sincronizar_produtividade(esc, divisao, data_turno, horas, linhas):
    """Tabela de produtividade colada (Power BI): vira o Top 10 hora a hora e fica no histórico (prod_picker).
    linhas = [{'user', 'valores': {hora: peças}}]."""
    esc = nome_escala(esc)
    if divisao not in DIVS or not eh_data(data_turno):
        raise ErroEntrada('divisão ou data inválida')
    horas = [h for h in horas if h in ESCALAS[esc]['horas']]
    if not horas:
        raise ErroEntrada(f"nenhuma hora do {ESCALAS[esc]['nome']} ({ESCALAS[esc]['horas'][0]}h–{ESCALAS[esc]['horas'][-1]}h) na tabela")
    pecas = lambda v: v if isinstance(v, int) and 0 <= v <= 100000 else 0  # noqa: E731
    por_user = {}
    for l in linhas:
        if isinstance(l.get('user'), str) and isinstance(l.get('valores'), dict):
            por_user[l['user'].strip().lower()] = l['valores']
    total = lambda v: sum(pecas(v.get(h)) for h in horas)  # noqa: E731
    top = sorted([(u, v) for u, v in por_user.items() if total(v) > 0], key=lambda x: -total(x[1]))[:10]
    if not top:
        raise ErroEntrada('tabela sem peças')
    nomes = {u for u, _ in top}
    dt, div = data_turno, divisao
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
    return {'ajustados': len(ajustados), 'nao_achados': saem}


def manhattan_hora(esc, data_turno):
    with sessao_local() as s:
        q = select(ManhattanHora).where(ManhattanHora.escala == nome_escala(esc), ManhattanHora.data_turno == data_turno)
        return [{'divisao': r.divisao, 'operador': r.operador, 'hora': r.hora, 'pecas': r.pecas} for r in s.scalars(q)]


def tempo_operador(esc, data_turno):
    """{operador: tempos (colunas de TempoOperador)} do turno (vazio nos turnos gravados antes de existir)."""
    with sessao_local() as s:
        q = select(TempoOperador).where(TempoOperador.escala == nome_escala(esc), TempoOperador.data_turno == data_turno)
        return {r.operador: {c: getattr(r, c) for c in ('primeiro', 'ultimo', 'lido_em', 'seg_coletando', 'seg_refeicao')}
                for r in s.scalars(q)}


def producao_hora(esc, data_turno):
    with sessao_local() as s:
        q = select(ProducaoHora).where(ProducaoHora.escala == nome_escala(esc), ProducaoHora.data_turno == data_turno)
        return [{'divisao': r.divisao, 'hora': r.hora, 'pecas': r.pecas} for r in s.scalars(q)]


def turnos_gravados(esc, n=15):
    """Datas de turno com produção gravada (para ver turnos anteriores)."""
    with sessao_local() as s:
        datas = s.scalars(select(ProducaoHora.data_turno).where(ProducaoHora.escala == nome_escala(esc))
                          .distinct().order_by(ProducaoHora.data_turno.desc()).limit(n)).all()
    return list(datas)


# ------------------------------------------------------------------ cartazes de produtividade (imagens salvas)

ARQ_DIV = {'APP/HDW': 'apparel', 'FTW': 'footwear', 'ECOM': 'ecommerce'}


def cartazes(esc):
    with sessao_local() as s:
        linhas = s.execute(select(Cartaz.data_turno, Cartaz.divisao).where(Cartaz.escala == nome_escala(esc))).all()
    por = {}
    for dt, div in linhas:
        por.setdefault(dt, []).append(div)
    return {d: [x for x in ARQ_DIV if x in por[d]] for d in sorted(por, reverse=True)[:10]}


def cartaz_imagem(esc, data_turno, divisao):
    with sessao_local() as s:
        c = s.scalars(select(Cartaz).filter_by(escala=nome_escala(esc), data_turno=data_turno, divisao=divisao)).first()
        return c.imagem if c else None


def salvar_cartaz(esc, data_turno, divisao, jpeg):
    if divisao not in ARQ_DIV or not eh_data(data_turno):
        raise ErroEntrada('divisão ou data inválida')
    if not jpeg or len(jpeg) > 5 * 1024 * 1024:
        raise ErroEntrada('imagem inválida ou grande demais')
    esc = nome_escala(esc)
    with sessao_local() as s:
        x = s.scalars(select(Cartaz).filter_by(escala=esc, data_turno=data_turno, divisao=divisao)).first()
        if x:
            x.imagem, x.atualizado_em = jpeg, agora()
        else:
            s.add(Cartaz(escala=esc, data_turno=data_turno, divisao=divisao, imagem=jpeg))


def apagar_cartaz(esc, data_turno, divisao):
    with sessao_local() as s:
        s.execute(delete(Cartaz).where(Cartaz.escala == nome_escala(esc), Cartaz.data_turno == data_turno, Cartaz.divisao == divisao))


# ------------------------------------------------------------------ buscas (Ferramentas)

def _codigos(txt, padrao=r'^[A-Z0-9_-]{3,40}$'):
    return list(dict.fromkeys(x for x in re.split(r'[\s,;]+', str(txt or '').upper()) if re.fullmatch(padrao, x)))


def buscar_container(container, todos=False):
    container = str(container or '').strip().upper()
    if not re.fullmatch(r'[A-Z0-9_-]{3,40}', container):
        raise ErroEntrada('Container inválido.')
    return buscas.planned_container(container, 'todos' if todos else '3000')


def buscar_tarefas(texto):
    tarefas = _codigos(texto)
    if not tarefas:
        raise ErroEntrada('Cole ao menos uma tarefa.')
    return buscas.rastrear_tarefas(tarefas)


def buscar_enderecos(texto, andar=''):
    locais = _codigos(texto, r'^[A-Z0-9][A-Z0-9-]{0,39}$')
    if not locais:
        raise ErroEntrada('Digite ao menos um endereço.')
    if len(locais) > 20:
        raise ErroEntrada('No máximo 20 endereços por busca.')
    return buscas.enderecos(','.join(locais), andar if andar in ('MT', 'M1', 'M2', 'M3') else '')


def buscar_totes(texto, horas=12):
    totes = _codigos(texto)
    if not totes:
        raise ErroEntrada('Cole ao menos um tote.')
    if len(totes) > 100:
        raise ErroEntrada('No máximo 100 totes por busca.')
    return buscas.rastrear_totes(totes, max(1, min(72, int(horas or 12))))


# ------------------------------------------------------------------ caixas no andar (estoque do PS)

ANDARES_CAIXA = ['MT', 'M1', 'M2', 'M3']


def _pedido_container_size(andar):
    p = painel('container_size')['dados'] or {}
    total = {}
    for l in p.get('andares') or []:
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
    return {'nome': e.nome, 'andar': e.andar, 'caixas': caixas, 'usadas': usadas, 'informado_em': _iso_z(e.informado_em)}


def estoque():
    with sessao_local() as s:
        return [_estoque_json(e) for e in s.scalars(select(EstoqueCaixas).order_by(EstoqueCaixas.andar, EstoqueCaixas.nome))]


def salvar_estoque(nome, andar, caixas_in):
    andar = andar if andar in ANDARES_CAIXA else None
    nome = str(nome or USUARIO)[:80]
    caixas = {}
    for k, v in (caixas_in or {}).items():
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


# ------------------------------------------------------------------ prioridades (lista colada)

STATUS_PRIO = ['ready', 'assigned', 'prog', 'feita', 'cancelada', 'nao', '']


def prioridades():
    with sessao_local() as s:
        p = s.get(Painel, 'prioridades')
        return (p.dados if p and p.dados else {'tarefas': []})


def salvar_prioridades(dados):
    with sessao_local() as s:
        p = s.get(Painel, 'prioridades')
        if p:
            p.dados, p.atualizado_em = dados, agora()
        else:
            s.add(Painel(chave='prioridades', dados=dados))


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


def pickers():
    with sessao_local() as s:
        return [{'name': p.name, 'login': p.login} for p in s.scalars(select(Pessoa).filter_by(role='picker', active=True).order_by(Pessoa.name))]


def novo_picker(name, login=''):
    name = re.sub(r'\s+', ' ', str(name or '').strip()).upper()
    login = str(login or '').strip().lower()
    if not 3 <= len(name) <= 120 or re.search(r'\d|_', name):
        raise ErroEntrada('Digite o nome completo (só letras).')
    if login and not re.fullmatch(r'[a-z0-9._-]{1,60}', login):
        raise ErroEntrada('Login inválido (ex.: nome.sobrenome).')
    with sessao_local() as s:
        todos = s.scalars(select(Pessoa).filter_by(role='picker')).all()
        igual = next((p for p in todos if p.name.lower() == name.lower()), None)
        if igual:
            igual.active = True
            if login and not igual.login:
                igual.login = login
            return
        s.add(Pessoa(name=name, login=login or None, role='picker', active=True))


def registrar_posicao(picker, endereco, obs, obs_outro, foto_bytes, foto_ext):
    import os
    import uuid
    endereco, obs_outro = str(endereco or '').strip().upper(), str(obs_outro or '').strip()
    obs = [o for o in OBS if o in (obs or [])]
    if not picker:
        raise ErroEntrada('Escolha o picker.')
    if not re.fullmatch(r'[A-Z0-9][A-Z0-9-]{2,59}', endereco):
        raise ErroEntrada('Endereço inválido.')
    if not obs:
        raise ErroEntrada('Marque ao menos uma observação.')
    if 'Outros' in obs and not obs_outro:
        raise ErroEntrada('Descreva a observação em “Outros”.')
    if not foto_bytes:
        raise ErroEntrada('Falta o print (PNG, JPG ou WEBP).')
    if len(foto_bytes) > 10 * 1024 * 1024:
        raise ErroEntrada('A imagem passa de 10 MB.')
    mes = datetime.utcnow().strftime('%Y-%m')
    caminho = f'{mes}/{uuid.uuid4()}.{foto_ext}'
    pasta = os.path.join(config.PASTA_DADOS, 'fotos', mes)
    os.makedirs(pasta, exist_ok=True)
    with open(os.path.join(config.PASTA_DADOS, 'fotos', caminho), 'wb') as fh:
        fh.write(foto_bytes)
    with sessao_local() as s:
        s.add(RegistroPosicao(picker=picker, coord='LOCAL', address=endereco, obs=obs,
                              obs_other=obs_outro[:300] if 'Outros' in obs else '', photo_path=caminho))


def registros_posicao():
    with sessao_local() as s:
        return [{'id': r.id, 'picker': r.picker, 'endereco': r.address, 'obs': ', '.join(r.obs or []), 'outro': r.obs_other,
                 'foto': r.photo_path, 'criado_em': _iso_z(r.criado_em)}
                for r in s.scalars(select(RegistroPosicao).order_by(RegistroPosicao.id.desc()).limit(200))]


def ler_base64(b):
    return base64.b64encode(b).decode()
