# -*- coding: utf-8 -*-
"""Tabelas do Manhattan (MySQL), só leitura.

Os atributos têm os nomes dos campos da API REST do Manhattan (TaskId, SourceLocationId...), que é o que o
Agente T3 lia: a lógica das telas (app/manhattan/telas.py) foi portada do agente sem trocar nomes.
Só as colunas usadas pelo painel estão mapeadas. Datas no banco = UTC.
"""
from datetime import datetime
from decimal import Decimal

from sqlalchemy import BigInteger, DateTime, Integer, Numeric, SmallInteger, String
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def col(nome, tipo=String, **kw):
    kw.setdefault('nullable', not kw.get('primary_key', False))
    return mapped_column(nome, tipo, **kw)


class Task(Base):
    __tablename__ = 'tsk_task'
    __table_args__ = {'schema': 'default_task'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    TaskId: Mapped[str] = col('TASK_ID')
    Status: Mapped[str] = col('STATUS')
    TransactionId: Mapped[str] = col('TRANSACTION_ID')
    TransactionTypeId: Mapped[str] = col('TRANSACTION_TYPE_ID')
    SourceLocationId: Mapped[str] = col('SOURCE_LOCATION_ID')
    CurrentUserId: Mapped[str] = col('CURRENT_USER_ID')
    PickCartNumber: Mapped[str] = col('PICK_CART_NUMBER')
    Priority: Mapped[int] = col('PRIORITY', SmallInteger)
    CreatedBy: Mapped[str] = col('CREATED_BY')
    CreatedDateTime: Mapped[datetime] = col('CREATED_DATE_TIME', DateTime)
    CreatedTimestamp: Mapped[datetime] = col('CREATED_TIMESTAMP', DateTime)
    UpdatedTimestamp: Mapped[datetime] = col('UPDATED_TIMESTAMP', DateTime)
    AssignedDateTime: Mapped[datetime] = col('ASSIGNED_DATE_TIME', DateTime)
    GenerationNumberId: Mapped[str] = col('GENERATION_NUMBER_ID')


class TaskDetail(Base):
    __tablename__ = 'tsk_task_detail'
    __table_args__ = {'schema': 'default_task'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    TaskId: Mapped[str] = col('TASK_ID')
    TaskDetailId: Mapped[str] = col('TASK_DETAIL_ID')
    Status: Mapped[str] = col('STATUS')
    TypeId: Mapped[str] = col('TYPE_ID')
    SourceLocationId: Mapped[str] = col('SOURCE_LOCATION_ID')
    TargetLocationId: Mapped[str] = col('TARGET_LOCATION_ID')
    SourceContainerId: Mapped[str] = col('SOURCE_CONTAINER_ID')
    ItemId: Mapped[str] = col('ITEM_ID')
    Quantity: Mapped[Decimal] = col('QUANTITY', Numeric)
    CompletedQuantity: Mapped[Decimal] = col('COMPLETED_QUANTITY', Numeric)
    OlpnId: Mapped[str] = col('OLPN_ID')
    OrderId: Mapped[str] = col('ORDER_ID')
    PlannedContainerId: Mapped[str] = col('PLANNED_CONTAINER_ID')
    PlannedSlotId: Mapped[str] = col('PLANNED_SLOT_ID')
    PlannedSubSlotId: Mapped[str] = col('PLANNED_SUB_SLOT_ID')
    ResourceBatchId: Mapped[str] = col('RESOURCE_BATCH_ID')
    ResourceGroupId: Mapped[str] = col('RESOURCE_GROUP_ID')
    CriteriaId: Mapped[str] = col('CRITERIA_ID')
    CurrentUserId: Mapped[str] = col('CURRENT_USER_ID')
    CreatedTimestamp: Mapped[datetime] = col('CREATED_TIMESTAMP', DateTime)
    UpdatedTimestamp: Mapped[datetime] = col('UPDATED_TIMESTAMP', DateTime)


class AssignableTaskGroup(Base):
    __tablename__ = 'tsk_assignable_task_group'
    __table_args__ = {'schema': 'default_task'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    TaskId: Mapped[str] = col('TASK_ID')
    TaskGroupId: Mapped[str] = col('TASK_GROUP_ID')


class Activity(Base):
    """Activity Tracking: cada bipe (Pick, Putaway, MakePickCart...)."""
    __tablename__ = 'tsk_activity_tracking'
    __table_args__ = {'schema': 'default_task'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    ActivityDateTime: Mapped[datetime] = col('ACTIVITY_DATE_TIME', DateTime)
    UserId: Mapped[str] = col('USER_ID')
    TransactionId: Mapped[str] = col('TRANSACTION_ID')
    TransactionTypeId: Mapped[str] = col('TRANSACTION_TYPE_ID')
    ContainerId: Mapped[str] = col('CONTAINER_ID')
    SourceLocationId: Mapped[str] = col('SOURCE_LOCATION_ID')
    TargetLocationId: Mapped[str] = col('TARGET_LOCATION_ID')
    ItemId: Mapped[str] = col('ITEM_ID')
    Quantity: Mapped[Decimal] = col('QUANTITY', Numeric)
    TaskId: Mapped[str] = col('TASK_ID')
    OrderId: Mapped[str] = col('ORDER_ID')


class Olpn(Base):
    __tablename__ = 'ppk_olpn'
    __table_args__ = {'schema': 'default_pickpack'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    OlpnId: Mapped[str] = col('OLPN_ID')
    CrossReferenceLpnId: Mapped[str] = col('CROSS_REFERENCE_LPN_ID')
    ContainerSizeId: Mapped[str] = col('CONTAINER_SIZE_ID')
    ContainerTypeId: Mapped[str] = col('CONTAINER_TYPE_ID')
    Status: Mapped[str] = col('STATUS')
    OrderId: Mapped[str] = col('ORDER_ID')
    CurrentLocationId: Mapped[str] = col('CURRENT_LOCATION_ID')
    FirstLocationId: Mapped[str] = col('FIRST_LOCATION_ID')
    CreatedTimestamp: Mapped[datetime] = col('CREATED_TIMESTAMP', DateTime)


class OlpnDetail(Base):
    __tablename__ = 'ppk_olpn_detail'
    __table_args__ = {'schema': 'default_pickpack'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    OlpnId: Mapped[str] = col('OLPN_ID')
    ItemId: Mapped[str] = col('ITEM_ID')
    InitialQuantity: Mapped[Decimal] = col('INITIAL_QUANTITY', Numeric)
    PickedQuantity: Mapped[Decimal] = col('PICKED_QUANTITY', Numeric)
    OrderId: Mapped[str] = col('ORDER_ID')


class Batch(Base):
    """Resource batch (tela Work Release > Batch)."""
    __tablename__ = 'wr_batch'
    __table_args__ = {'schema': 'default_workrelease'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    BatchId: Mapped[str] = col('BATCH_ID')
    CreatedTimestamp: Mapped[datetime] = col('CREATED_TIMESTAMP', DateTime)


class Item(Base):
    __tablename__ = 'ite_item'
    __table_args__ = {'schema': 'default_item_master'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    ProfileId: Mapped[str] = col('PROFILE_ID')
    ItemId: Mapped[str] = col('ITEM_ID')
    MerchandizingType: Mapped[str] = col('MERCHANDIZING_TYPE')
    PrimaryBarCode: Mapped[str] = col('PRIMARY_BAR_CODE')
    ShortDescription: Mapped[str] = col('SHORT_DESCRIPTION')
    Description: Mapped[str] = col('DESCRIPTION')


class Order(Base):
    __tablename__ = 'dco_order'
    __table_args__ = {'schema': 'default_dcorder'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    OrderId: Mapped[str] = col('ORDER_ID')
    OrderType: Mapped[str] = col('ORDER_TYPE')


class OrderPlanRunStrategy(Base):
    __tablename__ = 'dco_order_plan_run_strategy'
    __table_args__ = {'schema': 'default_dcorder'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrderPlanningRunId: Mapped[str] = col('ORDER_PLANNING_RUN_ID')
    PlanningStrategyId: Mapped[str] = col('PLANNING_STRATEGY_ID')


class Inventory(Base):
    __tablename__ = 'dci_inventory'
    __table_args__ = {'schema': 'default_dcinventory'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    OrgId: Mapped[str] = col('ORG_ID')
    LocationId: Mapped[str] = col('LOCATION_ID')
    ItemId: Mapped[str] = col('ITEM_ID')
    IlpnId: Mapped[str] = col('ILPN_ID')
    OnHand: Mapped[Decimal] = col('ON_HAND', Numeric)
    Allocated: Mapped[Decimal] = col('ALLOCATED', Numeric)
    ToBeFilled: Mapped[Decimal] = col('TO_BE_FILLED', Numeric)
    InventoryTypeId: Mapped[str] = col('INVENTORY_TYPE_ID')
    ProductStatusId: Mapped[str] = col('PRODUCT_STATUS_ID')


class Location(Base):
    __tablename__ = 'dci_location'
    __table_args__ = {'schema': 'default_dcinventory'}
    PK: Mapped[int] = col('PK', BigInteger, primary_key=True)
    LocationId: Mapped[str] = col('LOCATION_ID')
    DisplayLocation: Mapped[str] = col('DISPLAY_LOCATION')
    LocationBarcode: Mapped[str] = col('LOCATION_BARCODE')
    Zone: Mapped[str] = col('ZONE')
    Aisle: Mapped[str] = col('AISLE')


TODAS = [Task, TaskDetail, AssignableTaskGroup, Activity, Olpn, OlpnDetail, Batch, Item, Order,
         OrderPlanRunStrategy, Inventory, Location]
_ = Integer
