# -*- coding: utf-8 -*-
"""Dados de exemplo pro modo demo (PAINEL_DEMO=1): um "Manhattan" em SQLite com as mesmas tabelas e colunas
do MySQL, preenchido com um turno T3 inventado (bipes, tarefas para montar, carrinhos em progresso...).

    python -m app.demo.semear          # recria os dados de exemplo
"""
import os
import random
from datetime import datetime, timedelta

from sqlalchemy import delete, func, select

from .. import config
from ..db import SessaoManhattan, manhattan
from ..models_manhattan import (Activity, AssignableTaskGroup, Base, Batch, Inventory, Item, Location, Olpn, OlpnDetail, Order,
                                OrderPlanRunStrategy, Task, TaskDetail)

ORG = config.ORG
R = random.Random(5078)
NOMES = ['ana.souza', 'bruno.lima', 'carla.dias', 'diego.alves', 'erica.melo', 'fabio.rocha', 'gabi.nunes', 'hugo.reis',
         'iris.costa', 'joao.pires', 'karen.lopes', 'leo.martins', 'mara.teles', 'nilo.prado', 'olga.vieira', 'paulo.cruz',
         'quel.moura', 'rafa.gomes', 'sara.pinto', 'tiago.ramos', 'ursula.dantas', 'vitor.sales', 'wesley.braga', 'xenia.matos',
         'yuri.campos', 'zeca.farias', 'alice.ribeiro', 'beto.freitas', 'celia.barros', 'davi.cardoso', 'edu.monteiro',
         'flavia.castro', 'gil.araujo', 'helo.batista', 'ivo.teixeira', 'jade.correia', 'kaio.moreira', 'lara.cunha']
DOMINIO = '@adidas.demo'
ANDAR_DIV = {'APPAREL': ['M2', 'M3'], 'FOOTWEAR': ['M1', 'MT'], 'ECOMMERCE': ['M1', 'M2', 'M3', 'MT']}
TAMANHOS = ['C01', 'C02', 'C03', 'C05', 'C12']


def _pk():
    _pk.n += 1
    return _pk.n


_pk.n = 1_000_000


def utc(local):
    return local + timedelta(hours=3)


def agora_local():
    return datetime.utcnow().replace(microsecond=0) - timedelta(hours=3)


def endereco(andar):
    return f'{andar}-{R.randint(101, 140)}-{R.randint(1, 40):02d}-{R.choice("ABCDE")}-{R.randint(1, 4)}'


def criar_tabelas():
    Base.metadata.create_all(manhattan)


def semear():
    criar_tabelas()
    s = SessaoManhattan()
    try:
        for m in reversed(Base.metadata.sorted_tables):
            s.execute(delete(m))
        _gerar(s)
        s.commit()
    finally:
        s.close()


def garantir():
    """Cria os dados de exemplo se ainda não tem (ou se ficaram de outro turno)."""
    criar_tabelas()
    s = SessaoManhattan()
    try:
        ultimo = s.scalar(select(func.max(Activity.ActivityDateTime)))
        if isinstance(ultimo, str):
            ultimo = datetime.fromisoformat(ultimo[:19])
    finally:
        s.close()
    if ultimo is None or datetime.utcnow() - ultimo > timedelta(hours=8):
        print('[demo] gerando dados de exemplo do Manhattan...')
        semear()


