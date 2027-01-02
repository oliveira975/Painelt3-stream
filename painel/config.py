# -*- coding: utf-8 -*-
"""Configuração do Painel T3 (Streamlit).

Tudo vem de variáveis de ambiente ou do arquivo `.env` na pasta do projeto (copie o `.env.example`).
O `.env` tem a senha do banco: ele NUNCA vai para o git (está no .gitignore).

Banco do Manhattan (MySQL, só leitura):
  DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
  DB_SSL_CA               arquivo .pem da CA do servidor (caminho relativo à pasta do projeto ou absoluto)
  DB_SSL_CERT / DB_SSL_KEY  certificado e chave do cliente (só se o servidor exigir)
  DB_SSL_VERIFY_IDENTITY  1 = confere também o nome no certificado

Painel:
  PAINEL_DEMO=1        dados de exemplo num SQLite (sem acesso ao banco do Manhattan)
  PAINEL_DB_LOCAL      URL SQLAlchemy do banco do app (padrão: sqlite em dados/painel.db)
  PAINEL_ORG           ORG_ID do Manhattan (padrão BR_5078)
  PAINEL_CACHE_S       segundos entre as leituras do coletor (padrão 60)
  PAINEL_SEM_COLETOR=1 não roda o coletor (só mostra o que já está gravado)
"""
import os
import sys

# pasta do projeto; no .exe (gerar_exe.bat), a pasta onde ele está: é lá que ficam o .env, os certificados e dados/
RAIZ = os.path.dirname(sys.executable if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__)))
PASTA_DADOS = os.environ.get('PAINEL_DADOS') or os.path.join(RAIZ, 'dados')
os.makedirs(PASTA_DADOS, exist_ok=True)


def _ler_env(caminho):
    if not os.path.exists(caminho):
        return
    with open(caminho, encoding='utf-8') as f:
        for linha in f:
            linha = linha.strip()
            if not linha or linha.startswith('#') or '=' not in linha:
                continue
            k, v = linha.split('=', 1)
            v = v.strip()
            if len(v) >= 2 and v[0] == v[-1] and v[0] in '"\'':
                v = v[1:-1]
            os.environ.setdefault(k.strip(), v)


_ler_env(os.path.join(RAIZ, '.env'))

DEMO = os.environ.get('PAINEL_DEMO', '') == '1'
ORG = os.environ.get('PAINEL_ORG', 'BR_5078')
CACHE_S = float(os.environ.get('PAINEL_CACHE_S', '60'))
# Caminho absoluto (pela pasta do projeto, não pela pasta de onde o app foi aberto): reiniciar nunca
# abre um banco vazio em outro lugar.
DB_LOCAL = os.environ.get('PAINEL_DB_LOCAL') or 'sqlite:///' + os.path.join(PASTA_DADOS, 'painel.db').replace('\\', '/')

# Esquemas do Manhattan usados (no demo viram bancos SQLite anexados com o mesmo nome)
ESQUEMAS = ['default_task', 'default_pickpack', 'default_workrelease', 'default_item_master',
            'default_dcorder', 'default_dcinventory']


def _caminho(var):
    v = os.environ.get(var, '').strip()
    if not v:
        return ''
    return os.path.normpath(v if os.path.isabs(v) else os.path.join(RAIZ, v))


def _obrigatoria(var):
    v = os.environ.get(var, '').strip()
    if not v:
        raise RuntimeError(f'Falta {var} no .env (copie o .env.example para .env e preencha).')
    return v


def mysql_kwargs():
    """Parâmetros do mysql.connector. A sessão é só de leitura (transaction_read_only)."""
    cfg = {
        'host': _obrigatoria('DB_HOST'),
        'port': int(os.environ.get('DB_PORT', '3306')),
        'user': _obrigatoria('DB_USER'),
        'password': _obrigatoria('DB_PASSWORD'),
        'database': os.environ.get('DB_NAME', 'default_task'),
        'charset': 'utf8mb4',
        'use_pure': True,
        'connection_timeout': 15,
    }
    ca = _caminho('DB_SSL_CA')
    if ca and os.path.exists(ca):
        cfg['ssl_ca'] = ca
        cfg['ssl_verify_cert'] = True
        cfg['ssl_verify_identity'] = os.environ.get('DB_SSL_VERIFY_IDENTITY', '0') == '1'
        cert, key = _caminho('DB_SSL_CERT'), _caminho('DB_SSL_KEY')
        if cert and key:
            cfg['ssl_cert'] = cert
            cfg['ssl_key'] = key
    else:
        print('[config] DB_SSL_CA vazio ou não encontrado: conexão SSL sem verificar o certificado.')
    return cfg
