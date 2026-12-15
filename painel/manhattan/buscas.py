# -*- coding: utf-8 -*-
"""Buscas da aba Ferramentas: rastreio de tote, monitor de tarefas, planned container, endereços e re-separação."""
import base64
import io
from collections import OrderedDict, defaultdict
from datetime import timedelta

from . import consultas as m
from .carrinhos import eh_flw, eh_obpw, eh_servico, _registros_dos_totes
from .consultas import agora_local, f, floor_of, hora_local, iso, ler_iso, rnd, s, sv, usuario
from .telas import USUARIO_PUTWALL, agora_iso


class ErroBusca(Exception):
    """Erro pra mostrar pra quem buscou (código inválido, nada achado...)."""


# ------------------------------------------------------------------ Rastreio de tote avulso

def rastrear_totes(totes, horas=12):
    lista = list(dict.fromkeys(t.strip().upper() for t in totes if t and t.strip()))
    if not lista:
        raise ErroBusca('Bipe pelo menos um tote.')
    if len(lista) > 300:
        raise ErroBusca('No máximo 300 totes por vez.')
    horas = max(1, min(72, int(horas)))
    agora = agora_local()
    inicio = agora - timedelta(hours=horas)
    por_tote, obpw = _registros_dos_totes(lista, inicio, agora)

    def eh_inicio(r):  # começo de uma volta nova do tote
        return not eh_servico(r) and sv(r, 'TransactionTypeId') in ('Pick', 'MakePickCart')

    def resumo(h, r):
        return {'hora': iso(h), 'usuario': usuario(r, 'UserId'), 'servico': eh_servico(r), 'putwall': eh_servico(r) or eh_obpw(r),
                'tipo': sv(r, 'TransactionTypeId'), 'transacao': sv(r, 'TransactionId'), 'origem': s(r, 'SourceLocationId'),
                'destino': s(r, 'TargetLocationId'), 'item': s(r, 'ItemId'), 'qtd': f(r, 'Quantity'), 'tarefa': s(r, 'TaskId')}
    chegaram, resultado, n_act, n_det = 0, [], 0, 0
    for tote in lista:
        regs = list(reversed(por_tote.get(tote, [])))  # mais novo primeiro
        n_act += len(regs)
        n_det += len(obpw.get(tote, []))
        corte = next((i for i, (_, r) in enumerate(regs) if eh_inicio(r)), len(regs))
        ciclo = regs[:corte]
        h_inicio = regs[corte][0] if corte < len(regs) else None
        servico = next(((h, r) for h, r in reversed(ciclo) if eh_servico(r)), None)
        tarefa, fonte = next(((h, r) for h, r in ciclo if eh_obpw(r)), None), 'atividade'
        if not tarefa:
            tarefa = next(((h, d) for h, d in reversed(obpw.get(tote, [])) if eh_flw(d) and (h_inicio is None or h >= h_inicio)), None)
            fonte = 'task details'
        putwall = bool(servico or tarefa)
        chegaram += putwall
        chegada = (servico or tarefa)[0] if putwall else None
        resultado.append({
            'tote': tote, 'status': 'putwall' if putwall else ('sem_registro' if not regs else 'a_caminho'),
            'chegada': iso(chegada) if chegada else None,
            'local_chegada': s(servico[1], 'TargetLocationId') if servico else None,
            'putwall': {'target': sv(tarefa[1], 'TargetLocationId'),
                        'usuario': usuario(tarefa[1], 'CurrentUserId') or usuario(tarefa[1], 'UserId'),
                        'tarefa': sv(tarefa[1], 'TaskId'), 'hora': iso(tarefa[0]), 'fonte': fonte} if tarefa else None,
            'ultimo': resumo(*regs[0]) if regs else None, 'registros': len(regs),
            'historico': [resumo(h, r) for h, r in regs[:40]],
        })
    return {'totes': resultado, 'total': len(lista), 'no_putwall': chegaram,
            'periodo': {'inicio': iso(inicio), 'fim': iso(agora), 'horas': horas}, 'usuario_putwall': USUARIO_PUTWALL,
            'linhas_activity': n_act, 'linhas_task_details': n_det, 'lido_em': agora_iso()}


# ------------------------------------------------------------------ Monitor de tarefas

