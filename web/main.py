# -*- coding: utf-8 -*-
"""Painel T3 web: páginas montadas no servidor (FastAPI + Jinja2), sem build e sem Node. Usa o mesmo coletor, o
mesmo banco local e as mesmas contas do Streamlit (os dois podem rodar juntos: só um coletor lê o banco).

    python -m web      (ou rodar_web.bat)

Cada tela tem a página inteira (/visao) e o miolo (/parcial/visao): o navegador relê só o miolo a cada 30 s.
"""
import inspect
import os
from html import escape
from urllib.parse import parse_qsl, urlencode, urlparse
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from painel import calculos as C
from painel import config, intervalo, servico
from painel.db import local
from painel.manhattan.consultas import agora_local
from painel.models_local import BaseLocal
from painel.turno import ESCALAS, rotulo_horario

from . import dados as D
from . import paginas as P
from . import telas
from .icones import icone

PASTA = Path(__file__).resolve().parent
PORTA_STREAMLIT = int(os.environ.get('PAINEL_PORTA_STREAMLIT') or 8501)


@asynccontextmanager
async def ciclo_de_vida(_app):
    """Igual ao iniciar() do app.py: tabelas locais, dados de exemplo (demo), coletor e histórico das WRPICK."""
    BaseLocal.metadata.create_all(local)
    if config.DEMO:
        from painel.demo import semear
        semear.garantir()
    if os.environ.get('PAINEL_SEM_COLETOR') != '1':
        from painel.servicos import coletor
        coletor.iniciar()   # se o Streamlit já coleta nesta pasta de dados, este só lê o banco local
    from painel.servicos import ciclos
    ciclos.iniciar()
    yield


app = FastAPI(title='Painel T3', docs_url=None, redoc_url=None, lifespan=ciclo_de_vida)
app.add_middleware(GZipMiddleware, minimum_size=1500)
app.mount('/static', StaticFiles(directory=PASTA / 'static'), name='static')

tpl = Jinja2Templates(directory=PASTA / 'templates')
def _md(txt):
    """Texto com **negrito** e `código` (o resto escapado)."""
    import re
    from markupsafe import Markup, escape as esc
    t = str(esc(txt if txt is not None else ''))
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'`(.+?)`', r'<code>\1</code>', t)
    t = re.sub(r'(?<![\w*])\*([^*]+?)\*(?![\w*])', r'<i>\1</i>', t)
    return Markup(t)


tpl.env.filters.update(fmt=C.fmt, pct=C.fmt_pct, hhmm=C.hhmm, duracao=C.duracao, md=_md)
tpl.env.globals.update(ANDARES=C.ANDARES, ATUALIZA_S=D.ATUALIZA_S, icone=icone)

# Menu: (nome, chave, ícone). As telas que já estão na web abrem nelas (PRONTAS); as outras abrem a página "em breve"
# deste painel, com um link para a mesma tela no Streamlit. A chave é o endereço da tela no Streamlit.
MENU = [
    ('Painel', [('Visão geral', 'visao', 'casa'), ('Notificações', 'notificacoes', 'sino')]),
    ('Análise', [('Ranking Top 10', 'ranking', 'trofeu'), ('Análise', 'analise', 'grafico'), ('Produtividade', 'produtividade', 'pessoas'),
                 ('Pickers por andar', 'andares', 'camadas'), ('Prioridades', 'prioridades', 'estrela')]),
    ('Ferramentas', [('Container', 'container', 'busca'), ('Multinível', 'multinivel', 'escada'), ('Endereços', 'enderecos', 'pino'),
                     ('Caixas', 'caixas', 'caixa')]),
    ('Monitoramento', [('Liberadas E-com', 'liberadas', 'lista'), ('Pick cart', 'pickcart', 'carrinho'), ('BY ORDER', 'byorder', 'recibo'),
                       ('Persona', 'persona', 'pessoa'), ('B2B Assigned', 'b2bassigned', 'prancheta')]),
    ('Putwall', [('Resource batch', 'batch', 'cesto'), ('Batchs', 'batchs', 'pastas'), ('Consolidação', 'consolidacao', 'grade'),
                 ('WRPICK Ready', 'wrready', 'check'), ('Rastreio de tote', 'rastreio', 'radar')]),
    ('Configurar', [('Meta do turno', 'meta', 'ajuste'), ('Conferir efetividade', 'conferir-efetividade', 'pulso'),
                    ('Produtividade por transação', 'produtividade-transacao', 'pessoas')]),
]
PRONTAS = {'visao', 'batchs'} | set(P.TELAS)
tpl.env.globals['PRONTAS'] = PRONTAS
NOME_TELA = {k: n for _, itens in MENU for n, k, _ in itens}
URL_STREAMLIT = {'visao': 'inicio', 'batchs': 'batches'}   # chave daqui -> endereço no Streamlit, quando é diferente


