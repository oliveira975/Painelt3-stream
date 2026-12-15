# -*- coding: utf-8 -*-
"""Conexões: Manhattan (MySQL, só leitura; ou SQLite no modo demo) e o banco local do app (SQLite)."""
import os
from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from . import config


def _engine_manhattan():
    if config.DEMO:
        principal = os.path.join(config.PASTA_DADOS, 'demo_manhattan.db').replace('\\', '/')
        eng = create_engine('sqlite:///' + principal, connect_args={'check_same_thread': False})

        @event.listens_for(eng, 'connect')
        def _anexar(dbapi_con, _):
            # Cada esquema do Manhattan vira um banco anexado com o mesmo nome (default_task.tsk_task funciona igual)
            for esq in config.ESQUEMAS:
                arq = os.path.join(config.PASTA_DADOS, f'demo_{esq}.db').replace('\\', '/')
                dbapi_con.execute(f"ATTACH DATABASE '{arq}' AS {esq}")
        return eng

    import mysql.connector
    kw = config.mysql_kwargs()

    def conectar():
        con = mysql.connector.connect(**kw)
        cur = con.cursor()
        cur.execute('SET SESSION TRANSACTION READ ONLY')  # o painel só lê o Manhattan
        cur.close()
        return con

    return create_engine(
        'mysql+mysqlconnector://',
        creator=conectar,
        pool_size=8, max_overflow=4, pool_recycle=280, pool_pre_ping=True,
    )


manhattan = _engine_manhattan()
SessaoManhattan = sessionmaker(bind=manhattan, autoflush=False, expire_on_commit=False)

local = create_engine(config.DB_LOCAL, connect_args={'check_same_thread': False} if config.DB_LOCAL.startswith('sqlite') else {})
if config.DB_LOCAL.startswith('sqlite'):
    @event.listens_for(local, 'connect')
    def _wal(dbapi_con, _):
        dbapi_con.execute('PRAGMA journal_mode=WAL')
        dbapi_con.execute('PRAGMA busy_timeout=5000')

SessaoLocal = sessionmaker(bind=local, autoflush=False, expire_on_commit=False)


@contextmanager
def ler_manhattan():
    """Sessão só de leitura no Manhattan (nunca faz commit)."""
    s = SessaoManhattan()
    try:
        yield s
    finally:
        s.rollback()
        s.close()


@contextmanager
def sessao_local():
    s = SessaoLocal()
    try:
        yield s
        s.commit()
    except Exception:
        s.rollback()
        raise
    finally:
        s.close()
