# -*- coding: utf-8 -*-
"""Tabelas do próprio app (SQLite em backend/dados/painel.db) — o que no site-v2 ficava no Supabase.

As tabelas "do turno" têm a coluna escala (T1, T2 ou T3) no lugar dos prefixos t3_/mr_.
"""
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, Integer, LargeBinary, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class BaseLocal(DeclarativeBase):
    pass


def agora():
    return datetime.utcnow().replace(microsecond=0)


def _id():
    return mapped_column(Integer, primary_key=True, autoincrement=True)


# ------------------------------------------------------------------ dados do turno (o que o agente gravava)

class ProducaoHora(BaseLocal):
    __tablename__ = 'producao_hora'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'hora'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    hora: Mapped[str] = mapped_column(String(2))
    pecas: Mapped[int] = mapped_column(Integer, default=0)


class Meta(BaseLocal):
    __tablename__ = 'meta'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))  # FTW, APP/HDW, ECOM ou BYORDER (meta de controle)
    meta: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)


class Top10(BaseLocal):
    __tablename__ = 'top10'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'operador'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))
    total: Mapped[int] = mapped_column(Integer, default=0)
    horas: Mapped[float] = mapped_column(Float, nullable=True)


class Top10Hora(BaseLocal):
    __tablename__ = 'top10_hora'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'operador', 'hora'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))
    hora: Mapped[str] = mapped_column(String(2))
    pecas: Mapped[int] = mapped_column(Integer, default=0)


class UsersHora(BaseLocal):
    __tablename__ = 'users_hora'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'hora'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    hora: Mapped[str] = mapped_column(String(2))
    operadores: Mapped[int] = mapped_column(Integer, default=0)


class ManhattanHora(BaseLocal):
    """Peças por operador e hora pelo Activity Tracking (base do histórico e da Produtividade)."""
    __tablename__ = 'manhattan_hora'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'operador', 'hora'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))
    hora: Mapped[str] = mapped_column(String(2))
    pecas: Mapped[int] = mapped_column(Integer, default=0)


class TempoOperador(BaseLocal):
    """Tempo de cada operador no turno pelos bipes (base da efetividade na Produtividade)."""
    __tablename__ = 'tempo_operador'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'operador'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    operador: Mapped[str] = mapped_column(String(80))
    primeiro: Mapped[str] = mapped_column(String(19))   # primeiro e último bipe do turno (horário local)
    ultimo: Mapped[str] = mapped_column(String(19))
    lido_em: Mapped[str] = mapped_column(String(19))    # até quando o banco foi lido: o "agora" do turno em andamento
    seg_coletando: Mapped[int] = mapped_column(Integer, default=0)   # sem os intervalos longos entre bipes
    seg_refeicao: Mapped[int] = mapped_column(Integer, default=0)    # maior pausa longa no horário da refeição


class MeiaHora(BaseLocal):
    __tablename__ = 'meia_hora'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'slot'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    slot: Mapped[str] = mapped_column(String(5))
    operadores: Mapped[int] = mapped_column(Integer, default=0)
    pecas: Mapped[int] = mapped_column(Integer, default=0)


class UltimoBip(BaseLocal):
    __tablename__ = 'ultimo_bip'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao', 'operador'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))
    ultimo: Mapped[str] = mapped_column(String(32))
    pecas: Mapped[int] = mapped_column(Integer, default=0)
    andar: Mapped[str] = mapped_column(String(10), nullable=True)


class ProdPicker(BaseLocal):
    """Tabela de produtividade colada (Power BI) — histórico."""
    __tablename__ = 'prod_picker'
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))
    hora: Mapped[str] = mapped_column(String(2))
    pecas: Mapped[int] = mapped_column(Integer, default=0)


class LaborHora(BaseLocal):
    """Sem tela: a menor e a última quantidade para montar em cada hora, e os segundos sem tela (por quarto de hora)."""
    __tablename__ = 'labor_hora'
    __table_args__ = (UniqueConstraint('data_turno', 'chave', 'hora'),)
    id: Mapped[int] = _id()
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    chave: Mapped[str] = mapped_column(String(10))  # divisão
    hora: Mapped[str] = mapped_column(String(2))
    pecas_min: Mapped[int] = mapped_column(Integer, nullable=True)
    pecas_ultima: Mapped[int] = mapped_column(Integer, nullable=True)
    seg_sem_tela: Mapped[int] = mapped_column(Integer, default=0)
    seg_quartos: Mapped[dict] = mapped_column(JSON, default=dict)
    visto_em: Mapped[datetime] = mapped_column(DateTime, nullable=True)


# ------------------------------------------------------------------ fotos do momento