def _logo():
    """Logo da empresa, se alguém colocar o arquivo em web/static/ (logo.svg ou logo.png)."""
    for nome in ('logo.svg', 'logo.png'):
        if (PASTA / 'static' / nome).is_file():
            return f'/static/{nome}'
    return None


def _escala(request):
    escolhida = request.cookies.get('turno', 'Automático')
    return escolhida if escolhida in D.OPCOES_ESCALA else 'Automático', D.escala(escolhida)


def _base(request, ativa):
    escolhida, esc = _escala(request)
    ok, texto, aviso = D.coletor_info()
    e = ESCALAS[esc]
    return {
        'request': request, 'ativa': ativa, 'menu': MENU, 'logo': _logo(), 'demo': config.DEMO,
        'streamlit': f'http://{request.url.hostname}:{PORTA_STREAMLIT}',
        'turnos': D.OPCOES_ESCALA, 'turno_escolhido': escolhida, 'esc': esc,
        'faixa': rotulo_horario(esc), 'agora': agora_local().strftime('%d/%m %H:%M'),
        'coletor_ok': ok, 'coletor_texto': texto, 'coletor_aviso': aviso,
        'intervalos': intervalo.OPCOES_MIN, 'intervalo': intervalo.minutos(),
    }


def _pagina(request, nome, ativa, ctx, parcial):
    base = _base(request, ativa)
    return tpl.TemplateResponse(request, f'_{nome}.html' if parcial else f'{nome}.html', {**base, **ctx},
                                headers={'Cache-Control': 'no-store'})


# ------------------------------------------------------------------ páginas

@app.get('/', include_in_schema=False)
def inicio():
    return RedirectResponse('/visao')


@app.get('/visao', response_class=HTMLResponse)
def visao(request: Request):
    return _pagina(request, 'visao', 'visao', telas.visao(_escala(request)[1]), False)


@app.get('/parcial/visao', response_class=HTMLResponse)
def visao_parcial(request: Request):
    return _pagina(request, 'visao', 'visao', telas.visao(_escala(request)[1]), True)


def _filtros_batchs(request):
    q = request.query_params
    return {'andar': q.get('andar', 'Todos'), 'situacao': q.get('situacao', 'Todos'), 'busca': q.get('busca', '')[:300]}


@app.get('/batchs', response_class=HTMLResponse)
def batchs(request: Request):
    f = _filtros_batchs(request)
    return _pagina(request, 'batchs', 'batchs', {**telas.batchs(**f), 'filtro': f, 'situacoes': telas.SITUACOES}, False)


@app.get('/parcial/batchs', response_class=HTMLResponse)
def batchs_parcial(request: Request):
    f = _filtros_batchs(request)
    return _pagina(request, 'batchs', 'batchs', {**telas.batchs(**f), 'filtro': f}, True)


@app.get('/em-breve/{chave}', response_class=HTMLResponse)
def em_breve(request: Request, chave: str):
    if chave in PRONTAS:
        return RedirectResponse(f'/{chave}')
    if chave not in NOME_TELA:
        return RedirectResponse('/visao')
    return _pagina(request, 'em_breve', chave, {'tela': NOME_TELA[chave], 'url_st': URL_STREAMLIT.get(chave, chave)}, False)


@app.get('/parcial/status', response_class=HTMLResponse)
def status(request: Request):
    return tpl.TemplateResponse(request, '_status.html', _base(request, ''), headers={'Cache-Control': 'no-store'})


