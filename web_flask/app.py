# -*- coding: utf-8 -*-
"""Painel T3 em Flask: o painel inteiro em / e só a Produtividade em /prod. Não usa o Streamlit nem o FastAPI.
Telas, templates, tema e contas vêm de web/ e painel/; aqui ficam só as rotas.

    python -m web_flask      (ou rodar_flask.bat)

Num servidor WSGI: web_flask.app:criar_app(), com um processo só e várias threads
(Linux: gunicorn -w 1 --threads 8 "web_flask.app:criar_app()")."""
from html import escape

from flask import Flask, jsonify, make_response, redirect, render_template, request
from werkzeug.datastructures import CombinedMultiDict
from werkzeug.exceptions import HTTPException

from painel import intervalo, servico
from web import ambiente as A
from web import dados as D
from web import paginas as P
from web import telas
from web.ambiente import PAINEL, PROD


def _host():
    return request.host.rsplit(':', 1)[0]


def _html(template, ctx, ativa='', site=PAINEL):
    r = make_response(render_template(template, **{**A.base(request.cookies, _host(), ativa, site), **ctx}))
    r.headers['Cache-Control'] = 'no-store'
    return r


def _pedido(site=PAINEL):
    return A.pedido(request.args.to_dict(flat=False), request.cookies, _host(), site)


def _tela(chave, parcial, site=PAINEL):
    return _html('_tela.html' if parcial else 'tela.html', A.contexto_tela(chave, _pedido(site)), chave, site)


def _esc():
    return A.escala(request.cookies)[1]


def _nao_achou():
    return '<div class="alerta">Tela não encontrada.</div>', 404


def criar_app():
    app = Flask(__name__, template_folder=str(A.PASTA / 'templates'), static_folder=str(A.PASTA / 'static'), static_url_path='/static')
    A.preparar(app.jinja_env)
    A.iniciar()

    # -------------------------------------------------------------- painel

    @app.get('/')
    def inicio():
        return redirect(PAINEL.inicio)

    @app.get('/visao')
    def visao():
        return _html('visao.html', telas.visao(_esc()), 'visao')

    @app.get('/parcial/visao')
    def visao_parcial():
        return _html('_visao.html', telas.visao(_esc()), 'visao')

    @app.get('/batchs')
    def batchs():
        f = A.filtros_batchs(request.args)
        return _html('batchs.html', {**telas.batchs(**f), 'filtro': f, 'situacoes': telas.SITUACOES}, 'batchs')

    @app.get('/parcial/batchs')
    def batchs_parcial():
        f = A.filtros_batchs(request.args)
        return _html('_batchs.html', {**telas.batchs(**f), 'filtro': f}, 'batchs')

    @app.get('/cartaz')
    def cartaz():
        from web.paginas.analise import html_cartaz
        r = make_response(html_cartaz(_esc()))
        r.headers['Cache-Control'] = 'no-store'
        return r

    @app.get('/parcial/status')
    def status():
        return _html('_status.html', {})

    @app.get('/parcial/<chave>')
    def tela_parcial(chave):
        return _tela(chave, True) if chave in P.TELAS else _nao_achou()

    @app.get('/<chave>')
    def tela(chave):
        if chave in PROD.nomes:
            return redirect(f'{PROD.raiz}/{chave}')
        return _tela(chave, False) if chave in P.TELAS else redirect(PAINEL.inicio)

    # -------------------------------------------------------------- só a Produtividade

    @app.get('/prod')
    def prod_inicio():
        return redirect(PROD.inicio)

    @app.get('/prod/parcial/<chave>')
    def prod_parcial(chave):
        return _tela(chave, True, PROD) if chave in PROD.nomes else _nao_achou()

    @app.get('/prod/<chave>')
    def prod_tela(chave):
        return _tela(chave, False, PROD) if chave in PROD.nomes else redirect(PROD.inicio)

    # -------------------------------------------------------------- ações

    @app.post('/acoes/ler-agora')
    def ler_agora():
        """Lê o Manhattan agora (espera terminar) e limpa o cache das telas."""
        erros = servico.ler_banco_agora()
        D.limpar()
        return jsonify(ok=not erros, erros=erros)

    @app.post('/acoes/intervalo')
    def salvar_intervalo():
        try:
            intervalo.salvar(int(request.form.get('minutos', '')))
        except ValueError as e:
            return jsonify(ok=False, erro=str(e)), 400
        D.limpar()
        return jsonify(ok=True, minutos=intervalo.minutos())

    @app.post('/acoes/<chave>/<nome>')
    def tela_acao(chave, nome):
        form = CombinedMultiDict([request.form, request.files])
        return redirect(A.executar(chave, nome, _pedido(), form, request.headers.get('Referer')), 303)

    @app.errorhandler(Exception)
    def erro(e):
        if isinstance(e, HTTPException):
            return e
        app.logger.exception('Erro em %s', request.path)
        msg = f'{type(e).__name__}: {e}'
        if '/parcial/' in request.path:
            return f'<div class="aviso ruim">Erro ao montar a tela: {escape(msg)}</div>', 500
        return jsonify(erro=msg), 500

    return app
