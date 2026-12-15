# -*- coding: utf-8 -*-
"""Pick cart: tarefas de picking In Progress e Ready For Assignment com pick cart. Também usado no Multinível
(só as tarefas com coleta em mais de um andar) e no BY ORDER / Persona (só os carrinhos desse tipo)."""
import re

import pandas as pd
import streamlit as st

from painel import calculos as C

from . import comum

STATUS = ['Ready For Assignment', 'In Progress']
CURTO = {'Ready For Assignment': 'Ready', 'In Progress': 'In Progress'}
SLOTS_CARRINHO = 6
MAX_COLUNAS = 9   # colunas de slot na tabela (o carrinho usa 6; até 9 com slot extra)


def tipo_de(t):
    l = t.get('totes') or []
    caixa = any(c.get('olpn') and c.get('olpn') != c.get('tote') for c in l)
    tote = any(not c.get('olpn') or c.get('olpn') == c.get('tote') for c in l)
    return 'Misto' if caixa and tote else ('B2B' if caixa else ('B2C' if tote else ''))


def ordem_slots(totes):
    """Slots em dois dígitos (01…06); repetido, sem slot ou fora de 1–60 entra depois do último (ou a partir do 01, se o carrinho não tem slot nenhum)."""
    usados, certos, extras = set(), [], []
    for c in totes:
        s = str(c.get('slot') or '').strip()
        n = int(s) if s.isdigit() else 0
        if 1 <= n <= 60 and n not in usados:
            usados.add(n)
            certos.append((n, c))
        else:
            extras.append(c)
    certos.sort(key=lambda x: x[0])
    # nenhum slot no banco: numera 01, 02… na ordem; senão os sem slot vão depois do último
    prox = 1 if not certos else max([SLOTS_CARRINHO] + [n for n, _ in certos]) + 1
    out = [(f'{n:02d}', c, '') for n, c in certos]
    for c in extras:
        out.append((f'{prox:02d}', c, str(c.get('slot') or '').strip() or 'sem slot'))
        prox += 1
    return out


def fora_do_padrao(c):
    v = str(c.get('tote') or '').strip().upper()
    if re.fullmatch(r'[TP]\d{8,10}', v) or v.startswith('TB'):
        return ''
    if c.get('olpn') and c.get('olpn') != c.get('tote') and re.fullmatch(r'[A-Z]\d{10,18}', v):
        return ''
    if re.fullmatch(r'\d{18,22}', v):
        return 'oLPN sem Cross Reference'
    return 'Planned container fora do padrão'