class LaborPlan(BaseLocal):
    __tablename__ = 'labor_plan'
    chave: Mapped[str] = mapped_column(String(20), primary_key=True)
    pecas: Mapped[int] = mapped_column(Integer, default=0)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class TarefasMontar(BaseLocal):
    __tablename__ = 'tarefas_montar'
    __table_args__ = (UniqueConstraint('tipo', 'andar'),)
    id: Mapped[int] = _id()
    tipo: Mapped[str] = mapped_column(String(20))
    andar: Mapped[str] = mapped_column(String(10))
    tarefas: Mapped[int] = mapped_column(Integer, default=0)
    enderecos: Mapped[int] = mapped_column(Integer, default=0)
    pecas: Mapped[int] = mapped_column(Integer, default=0)
    quantidades: Mapped[dict] = mapped_column(JSON, default=dict)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class Painel(BaseLocal):
    """Fotos das telas (em_progresso, resource_batch, ...) e documentos do app (prioridades, ecom_ready)."""
    __tablename__ = 'painel'
    chave: Mapped[str] = mapped_column(String(40), primary_key=True)
    dados: Mapped[dict] = mapped_column(JSON, nullable=True)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


# ------------------------------------------------------------------ o que as pessoas digitam no site

class Oculto(BaseLocal):
    __tablename__ = 'ocultos'
    __table_args__ = (UniqueConstraint('divisao', 'operador'),)
    id: Mapped[int] = _id()
    divisao: Mapped[str] = mapped_column(String(10))
    operador: Mapped[str] = mapped_column(String(80))


class MetaHoras(BaseLocal):
    __tablename__ = 'meta_horas'
    escala: Mapped[str] = mapped_column(String(10), primary_key=True)
    pcts: Mapped[dict] = mapped_column(JSON, default=dict)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    atualizado_por: Mapped[str] = mapped_column(String(80), nullable=True)


class Ocorrencia(BaseLocal):
    __tablename__ = 'ocorrencias'
    id: Mapped[int] = _id()
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10), nullable=True)
    inicio: Mapped[str] = mapped_column(String(5))
    fim: Mapped[str] = mapped_column(String(5), nullable=True)
    tipo: Mapped[str] = mapped_column(String(40))
    descricao: Mapped[str] = mapped_column(String(300), default='')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class EstoqueCaixas(BaseLocal):
    """Caixas no andar (aba Caixas). usadas = o que o Container size baixou desde que foi salvo."""
    __tablename__ = 'estoque_caixas'
    nome: Mapped[str] = mapped_column(String(80), primary_key=True)
    andar: Mapped[str] = mapped_column(String(10), nullable=True)
    caixas: Mapped[dict] = mapped_column(JSON, default=dict)
    base: Mapped[dict] = mapped_column(JSON, default=dict)  # o que o Container size pedia no andar ao salvar
    usadas: Mapped[dict] = mapped_column(JSON, default=dict)
    informado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class MonitorLista(BaseLocal):
    __tablename__ = 'monitor_lista'
    dono: Mapped[str] = mapped_column(String(80), primary_key=True)
    tarefas: Mapped[list] = mapped_column(JSON, default=list)
    vistos: Mapped[dict] = mapped_column(JSON, default=dict)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


class Cartaz(BaseLocal):
    """Cartaz de produtividade (JPEG) por turno e divisão."""
    __tablename__ = 'cartazes'
    __table_args__ = (UniqueConstraint('escala', 'data_turno', 'divisao'),)
    id: Mapped[int] = _id()
    escala: Mapped[str] = mapped_column(String(10))
    data_turno: Mapped[str] = mapped_column(String(10), index=True)
    divisao: Mapped[str] = mapped_column(String(10))
    imagem: Mapped[bytes] = mapped_column(LargeBinary)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=agora, onupdate=agora)


# ------------------------------------------------------------------ ocorrência de posição (aba Endereços)

class Pessoa(BaseLocal):
    __tablename__ = 'pessoas'
    id: Mapped[int] = _id()
    name: Mapped[str] = mapped_column(String(120))
    login: Mapped[str] = mapped_column(String(60), nullable=True)
    role: Mapped[str] = mapped_column(String(20), default='picker')
    active: Mapped[bool] = mapped_column(Boolean, default=True)


class RegistroPosicao(BaseLocal):
    __tablename__ = 'registros_posicao'
    id: Mapped[int] = _id()
    picker: Mapped[str] = mapped_column(String(120))
    coord: Mapped[str] = mapped_column(String(120))
    address: Mapped[str] = mapped_column(String(60))
    obs: Mapped[list] = mapped_column(JSON, default=list)
    obs_other: Mapped[str] = mapped_column(Text, default='')
    photo_path: Mapped[str] = mapped_column(String(200))
    origem: Mapped[str] = mapped_column(String(20), default='painel-local')
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=agora)


TURNO = [ProducaoHora, Meta, Top10, Top10Hora, UsersHora, ManhattanHora, TempoOperador, MeiaHora, UltimoBip]