def rastrear_tarefas(tarefas):
    """Tarefa (WRPICK) -> oLPNs das linhas -> Cross Reference -> PICK* que ficou com o oLPN e o pick cart."""
    pedidas = list(dict.fromkeys(t.strip().upper() for t in tarefas if t and len(t.strip()) >= 3))
    if not pedidas:
        raise ErroBusca('Informe as tarefas.')
    if len(pedidas) > 100:
        raise ErroBusca('No máximo 100 tarefas.')
    olpns_da = OrderedDict((t, []) for t in pedidas)
    enderecos_da = defaultdict(list)
    for d in m.detalhes(pedidas):
        t = sv(d, 'TaskId').upper()
        o, e = s(d, 'OlpnId'), s(d, 'SourceLocationId')
        if t in olpns_da and o and o not in olpns_da[t]:
            olpns_da[t].append(o)
        if e and e not in enderecos_da[t] and len(enderecos_da[t]) < 80:
            enderecos_da[t].append(e)
    todos = sorted({o for l in olpns_da.values() for o in l})
    ol = {sv(o, 'OlpnId'): o for o in m.olpns(todos)} if todos else {}
    picks_do = defaultdict(lambda: defaultdict(set))
    for d in (m.detalhes_por_olpns(todos) if todos else []):
        t = sv(d, 'TaskId')
        if t.upper().startswith('PICK') and s(d, 'OlpnId'):
            conts = picks_do[s(d, 'OlpnId')][t]
            if s(d, 'PlannedContainerId'):
                conts.add(s(d, 'PlannedContainerId'))
    ids = sorted(set(pedidas) | {p for mp in picks_do.values() for p in mp})
    achadas = {sv(t, 'TaskId').upper(): t for t in m.tarefas(ids=ids)}
    st = lambda t: t.get('StatusDescription') or sv(t, 'Status')  # noqa: E731
    saida = []
    for tarefa, lista in olpns_da.items():
        wr = achadas.get(tarefa)
        olpns = []
        for o in lista:
            x = ol.get(o)
            picks = []
            for p, conts in sorted(picks_do.get(o, {}).items()):
                t = achadas.get(p.upper())
                picks.append({'tarefa': p, 'containers': sorted(conts), 'carrinho': s(t, 'PickCartNumber') if t else None,
                              'status': st(t) if t else None, 'usuario': usuario(t, 'CurrentUserId') if t else None,
                              'atualizada': s(t, 'UpdatedTimestamp') if t else None})
            olpns.append({'olpn': o, 'cross_ref': s(x, 'CrossReferenceLpnId') if x else None,
                          'status': x.get('StatusDescription') if x else None,
                          'local': (s(x, 'CurrentLocationId') or s(x, 'FirstLocationId')) if x else None, 'picks': picks})
        saida.append({'tarefa': tarefa, 'achada': bool(wr) or bool(lista), 'status': st(wr) if wr else None,
                      'usuario': usuario(wr, 'CurrentUserId') if wr else None, 'transacao': s(wr, 'TransactionId') if wr else None,
                      'prioridade': wr.get('Priority') if wr else None, 'origem': s(wr, 'SourceLocationId') if wr else None,
                      'carrinho': s(wr, 'PickCartNumber') if wr else None, 'enderecos': enderecos_da.get(tarefa, []), 'olpns': olpns})
    return {'tarefas': saida}


# ------------------------------------------------------------------ Planned container

def _resumo_detalhe(d):
    return {'tipo': d.get('TypeId'), 'status': d.get('StatusDescription'), 'item': d.get('ItemId'), 'quantidade': d.get('Quantity'),
            'origem': d.get('SourceLocationId'), 'pedido': d.get('OrderId'), 'criado_em': d.get('CreatedTimestamp')}


def planned_container(container, status='3000'):
    container = (container or '').strip().upper()
    if not container:
        raise ErroBusca('Informe o container.')
    por_tarefa, sem_tarefa = OrderedDict(), []
    for d in m.detalhes_abertos_do_container(container):
        if s(d, 'TaskId'):
            por_tarefa.setdefault(s(d, 'TaskId'), []).append(d)
        else:
            sem_tarefa.append(d)
    tasks = m.tarefas(status=None if status == 'todos' else status, ids=list(por_tarefa)) if por_tarefa else []
    return {'container': container, 'status_filtrado': status, 'tem_tarefa_pendente': bool(tasks),
            'tarefas': [{'tarefa': sv(t, 'TaskId'), 'status': t.get('StatusDescription'), 'origem': t.get('SourceLocationId'),
                         'andar': floor_of(s(t, 'SourceLocationId')), 'transacao': t.get('TransactionId'),
                         'criada_em': t.get('CreatedDateTime'),
                         'itens': [_resumo_detalhe(d) for d in por_tarefa.get(sv(t, 'TaskId'), [])]} for t in tasks],
            'itens_sem_tarefa': [_resumo_detalhe(d) for d in sem_tarefa]}


# ------------------------------------------------------------------ Endereços (estoque + o que mexeu desde a última reabastecida)