def _gerar(s):
    agora = agora_local()
    ini = (agora if agora.hour >= 22 else agora - timedelta(days=1)).replace(hour=22, minute=0, second=0)
    fim_turno = ini + timedelta(hours=8, minutes=8)
    ate = min(agora, fim_turno)

    # cadastro: itens (dois perfis: o da produção e o do labor plan), pedidos, endereços
    itens = []
    for i in range(400):
        mt = R.choice(['01', '02', '03'])
        iid = f'{R.choice("ABCDEFGHJK")}{R.randint(10000, 99999)}-{R.randint(100, 999)}'
        itens.append((iid, mt))
        for perfil in ('BR_CID000068', ORG):
            s.add(Item(PK=_pk(), ProfileId=perfil, ItemId=iid, MerchandizingType=mt, PrimaryBarCode=str(R.randint(10**12, 10**13 - 1)),
                       ShortDescription=f'Item {iid}', Description=f'Item de exemplo {iid}'))
    pedidos_b2b = [f'DN{R.randint(10**7, 10**8 - 1)}' for _ in range(60)]
    pedidos_ecom = [f'EC{R.randint(10**7, 10**8 - 1)}' for _ in range(120)]
    for o in pedidos_b2b:
        s.add(Order(PK=_pk(), OrgId=ORG, OrderId=o, OrderType='ZB2B'))
    for o in pedidos_ecom:
        s.add(Order(PK=_pk(), OrgId=ORG, OrderId=o, OrderType=R.choice(['ZECO', 'ZECO', 'PECO'])))
    s.add(OrderPlanRunStrategy(PK=_pk(), OrderPlanningRunId='RUN-BULK-1', PlanningStrategyId='B2C_Bulk_Wave'))

    def item_da(div):
        mts = {'APPAREL': ('02', '03'), 'FOOTWEAR': ('01',), 'ECOMMERCE': ('01', '02', '03')}[div]
        return R.choice([i for i, mt in itens if mt in mts])

    # ---------- bipes do turno (Activity Tracking) ----------
    ops = {}
    for i, n in enumerate(NOMES):
        ops[n] = 'APPAREL' if i < 14 else ('FOOTWEAR' if i < 24 else 'ECOMMERCE')
    olpns_b2b = {}
    # O dia todo, como no Dashboard: T1 (06h–15h), T2 (15h–22h) e T3 (22h–06h), cada um com a sua equipe
    # (o T3 com os nomes de sempre; T1/T2 com sufixo) e a hora do almoço/janta quase sem bipe.
    t = ini - timedelta(hours=16)
    while t < agora:
        turno_t = 'T1' if 6 <= t.hour < 15 else 'T2' if 15 <= t.hour < 22 else 'T3'
        almoco = {'T1': 11, 'T2': 19, 'T3': 0}[turno_t]
        for op0, div in ops.items():
            op = op0 if turno_t == 'T3' else op0 + '.' + turno_t.lower()
            if R.random() < 0.08 or (t.hour == almoco and R.random() < 0.85):  # parado / almoço e janta
                continue
            andar = R.choice(ANDAR_DIV[div])
            for _ in range(R.randint(1, 3)):
                quando = t + timedelta(seconds=R.randint(0, 299))
                if quando >= agora:
                    continue
                if div == 'ECOMMERCE':
                    cont, pedido = f'T{R.randint(1000000, 1000400):08d}', R.choice(pedidos_ecom)
                else:
                    olpn = f'0000{R.randint(10**9, 10**9 + 600)}'
                    olpns_b2b.setdefault(olpn, andar)
                    cont, pedido = olpn, R.choice(pedidos_b2b)
                q = R.choice([1, 1, 1, 2, 2, 3, 4, 6]) if R.random() > 0.01 else 0
                s.add(Activity(PK=_pk(), OrgId=ORG, ActivityDateTime=utc(quando), UserId=op + DOMINIO, TransactionId='Adidas_Pick_to_Cart',
                               TransactionTypeId='Pick', ContainerId=cont, SourceLocationId=endereco(andar), TargetLocationId=None,
                               ItemId=item_da(div), Quantity=q, TaskId=f'PICK{R.randint(10**6, 10**6 + 900)}', OrderId=pedido))
        # Bulk do E-commerce
        if R.random() < 0.6:
            s.add(Activity(PK=_pk(), OrgId=ORG, ActivityDateTime=utc(t + timedelta(seconds=R.randint(0, 299))), UserId='bulk.op' + DOMINIO,
                           TransactionId='Adidas_Pick_Cart_B2C_Bulk', TransactionTypeId='Pick', ContainerId=f'T{R.randint(2000000, 2000100):08d}',
                           SourceLocationId=endereco(R.choice(['M2', 'M3'])), ItemId=item_da('ECOMMERCE'), Quantity=R.randint(2, 12),
                           TaskId='BULK1', OrderId=R.choice(pedidos_ecom)))
        t += timedelta(minutes=5)
    for olpn, andar in olpns_b2b.items():
        s.add(Olpn(PK=_pk(), OrgId=ORG, OlpnId=olpn, CrossReferenceLpnId=f'C{R.randint(10**8, 10**9 - 1)}', ContainerSizeId=R.choice(TAMANHOS),
                   ContainerTypeId='CX', Status='7200', OrderId=R.choice(pedidos_b2b), CreatedTimestamp=utc(ini - timedelta(hours=R.randint(1, 20)))))

    # ---------- tarefas abertas ----------
    criada = lambda h: utc(agora - timedelta(hours=h, minutes=R.randint(0, 59)))  # noqa: E731
    n_tarefa = [500000]

    def tarefa(prefixo, status, transacao, andar, usuario=None, carrinho=None, prioridade=None, horas=None, grupo=None):
        n_tarefa[0] += 1
        tid = f'{prefixo}{n_tarefa[0]}'
        c = criada(horas if horas is not None else R.randint(1, 30))
        s.add(Task(PK=_pk(), OrgId=ORG, TaskId=tid, Status=status, TransactionId=transacao, TransactionTypeId='Pick',
                   SourceLocationId=endereco(andar), CurrentUserId=(usuario + DOMINIO) if usuario else None, PickCartNumber=carrinho,
                   Priority=prioridade, CreatedBy='sistema', CreatedDateTime=c, CreatedTimestamp=c,
                   UpdatedTimestamp=c + timedelta(minutes=R.randint(1, 50)), AssignedDateTime=c + timedelta(minutes=5) if usuario else None,
                   GenerationNumberId='RUN-1'))
        if grupo:
            s.add(AssignableTaskGroup(PK=_pk(), OrgId=ORG, TaskId=tid, TaskGroupId=grupo))
        return tid

    def linhas(tid, andares, div, status='3000', container=None, olpn=None, completo=0.0, batch=None, grupo_rec=None, pedido=None, n=None):
        n = n or R.randint(3, 12)
        for i in range(max(n, len(andares))):
            andar = andares[i] if i < len(andares) else R.choice(andares)  # toda tarefa passa por todos os andares dela
            q = R.choice([1, 1, 2, 3, 4, 6, 8, 12])
            cont = container() if callable(container) else container
            s.add(TaskDetail(PK=_pk(), OrgId=ORG, TaskId=tid, TaskDetailId=str(_pk()), Status=status, TypeId='Pick',
                             SourceLocationId=endereco(andar), ItemId=item_da(div), Quantity=q,
                             CompletedQuantity=q if R.random() < completo else 0, OlpnId=olpn() if callable(olpn) else olpn,
                             OrderId=pedido or (R.choice(pedidos_ecom) if div == 'ECOMMERCE' else R.choice(pedidos_b2b)),
                             PlannedContainerId=cont, ResourceBatchId=batch, ResourceGroupId=grupo_rec,
                             CriteriaId=R.choice(['MKC_Task_AP_Multi', 'MKC_Task_FTW_Single', 'MKC_Task_AP_Single']) if div == 'ECOMMERCE' else None,
                             CreatedTimestamp=criada(2), UpdatedTimestamp=criada(1)))

    novo_olpn = lambda: f'0000{R.randint(2 * 10**9, 2 * 10**9 + 9000)}'  # noqa: E731
    # Para montar: B2B (WRPICK Adidas_Pick_Cart), B2C e PP (wrpick)
    for andar, n in (('MT', 25), ('M1', 40), ('M2', 70), ('M3', 55)):
        for _ in range(n):
            tid = tarefa('WRPICK', '3000', 'Adidas_Pick_Cart', andar, horas=R.randint(1, 40))
            ol = novo_olpn()
            s.add(Olpn(PK=_pk(), OrgId=ORG, OlpnId=ol, CrossReferenceLpnId=f'C{R.randint(10**8, 10**9 - 1)}', ContainerSizeId=R.choice(TAMANHOS),
                       ContainerTypeId='CX', Status='1000', OrderId=R.choice(pedidos_b2b), CreatedTimestamp=criada(30)))
            # multinível de 2, 3 ou 4 andares
            outros = [andar] if R.random() < 0.8 else [andar] + R.sample([a for a in ('M3', 'M2', 'M1', 'MT') if a != andar], R.choice([1, 1, 2, 3]))
            linhas(tid, outros, 'APPAREL' if andar in ('M2', 'M3') else 'FOOTWEAR', olpn=ol)
    for andar, n in (('MT', 12), ('M1', 18), ('M2', 30), ('M3', 26)):
        for _ in range(n):
            tr = 'Adidas_Pick_Cart_B2C' if R.random() < 0.8 else 'Adidas_Pick_Cart_PP'
            tid = tarefa('WRPICK', '3000', tr, andar, horas=R.randint(0, 10))
            linhas(tid, [andar], 'ECOMMERCE', olpn=novo_olpn, n=R.randint(2, 6))
    # BY ORDER, Persona, ALPAR e Held
    for andar, grupo in (('M1', 'B2C_MZ1R_BYOrder'), ('M2', 'B2C_MZ2R_BYOrder'), ('M3', 'B2C_MZ3R_BYOrder'), ('M2', 'BY_ORD_M2_MULTI')):
        for _ in range(R.randint(3, 9)):
            tid = tarefa('WRPICK', '3000', 'Adidas_Pick_Cart_B2C_BYOrder', andar, grupo=grupo)
            linhas(tid, [andar] if 'MULTI' not in grupo else ['M2', 'M3'], 'ECOMMERCE', olpn=novo_olpn, grupo_rec=grupo, n=R.randint(2, 5))
    for andar in ('M2', 'M3'):
        for _ in range(R.randint(2, 6)):
            tid = tarefa('WRPICK', '3000', 'Adidas_Pick_Cart_B2C_Per', andar, grupo='PERSO')
            linhas(tid, [andar], 'ECOMMERCE', olpn=novo_olpn, grupo_rec='PERSO', n=R.randint(1, 4))
        for _ in range(R.randint(3, 8)):
            tid = tarefa('WRPICK', '3000', 'Adidas_Pick_Cart_Alpar', andar)
            linhas(tid, [andar], 'APPAREL', olpn=novo_olpn)
    for andar in ('M1', 'M2', 'M3', 'MT'):
        for _ in range(R.randint(1, 5)):
            tid = tarefa('WRPICK', '2000', R.choice(['Adidas_Pick_Cart', 'Adidas_Pick_Cart_B2C']), andar)
            linhas(tid, [andar], 'APPAREL', olpn=novo_olpn, status='2000')
    # B2B Assigned e com Priority
    for i in range(14):
        andar = R.choice(['M1', 'M2', 'M3', 'MT'])
        tid = tarefa('WRPICK', '5000', 'Adidas_Pick_Cart', andar, usuario=R.choice(NOMES), prioridade=0 if i < 5 else None)
        linhas(tid, [andar], 'APPAREL' if andar in ('M2', 'M3') else 'FOOTWEAR', olpn=novo_olpn)
    for i in range(6):
        andar = R.choice(['M2', 'M3'])
        tid = tarefa('WRPICK', '3000', 'Adidas_Pick_Cart', andar, prioridade=0)
        linhas(tid, [andar], 'APPAREL', olpn=novo_olpn)
    # Carrinhos montados (PICK*) em progresso e prontos, alguns com resource batch
    batches = [f'RB{R.randint(10000, 99999)}' for _ in range(8)]
    for b in batches:
        s.add(Batch(PK=_pk(), OrgId=ORG, BatchId=b, CreatedTimestamp=criada(R.randint(1, 5))))
    carrinho = [100]
    for div, n in (('APPAREL', 18), ('FOOTWEAR', 12), ('ECOMMERCE', 22)):
        for _ in range(n):
            carrinho[0] += 1
            andar = R.choice(ANDAR_DIV[div])
            em_prog = R.random() < 0.75
            op = R.choice([o for o, d in ops.items() if d == div])
            tr = 'Adidas_Pick_Cart_B2C' if div == 'ECOMMERCE' else 'Adidas_Pick_Cart'
            tid = tarefa('PICK', '7000' if em_prog else '3000', tr, andar, usuario=op if em_prog else None,
                         carrinho=f'CART{carrinho[0]:04d}', horas=R.randint(0, 3))
            batch = R.choice(batches) if R.random() < 0.35 else None
            if div == 'ECOMMERCE':
                cont = lambda: f'T{R.randint(3000000, 3000500):08d}'  # noqa: E731
            else:
                cont = novo_olpn
            linhas(tid, [andar], div, status='7000' if em_prog else '3000', container=cont, olpn=None, completo=0.5 if em_prog else 0.0,
                   batch=batch, grupo_rec=R.choice([None, None, None, 'B2C_MZ2R_BYOrder']) if div == 'ECOMMERCE' else None)

    # ---------- Consolidação: batches com totes T* do picking até o FLW (OBPW*) e a consolidação (PACK*) ----------
    # situação de cada batch: consolidacao (tem PACK), pronta (tudo no FLW), a_caminho (falta tote no FLW), picking (tarefa aberta)
    n_aux = [900000]

    def aux(prefixo, tote, quando, alvo=None):
        n_aux[0] += 1
        s.add(TaskDetail(PK=_pk(), OrgId=ORG, TaskId=f'{prefixo}{n_aux[0]}', TaskDetailId=str(_pk()), Status='3000', TypeId=prefixo.title(),
                         SourceLocationId=alvo, TargetLocationId=alvo, SourceContainerId=tote, ItemId=item_da('ECOMMERCE'), Quantity=1,
                         CompletedQuantity=0, CreatedTimestamp=utc(quando), UpdatedTimestamp=utc(quando)))
    n_tote = [5000000]
    for i, sit in enumerate(['consolidacao', 'consolidacao', 'pronta', 'pronta', 'a_caminho', 'picking', 'picking']):
        batch = f'RBC{7100 + i}'
        base = agora - (timedelta(minutes=40) if i == 3 else timedelta(hours=R.randint(1, 5), minutes=R.randint(0, 59)))  # um pronto agora
        flw_batch = f'FLW-{R.randint(1, 4):02d}-{R.randint(1, 40):02d}'
        for k in range(R.randint(2, 3)):
            # batches 1, 3 e 4: cada carrinho vai para uma posição de FLW diferente
            flw = f'FLW-{R.randint(1, 4):02d}-{R.randint(1, 40):02d}' if i in (1, 3, 4) else flw_batch
            carrinho[0] += 1
            aberta = sit == 'picking' and k == 0
            andar = R.choice(['M1', 'M2', 'M3', 'MT'])
            op = R.choice(list(ops))
            tid = tarefa('PICK', '7000' if aberta else '8000', 'Adidas_Pick_Cart_B2C', andar, usuario=op, carrinho=f'CART{carrinho[0]:04d}', horas=3)
            for _ in range(R.randint(2, 3)):
                n_tote[0] += 1
                tote = f'T{n_tote[0]:08d}'
                linhas(tid, [andar], 'ECOMMERCE', status='7000' if aberta else '8000', container=tote, olpn=f'OL{tote}', batch=batch, n=R.randint(2, 4))
                no_flw = not (aberta or (sit == 'a_caminho' and k == 0))
                s.add(Olpn(PK=_pk(), OrgId=ORG, OlpnId=f'OL{tote}', CrossReferenceLpnId=tote, ContainerSizeId=R.choice(TAMANHOS), ContainerTypeId='CX',
                           Status='7200', CurrentLocationId=flw if no_flw else None, OrderId=R.choice(pedidos_ecom), CreatedTimestamp=utc(base)))
                fim = base + timedelta(minutes=R.randint(10, 50))
                s.add(Activity(PK=_pk(), OrgId=ORG, ActivityDateTime=utc(fim), UserId=op + DOMINIO, TransactionId='Adidas_Pick_to_Cart',
                               TransactionTypeId='Pick', ContainerId=tote, SourceLocationId=endereco(andar), ItemId=item_da('ECOMMERCE'),
                               Quantity=R.randint(1, 4), TaskId=tid, OrderId=R.choice(pedidos_ecom)))
                if not no_flw:
                    continue
                chegou = fim + timedelta(minutes=R.randint(5, 25))
                if chegou >= agora:
                    chegou = agora - timedelta(minutes=1)
                aux('OBPW', tote, chegou, flw)
                if sit == 'consolidacao':
                    aux('PACK', tote, min(agora - timedelta(minutes=1), chegou + timedelta(minutes=R.randint(5, 30))), flw)

    # ---------- outras transações do app de Produtividade (ressuprimento, auditoria, reversa) ----------
    for tr, tipo in (('Adidas_Replen_LPN', 'Replen'), ('Adidas_Putaway_LPN', 'Putaway'), ('Adidas_Pack_oLPN', 'Pack'),
                     ('Adidas_Cart_Putaway_REV_Mezz', 'Putaway'), ('Putaway_MIX', 'Putaway')):
        t = ini - timedelta(hours=16)
        while t < agora:
            turno_t = 'T1' if 6 <= t.hour < 15 else 'T2' if 15 <= t.hour < 22 else 'T3'
            for n in range(1, 7):
                quando = t + timedelta(seconds=R.randint(0, 599))
                if quando >= agora or R.random() < 0.3:
                    continue
                pack = tr == 'Adidas_Pack_oLPN'
                s.add(Activity(PK=_pk(), OrgId=ORG, ActivityDateTime=utc(quando), UserId=f'{tipo.lower()}{n}.{turno_t.lower()}{DOMINIO}',
                               TransactionId=tr, TransactionTypeId=tipo, ContainerId=f'0000{R.randint(10**9, 10**9 + 900)}',
                               ItemId=R.choice(itens)[0] if pack and R.random() > 0.02 else 'MIXED', Quantity=R.randint(1, 12),
                               OrderId=R.choice(pedidos_b2b) if pack else None))
            t += timedelta(minutes=10)

    # Estoque de alguns endereços
    for andar in ('M1', 'M2', 'M3', 'MT'):
        for i in range(30):
            loc = f'{andar}-1{i:02d}-01-A-1'
            lid = f'L{andar}{i:03d}'
            s.add(Location(PK=_pk(), LocationId=lid, DisplayLocation=loc, LocationBarcode=loc.replace('-', ''), Zone=andar, Aisle=str(100 + i)))
            for _ in range(R.randint(1, 3)):
                s.add(Inventory(PK=_pk(), OrgId=ORG, LocationId=lid, ItemId=R.choice(itens)[0], IlpnId=None, OnHand=R.randint(0, 40),
                                Allocated=R.randint(0, 5), ToBeFilled=0, InventoryTypeId='N', ProductStatusId='OK'))


if __name__ == '__main__':
    if not config.DEMO:
        raise SystemExit('Rode com PAINEL_DEMO=1 (o modo demo usa SQLite, não mexe no banco do Manhattan).')
    semear()
    print('Dados de exemplo gerados em', config.PASTA_DADOS)