# ------------------------------------------------------------------ ações

@app.post('/acoes/ler-agora')
def ler_agora():
    """Lê o Manhattan agora (espera terminar) e limpa o cache das telas."""
    erros = servico.ler_banco_agora()
    D.limpar()
    return {'ok': not erros, 'erros': erros}


@app.post('/acoes/intervalo')
def salvar_intervalo(minutos: int = Form(...)):
    try:
        intervalo.salvar(minutos)
    except ValueError as e:
        return JSONResponse({'ok': False, 'erro': str(e)}, status_code=400)
    D.limpar()
    return {'ok': True, 'minutos': intervalo.minutos()}


# ------------------------------------------------------------------ telas montadas com blocos (web/paginas)


def _pedido(request):
    q = request.query_params
    return P.Pedido(q={k: q.get(k) for k in q.keys()}, esc=_escala(request)[1], multi={k: q.getlist(k) for k in q.keys()},
                    host=request.url.hostname or '')


def _tela(request, chave, parcial):
    t = P.TELAS[chave]
    r = t.fn(_pedido(request)) or {}
    ctx = {'chave': chave, 'titulo': t.titulo, 'cada': r.get('cada', t.cada), 'blocos': r.get('blocos') or [],
           'filtros': r.get('filtros') or [], 'topo': r.get('topo') or [], 'usa_coletor': r.get('usa_coletor', t.coletor),
           'msg': request.query_params.get('msg', '')[:400], 'msg_tom': request.query_params.get('tom', 'ok')}
    return _pagina(request, 'tela', chave, ctx, parcial)


@app.get('/cartaz', response_class=HTMLResponse, include_in_schema=False)
def cartaz(request: Request):
    from .paginas.analise import html_cartaz
    return HTMLResponse(html_cartaz(_escala(request)[1]), headers={'Cache-Control': 'no-store'})


@app.get('/parcial/{chave}', response_class=HTMLResponse)
def tela_parcial(request: Request, chave: str):
    if chave not in P.TELAS:
        return HTMLResponse('<div class="alerta">Tela não encontrada.</div>', status_code=404)
    return _tela(request, chave, True)


@app.get('/{chave}', response_class=HTMLResponse)
def tela_inteira(request: Request, chave: str):
    if chave not in P.TELAS:
        return RedirectResponse('/em-breve/' + chave if chave in NOME_TELA else '/visao')
    return _tela(request, chave, False)


@app.post('/acoes/{chave}/{nome}')
async def tela_acao(request: Request, chave: str, nome: str):
    """Formulário das telas: roda a ação e volta para a tela (o endereço de onde veio) com a mensagem."""
    fn = P.ACOES.get((chave, nome))
    if not fn:
        return RedirectResponse('/visao', status_code=303)
    form = await request.form()
    volta = urlparse(form.get('volta') or request.headers.get('referer') or f'/{chave}')
    q = {k: v for k, v in parse_qsl(volta.query) if k not in ('msg', 'tom')}
    try:
        r = fn(_pedido(request), form)
        if inspect.isawaitable(r):
            r = await r
        msg, extra = (r if isinstance(r, tuple) else (r, {}))
        q.update(extra or {})
        q.update(msg=msg or 'Feito.', tom='ok')
    except servico.ErroEntrada as e:
        q.update(msg=str(e), tom='ruim')
    except Exception as e:  # noqa: BLE001
        q.update(msg=f'Erro: {e}', tom='ruim')
    caminho = volta.path if volta.path.startswith('/') and not volta.path.startswith('//') else f'/{chave}'
    return RedirectResponse(caminho + '?' + urlencode(q), status_code=303)


@app.exception_handler(Exception)
async def _erro(request: Request, exc: Exception):
    msg = f'{type(exc).__name__}: {exc}'
    if request.url.path.startswith('/parcial/'):
        return HTMLResponse(f'<div class="aviso ruim">Erro ao montar a tela: {escape(msg)}</div>', status_code=500)
    return JSONResponse({'erro': msg}, status_code=500)