def _atividades_desde_reab(local, dias=30, maximo=200, sem_reab=5):
    ate = agora_local()
    entradas, _ = m.atividades_do_endereco(local, 'TargetLocationId', ate - timedelta(days=dias), ate, 1)
    if not entradas:
        rows, _ = m.atividades_do_endereco(local, 'SourceLocationId', ate - timedelta(days=dias), ate, sem_reab)
        return {'lista': rows, 'reab': False, 'cortado': False}
    desde = hora_local(entradas[0]['ActivityDateTime'])
    saidas, ns = m.atividades_do_endereco(local, 'SourceLocationId', desde, ate, maximo)
    entrou, ne = m.atividades_do_endereco(local, 'TargetLocationId', desde, ate, maximo)
    vistos, rows = set(), []
    for r in sorted(saidas + entrou, key=lambda r: r['ActivityDateTime'] or '', reverse=True):
        if r['PK'] not in vistos:
            vistos.add(r['PK'])
            rows.append(r)
    return {'lista': rows[:maximo], 'reab': True, 'cortado': ns > maximo or ne > maximo or len(rows) > maximo}


def enderecos(locais_txt, andar=''):
    andar = (andar or '').strip().upper()
    if isinstance(locais_txt, (list, tuple)):
        locais_txt = ','.join(locais_txt)
    locais = []
    for l in str(locais_txt or '').replace(';', ',').replace('\n', ',').replace(' ', ',').split(','):
        l = l.strip().upper()
        if andar and l[:1].isdigit():
            l = f'{andar}-{l}'
        if l and l not in locais:
            locais.append(l)
    if not locais:
        raise ErroBusca('Informe o endereço.')
    r = m.estoque_dos_enderecos(locais)
    for loc in r:
        try:
            loc['Atividades'] = _atividades_desde_reab(loc['DisplayLocation'])
        except Exception as e:  # noqa: BLE001
            loc['Atividades'] = {'erro': str(e)}
    return {'busca': locais, 'faltou_andar': not r and any(l[:1].isdigit() for l in locais), 'locais': r}


# ------------------------------------------------------------------ Re-separação

def _horario_template(iso_utc):
    t = ler_iso(iso_utc)
    if not t:
        return ''
    t -= timedelta(hours=3)
    meses = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December']
    return f"{meses[t.month - 1]} {t.day}, {t.year} {t.hour % 12 or 12}:{t:%M:%S} {'AM' if t.hour < 12 else 'PM'} GMT-3"


def re_separacao(codigo):
    """Linhas do template de re-separação de uma oLPN (cross reference) ou de um tote (T...). Só o já separado."""
    code = (codigo or '').strip().upper()
    itens = OrderedDict()
    if code.startswith('T'):
        rows = m.ultimas_picks_do_tote(code)
        if not rows:
            raise ErroBusca(f'Nenhuma tarefa de picking com o tote {code}.')
        tarefa = sv(rows[0], 'TaskId')
        detalhes = [d for d in rows if sv(d, 'TaskId') == tarefa and sv(d, 'Status') != '9000']
        for d in detalhes:
            if s(d, 'ItemId'):
                k = (sv(d, 'OlpnId'), sv(d, 'OrderId'), s(d, 'ItemId'))
                itens[k] = itens.get(k, 0) + f(d, 'CompletedQuantity')
        titulo = f'{code} · tarefa {tarefa}'
    else:
        olpns = m.olpn_por_codigo(code)
        if not olpns:
            raise ErroBusca(f'Nenhuma oLPN com o cross reference {code}.')
        o = olpns[0]
        olpn = sv(o, 'OlpnId')
        for d in m.detalhes_do_olpn([olpn]):
            if s(d, 'ItemId'):
                k = (olpn, s(d, 'OrderId') or s(o, 'OrderId') or '', s(d, 'ItemId'))
                itens[k] = itens.get(k, 0) + f(d, 'PickedQuantity')
        detalhes = [d for d in m.detalhes_por_olpns([olpn]) if sv(d, 'Status') != '9000']
        titulo = f"{s(o, 'CrossReferenceLpnId') or code} · {olpn}"
    itens = OrderedDict((k, q) for k, q in itens.items() if q > 0)
    if not itens:
        raise ErroBusca(f'{titulo}: nenhuma peça separada (picked) ainda.')
    ultima = {}
    for d in detalhes:
        if sv(d, 'Status') == '8000':
            quando, quem = s(d, 'UpdatedTimestamp') or '', s(d, 'CurrentUserId') or ''
            if quando > ultima.get(sv(d, 'TaskId'), ('', ''))[1]:
                ultima[sv(d, 'TaskId')] = (quem, quando)
    geral = max(ultima.values(), key=lambda x: x[1], default=None)

    def do_item(olpn, item):
        c = [ultima[sv(d, 'TaskId')] for d in detalhes
             if sv(d, 'OlpnId') == olpn and sv(d, 'ItemId') == item and sv(d, 'TaskId') in ultima]
        return max(c, key=lambda x: x[1]) if c else geral

    def divisao(olpn, item):
        for d in detalhes:
            if sv(d, 'OlpnId') == olpn and sv(d, 'ItemId') == item:
                a = floor_of(s(d, 'SourceLocationId'))
                if a in ('M2', 'M3'):
                    return 'Apparel'
                if a in ('M1', 'MT'):
                    return 'Footwear'
        return None
    sem_andar = sorted({i for (o, _, i) in itens if divisao(o, i) is None})
    cadastro = {}
    for it in (m.itens(sem_andar) if sem_andar else []):
        mt = s(it, 'MerchandizingType')
        cadastro[sv(it, 'ItemId')] = {'01': 'Footwear', '02': 'Apparel', '03': 'Apparel'}.get(mt, mt or '')
    hoje = agora_local().strftime('%d/%m/%Y')
    linhas = []
    for (olpn, dn, item), q in itens.items():
        u, quando = do_item(olpn, item) or ('', '')
        linhas.append({'data': hoje, 'nf': '-', 'dn': dn, 'olpn': olpn, 'sku': item, 'divisao': divisao(olpn, item) or cadastro.get(item, ''),
                       'quant': rnd(q), 'ultima_posicao': '-', 'usuario': (u or '').split('@')[0], 'horario': _horario_template(quando),
                       'area': 'Picking', 'aprovador': 'Cássio Souza'})
    return {'codigo': code, 'titulo': titulo, 'linhas': linhas}


