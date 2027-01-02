# -*- coding: utf-8 -*-
"""Painel T3 web: páginas montadas no servidor (FastAPI + Jinja2), sem build e sem Node. Usa o mesmo coletor, o
mesmo banco local e as mesmas contas do Streamlit (os dois podem rodar juntos: só um coletor lê o banco).

    python -m web      (ou rodar_web.bat)

Só a Produtividade, com o menu dela, abre em /prod.
Cada tela tem a página inteira (/visao) e o miolo (/parcial/visao): o navegador relê só o miolo a cada 30 s.
"""
from html import escape
from contextlib import asynccontextmanager

from fastapi import FastAPI, Form, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from painel import intervalo, servico

from . import ambiente as A
from . import dados as D
from . import paginas as P
from . import telas
from .ambiente import PAINEL, PASTA, PROD, PRONTAS, URL_STREAMLIT


@asynccontextmanager
async def ciclo_de_vida(_app):
    A.iniciar()
    yield


app = FastAPI(title='Painel T3', docs_url=None, redoc_url=None, lifespan=ciclo_de_vida)
app.add_middleware(GZipMiddleware, minimum_size=1500)
app.mount('/static', StaticFiles(directory=PASTA / 'static'), name='static')

tpl = Jinja2Templates(directory=PASTA / 'templates')
A.preparar(tpl.env)


def _escala(request):
    return A.escala(request.cookies)


def _base(request, ativa, site=PAINEL):
    return A.base(request.cookies, request.url.hostname, ativa, site)


def _pagina(request, nome, ativa, ctx, parcial, site=PAINEL):
    base = {'request': request, **_base(request, ativa, site)}
    return tpl.TemplateResponse(request, f'_{nome}.html' if parcial else f'{nome}.html', {**base, **ctx},
                                headers={'Cache-Control': 'no-store'})


# ------------------------------------------------------------------ páginas

@app.get('/', include_in_schema=False)
def inicio():
    return RedirectResponse(PAINEL.inicio)


@app.get('/visao', response_class=HTMLResponse)
def visao(request: Request):
    return _pagina(request, 'visao', 'visao', telas.visao(_escala(request)[1]), False)


@app.get('/parcial/visao', response_class=HTMLResponse)
def visao_parcial(request: Request):
    return _pagina(request, 'visao', 'visao', telas.visao(_escala(request)[1]), True)


@app.get('/batchs', response_class=HTMLResponse)
def batchs(request: Request):
    f = A.filtros_batchs(request.query_params)
    return _pagina(request, 'batchs', 'batchs', {**telas.batchs(**f), 'filtro': f, 'situacoes': telas.SITUACOES}, False)


@app.get('/parcial/batchs', response_class=HTMLResponse)
def batchs_parcial(request: Request):
    f = A.filtros_batchs(request.query_params)
    return _pagina(request, 'batchs', 'batchs', {**telas.batchs(**f), 'filtro': f}, True)


@app.get('/em-breve/{chave}', response_class=HTMLResponse)
def em_breve(request: Request, chave: str):
    if chave in PRONTAS:
        return RedirectResponse(f'/{chave}')
    if chave not in PAINEL.nomes:
        return RedirectResponse('/visao')
    return _pagina(request, 'em_breve', chave, {'tela': PAINEL.nomes[chave], 'url_st': URL_STREAMLIT.get(chave, chave)}, False)


@app.get('/parcial/status', response_class=HTMLResponse)
def status(request: Request):
    return tpl.TemplateResponse(request, '_status.html', {'request': request, **_base(request, '')}, headers={'Cache-Control': 'no-store'})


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


def _pedido(request, site=PAINEL):
    q = request.query_params
    return A.pedido({k: q.getlist(k) for k in q.keys()}, request.cookies, request.url.hostname, site)


def _tela(request, chave, parcial, site=PAINEL):
    return _pagina(request, 'tela', chave, A.contexto_tela(chave, _pedido(request, site)), parcial, site)


@app.get('/prod', include_in_schema=False)
def prod_inicio():
    return RedirectResponse(PROD.inicio)


@app.get('/prod/parcial/{chave}', response_class=HTMLResponse)
def prod_parcial(request: Request, chave: str):
    if chave not in PROD.nomes:
        return HTMLResponse('<div class="alerta">Tela não encontrada.</div>', status_code=404)
    return _tela(request, chave, True, PROD)


@app.get('/prod/{chave}', response_class=HTMLResponse)
def prod_tela(request: Request, chave: str):
    return _tela(request, chave, False, PROD) if chave in PROD.nomes else RedirectResponse(PROD.inicio)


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
    if chave in PROD.nomes:
        return RedirectResponse(f'{PROD.raiz}/{chave}')
    if chave not in P.TELAS:
        return RedirectResponse('/em-breve/' + chave if chave in PAINEL.nomes else '/visao')
    return _tela(request, chave, False)


@app.post('/acoes/{chave}/{nome}')
async def tela_acao(request: Request, chave: str, nome: str):
    """Formulário das telas: roda a ação e volta para a tela (o endereço de onde veio) com a mensagem."""
    form = await request.form()
    return RedirectResponse(A.executar(chave, nome, _pedido(request), form, request.headers.get('referer')), status_code=303)


@app.exception_handler(Exception)
async def _erro(request: Request, exc: Exception):
    msg = f'{type(exc).__name__}: {exc}'
    if request.url.path.startswith('/parcial/'):
        return HTMLResponse(f'<div class="aviso ruim">Erro ao montar a tela: {escape(msg)}</div>', status_code=500)
    return JSONResponse({'erro': msg}, status_code=500)
