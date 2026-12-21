# -*- coding: utf-8 -*-
"""Painel T3 web: API FastAPI + o front React (frontend/dist) no mesmo servidor, com o mesmo coletor e o mesmo
banco local do Streamlit.

    python -m uvicorn painel.web.main:app --port 3012      (ou rodar_web.bat)
"""
import os
import threading
import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from .. import config
from ..db import local
from ..models_local import BaseLocal
from .api import api
from ..servicos import coletor


@asynccontextmanager
async def ciclo_de_vida(_app):
    BaseLocal.metadata.create_all(local)
    if config.DEMO:
        from ..demo import semear
        semear.garantir()
    if os.environ.get('PAINEL_SEM_COLETOR') != '1':
        coletor.iniciar()   # se o Streamlit já coleta nesta pasta de dados, este só lê o banco local
    yield


app = FastAPI(title='Painel T3 local', version='1.0', lifespan=ciclo_de_vida)
app.include_router(api)

# ------------------------------------------------------------------ cache curto das leituras
# Cada navegador relê o turno e as fotos a cada 30 s; com o cache, 10 pessoas olhando dão a carga de uma:
# a mesma resposta (mesma URL e mesmo turno escolhido) é reaproveitada por CACHE_LEITURA_S. Qualquer gravação
# (POST/PUT/DELETE) limpa o cache, para quem grava ver o que gravou.
CACHE_LEITURA_S = 5.0
LEITURAS = ('/api/turno', '/api/painel', '/api/prioridades/resumo', '/api/coletor', '/api/producao-hora', '/api/manhattan-hora')
_cache, _trava = {}, threading.Lock()


@app.middleware('http')
async def cache_e_cabecalhos(request: Request, call_next):
    caminho = request.url.path
    if request.method != 'GET':
        if caminho.startswith('/api/'):
            with _trava:
                _cache.clear()
        return await call_next(request)
    if caminho.startswith('/assets/'):
        resp = await call_next(request)
        resp.headers['Cache-Control'] = 'public, max-age=31536000, immutable'   # nome com hash: muda a cada build
        return resp
    if caminho not in LEITURAS:
        return await call_next(request)
    chave = (str(request.url), request.headers.get('x-escala', ''), request.cookies.get('escala', ''))
    agora = time.monotonic()
    with _trava:
        c = _cache.get(chave)
    if c and agora - c[0] < CACHE_LEITURA_S:
        return Response(c[1], status_code=c[2], media_type='application/json', headers={'X-Cache': 'HIT'})
    resp = await call_next(request)
    corpo = b''.join([parte async for parte in resp.body_iterator])
    if resp.status_code == 200:
        with _trava:
            _cache[chave] = (agora, corpo, resp.status_code)
            if len(_cache) > 500:
                _cache.clear()
    return Response(corpo, status_code=resp.status_code, media_type='application/json', headers={'X-Cache': 'MISS'})


app.add_middleware(GZipMiddleware, minimum_size=2000)


@app.exception_handler(Exception)
async def _erro(_req, exc):
    return JSONResponse({'erro': f'{type(exc).__name__}: {exc}'}, status_code=500)


if os.path.isdir(config.PASTA_FRONT):
    _assets = os.path.join(config.PASTA_FRONT, 'assets')
    if os.path.isdir(_assets):
        app.mount('/assets', StaticFiles(directory=_assets), name='assets')

    @app.get('/{caminho:path}', include_in_schema=False)
    def front(caminho: str):
        arq = os.path.normpath(os.path.join(config.PASTA_FRONT, caminho))
        if caminho and arq.startswith(os.path.normpath(config.PASTA_FRONT)) and os.path.isfile(arq):
            return FileResponse(arq)
        return FileResponse(os.path.join(config.PASTA_FRONT, 'index.html'), headers={'Cache-Control': 'no-store'})