CABECALHO_RESEP = ['Data Solicitação', 'NF', 'DN', 'OLPN', 'Sku', 'Divisão', 'Quant.', 'Última posição',
                   'Usuário que movimentou a última posição', 'Horário da última movimentação', 'Solicitante',
                   'Área do Solicitante', 'APROVADOR']
CHAVES_RESEP = ['data', 'nf', 'dn', 'olpn', 'sku', 'divisao', 'quant', 'ultima_posicao', 'usuario', 'horario', 'solicitante',
                'area', 'aprovador']


def re_separacao_varios(codigos_txt, solicitante=''):
    """Vários códigos (oLPN cross reference ou tote): {grupos, linhas, erros, pecas, cabecalho, xlsx_base64}."""
    import re
    codigos = list(dict.fromkeys(c.strip().upper() for c in re.split(r'[\s,;]+', codigos_txt or '') if len(c.strip()) >= 3))
    if not codigos:
        raise ErroBusca('Informe o cross reference ou o tote.')
    solicitante = (solicitante or '').strip()
    grupos, linhas, erros = [], [], []
    for c in codigos:
        try:
            r = re_separacao(c)
        except ErroBusca as e:
            erros.append(str(e))
            continue
        for l in r['linhas']:
            linhas.append(dict(l, solicitante=solicitante))
        grupos.append({'titulo': r['titulo'], 'linhas': len(r['linhas'])})
    v = {'grupos': grupos, 'linhas': linhas, 'erros': erros, 'pecas': sum(l['quant'] for l in linhas), 'cabecalho': CABECALHO_RESEP}
    if linhas:
        try:
            v['xlsx_base64'] = _excel_resep(linhas)
        except Exception as e:  # noqa: BLE001
            v['xlsx_erro'] = str(e)
    return v


def _excel_resep(linhas):
    """Como o template: cabeçalho amarelo em negrito e borda em todas as células."""
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
    wb = Workbook()
    ws = wb.active
    ws.title = 'Re-separação'
    fina = Side(style='thin')
    borda = Border(left=fina, right=fina, top=fina, bottom=fina)
    centro = Alignment(horizontal='center', vertical='center', wrap_text=True)
    ws.append(CABECALHO_RESEP)
    for c in ws[1]:
        c.font = Font(bold=True)
        c.fill = PatternFill('solid', fgColor='FFC000')
        c.border, c.alignment = borda, centro
    for l in linhas:
        ws.append([l.get(k, '') for k in CHAVES_RESEP])
        for c in ws[ws.max_row]:
            c.border, c.alignment = borda, Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 32
    for i, w in enumerate([16, 6, 13, 24, 14, 11, 8, 14, 34, 34, 20, 18, 16]):
        ws.column_dimensions[chr(65 + i)].width = w
    buf = io.BytesIO()
    wb.save(buf)
    return base64.b64encode(buf.getvalue()).decode()