def tela(modo='', chave=''):
    """modo: '' (Pick cart), 'multinivel', 'byorder' ou 'persona'."""
    com_coleta = bool(modo)
    com_aviso = modo in ('byorder', 'persona')
    dados = comum.foto('pick_cart')
    if comum.aguardando(dados):
        return
    st.caption(f'Banco lido às {C.hhmm(comum.foto_quando("pick_cart")) or "—"} · atualiza a cada 1 min')
    base = [t for t in dados.get('lista') or []
            if (modo != 'multinivel' or t.get('multinivel')) and (modo != 'byorder' or t.get('byorder')) and (modo != 'persona' or t.get('persona'))]
    pos = lambda a: C.ANDARES.index(a) if a in C.ANDARES else 99  # noqa: E731
    base.sort(key=lambda t: pos(t.get('andar')))
    k = 'pc_' + (chave or modo or 'todos')
    c1, c2, c3 = st.columns([2, 2, 3])
    tipo = 'Todos'
    if not modo:
        conta = {x: sum(1 for t in base if tipo_de(t) == x) for x in ('B2B', 'B2C', 'Misto')}
        ops = ['Todos', 'B2B', 'B2C'] + (['Misto'] if conta['Misto'] else [])
        tipo = c1.segmented_control('Tipo', ops, default='Todos', key=k + '_tipo', format_func=lambda o: o if o == 'Todos' else f'{o} ({conta[o]})') or 'Todos'
    andar = c2.segmented_control('Andar', ['Todos'] + C.ANDARES, default='Todos', key=k + '_andar') or 'Todos'
    status = c3.segmented_control('Status', ['Todos'] + STATUS, default='Todos', key=k + '_status', format_func=lambda s: CURTO.get(s, s)) or 'Todos'
    busca = C.termos(st.text_input('Buscar pick cart, tote ou cross reference (vários: espaço ou vírgula)', key=k + '_busca'))

    # cards por andar
    cards = []
    for a in C.ANDARES + sorted({t.get('andar') for t in base if t.get('andar') and t.get('andar') not in C.ANDARES}):
        do_andar = [t for t in base if t.get('andar') == a]
        if not do_andar:
            continue
        tempos = [(C.tempo_desde((t.get('tempo') or {}).get('desde')), t) for t in do_andar]
        tempos = [x for x in tempos if x[0]]
        velho = max(tempos, key=lambda x: x[0]['min'], default=None)
        cards.append((a, do_andar, velho))
    if not cards:
        st.info('Nenhuma tarefa' + {'multinivel': ' multinível', 'byorder': ' de BY ORDER', 'persona': ' de Persona'}.get(modo, '') + ' com pick cart em aberto.')
        return
    for col, (a, do_andar, velho) in zip(st.columns(len(cards)), cards):
        with col, st.container(border=True):
            st.metric(a, f'{len(do_andar)} tarefas', f'{sum(len(t.get("totes") or []) for t in do_andar)} totes', delta_color='off')
            st.caption(' · '.join(f'{CURTO[s]} **{sum(1 for t in do_andar if t.get("status") == s)}**' for s in STATUS))
            if velho:
                st.caption(f'mais antiga {velho[0]["cor"]} {velho[0]["texto"]}' + (f' · {velho[1].get("carrinho")}' if velho[1].get('carrinho') else ''))
            if com_aviso:
                n = sum(1 for t in do_andar if C.aviso_byorder(t))
                if n:
                    st.markdown(f':red[⚠ {n} montado(s) abaixo do andar de início]')

    def acha(t):
        return not busca or C.bate(t.get('carrinho'), busca) or C.bate(t.get('tarefa'), busca) or \
            any(C.bate(c.get('tote'), busca) or C.bate(c.get('olpn'), busca) for c in t.get('totes') or [])

    tarefas = [t for t in base if (andar == 'Todos' or t.get('andar') == andar) and (status == 'Todos' or t.get('status') == status)
               and (modo or tipo == 'Todos' or tipo_de(t) == tipo) and acha(t)]
    linhas, estranhos = [], []
    for t in tarefas:
        slots = ordem_slots(t.get('totes') or [])
        tt = C.tempo_desde((t.get('tempo') or {}).get('desde'))
        aviso = C.aviso_byorder(t) if com_aviso else None
        # um slot por coluna (01…09), com o planned container inteiro; slot 10 em diante vai para "Outros"
        cel, outros = {}, []
        for s, c, manh in slots:
            txt = f'{"⚠ " if fora_do_padrao(c) else ""}{c.get("tote")}{"*" if manh else ""}' + (' ✓' if c.get('coletado') else '')
            if com_coleta and not c.get('coletado'):
                txt += f' · {"/".join(c.get("andares") or []) or "—"}'
            if int(s) <= MAX_COLUNAS:
                cel[s] = txt
            else:
                outros.append(f'{s} {txt}')
        if any(fora_do_padrao(c) for _, c, _ in slots):
            estranhos.append(t.get('carrinho') or t.get('tarefa'))
        linhas.append({'Andar': (t.get('andar') or '—') + (f' ⚠ começar no {aviso["comeca"]}' if aviso else ''),
                       'Tarefa': t.get('tarefa'), 'Status': CURTO.get(t.get('status'), t.get('status')),
                       'Current user': t.get('usuario') or '—', 'Pick cart': t.get('carrinho') or '—',
                       'Tempo': f'{tt["cor"]} {tt["texto"]}' if tt else '—', 'Totes': len(slots),
                       **{f'Slot {k}': v for k, v in cel.items()}, 'Outros': '  |  '.join(outros),
                       'Andares': ', '.join(t.get('andares') or []), 'Montou': t.get('montou') or '—',
                       'Transação': ' · '.join(x for x in (t.get('transacao'), t.get('origem')) if x)})
    df = pd.DataFrame(linhas)
    st.markdown(f'**{len(tarefas)} tarefa(s) · {C.fmt(df["Totes"].sum() if len(df) else 0)} totes** · '
                f'{andar if andar != "Todos" else "todos os andares"} · {status if status != "Todos" else "todos os status"}')
    if estranhos:
        st.warning(f'⚠ {len(estranhos)} carrinho(s) com planned container fora do padrão (tote é T/P + 8 ou 9 dígitos ou TB*; '
                   f'caixa é o Cross Reference do oLPN): {", ".join(map(str, estranhos[:5]))}{"…" if len(estranhos) > 5 else ""}')
    if df.empty:
        st.caption('Nenhuma tarefa com esse filtro.')
        return
    # sempre as colunas 01…06 (o carrinho tem 6 slots); 07…09 só quando algum carrinho usa
    slots_cols = [f'Slot {n:02d}' for n in range(1, MAX_COLUNAS + 1) if n <= SLOTS_CARRINHO or f'Slot {n:02d}' in df.columns]
    for c in slots_cols:
        if c not in df.columns:
            df[c] = ''
    df[slots_cols] = df[slots_cols].fillna('')
    if not df['Outros'].any():
        df = df.drop(columns=['Outros'])
    ordem = ['Andar', 'Tarefa', 'Status', 'Current user', 'Pick cart', 'Tempo', 'Totes'] + slots_cols
    df = df[ordem + [c for c in df.columns if c not in ordem]]
    largura = 200 if com_coleta else 145   # px: cabe o código inteiro (14 dígitos + ⚠ ✓ *)
    comum.tabela(df, column_config={**{c: st.column_config.TextColumn(c, width=largura) for c in slots_cols},
                                    'Tarefa': st.column_config.TextColumn(pinned=True),
                                    'Pick cart': st.column_config.TextColumn(pinned=True),
                                    'Totes': st.column_config.NumberColumn(width='small')})
    comum.baixar_csv(df, 'pick_cart' + ('_' + modo if modo else ''))
    st.caption('Uma coluna por slot. * = slot repetido ou fora do carrinho no banco (foi para o próximo slot livre). ✓ = já coletado.' + (' Depois do tote: os andares que ainda faltam coletar.' if com_coleta else '') + ' Tempo: PICK desde a última atualização da tarefa; '
               'as outras desde a criação da oLPN mais velha (🟢 até 5h, 🟡 até 8h, 🔴 mais).')


@st.fragment(run_every=comum.ATUALIZA_S)
def conteudo():
    tela()


def pagina():
    st.title('Pick cart')
    conteudo()
