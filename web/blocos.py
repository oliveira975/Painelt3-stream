# -*- coding: utf-8 -*-
"""Peças das telas da web. Cada tela devolve uma lista de blocos (dicionários) e o template _blocos.html desenha:

    kpis      números grandes lado a lado            tabela    tabela com exportar CSV
    cards     grade de cartões                       secao     painel com título e blocos dentro
    aviso     faixa colorida (ok, aviso, ruim)       nota      texto pequeno e cinza
    colunas   blocos lado a lado                     detalhes  abre e fecha (<details>)
    lista     itens com título e texto               chips     etiquetas
    form      formulário (GET filtra, POST salva)    html      SVG ou HTML pronto
    codigo    texto para copiar                      titulo    subtítulo de seção

Texto com **negrito** vira <b> (filtro md). Célula de tabela pode ser cel(texto, tom='ruim', dica='...')."""
from markupsafe import Markup

from painel import calculos as C


def _txt(v):
    if v is None:
        return ''
    if isinstance(v, bool):
        return 'sim' if v else ''
    if isinstance(v, float) and v != v:   # NaN
        return ''
    if isinstance(v, (int, float)):
        return C.fmt(v)
    return v


# ------------------------------------------------------------------ peças


def cel(v, tom='', dica='', mono=False, forte=False):
    return {'v': _txt(v), 'tom': tom, 'dica': dica, 'mono': mono, 'forte': forte, 'n': isinstance(v, (int, float)) and not isinstance(v, bool)}


def kpi(rot, valor, sub='', tom='', dica=''):
    return {'rot': rot, 'valor': _txt(valor), 'sub': sub, 'tom': tom, 'dica': dica}


def kpis(itens):
    return {'t': 'kpis', 'itens': [i for i in itens if i]}


def card(titulo, valor='', sub='', linhas=(), tom='', chips=(), blocos=(), dica='', extra=''):
    return {'titulo': titulo, 'valor': _txt(valor), 'sub': sub, 'linhas': [l for l in linhas if l], 'tom': tom,
            'chips': list(chips), 'blocos': list(blocos), 'dica': dica, 'extra': extra}


def cards(itens, larg=200):
    return {'t': 'cards', 'itens': list(itens), 'larg': larg}


def tabela(linhas, colunas=None, csv='', titulo='', vazio='Nada para mostrar.', mono=(), tom_linha=None, compacta=False, altura=0):
    """linhas: lista de dicionários (ou de listas, com colunas). mono: colunas em fonte de código.
    tom_linha(linha) -> 'ruim' | 'aviso' | 'ok' | '' pinta a linha inteira."""
    linhas = list(linhas or [])
    if colunas is None:
        colunas = []
        for l in linhas:
            for k in l:
                if k not in colunas:
                    colunas.append(k)
    corpo = []
    for l in linhas:
        vals = [l.get(c) for c in colunas] if isinstance(l, dict) else list(l)
        cels = []
        for c, v in zip(colunas, vals):
            x = v if isinstance(v, dict) and 'v' in v else cel(v)
            if c in mono:
                x = {**x, 'mono': True}
            cels.append(x)
        corpo.append({'cels': cels, 'tom': tom_linha(l) if tom_linha else ''})
    num = [bool(corpo) and all(r['cels'][i]['n'] or r['cels'][i]['v'] in ('', '—') for r in corpo) for i in range(len(colunas))]
    return {'t': 'tabela', 'colunas': colunas, 'linhas': corpo, 'num': num, 'csv': csv, 'titulo': titulo, 'vazio': vazio,
            'compacta': compacta, 'altura': altura}


def secao(titulo, *blocos, sub='', hora='', dica='', id=''):
    return {'t': 'secao', 'titulo': titulo, 'sub': sub, 'hora': hora, 'dica': dica, 'blocos': _plano(blocos), 'id': id}


def colunas(*listas, larg=0):
    return {'t': 'colunas', 'itens': [_plano(l if isinstance(l, (list, tuple)) else [l]) for l in listas], 'larg': larg}


def detalhes(resumo, *blocos, id=''):
    return {'t': 'detalhes', 'resumo': resumo, 'blocos': _plano(blocos), 'id': id or resumo}


def aviso(texto, tom='info'):
    return {'t': 'aviso', 'texto': texto, 'tom': tom}


def nota(texto):
    return {'t': 'nota', 'texto': texto}


def titulo(texto, sub=''):
    return {'t': 'titulo', 'texto': texto, 'sub': sub}


def chip(texto, tom='', dica='', mono=True):
    return {'texto': texto, 'tom': tom, 'dica': dica, 'mono': mono}


def chips(itens):
    return {'t': 'chips', 'itens': list(itens)}


def item(titulo, texto='', tag='', icone='', tom=''):
    return {'titulo': titulo, 'texto': texto, 'tag': tag, 'icone': icone, 'tom': tom}


def lista(itens):
    return {'t': 'lista', 'itens': list(itens)}


def codigo(texto):
    return {'t': 'codigo', 'texto': texto}


def html(markup):
    return {'t': 'html', 'html': Markup(markup)}


def progresso(pct, texto=''):
    return {'t': 'progresso', 'pct': max(0, min(100, pct or 0)), 'texto': texto}


# ------------------------------------------------------------------ formulários


def campo(tipo, nome, rotulo='', valor=None, opcoes=(), dica='', **kw):
    """tipo: text, number, textarea, select, radio (botões), checks (vários), file, hidden, search."""
    ops = [(o, o) if not isinstance(o, (tuple, list)) else tuple(o) for o in opcoes]
    return {'tipo': tipo, 'nome': nome, 'rotulo': rotulo, 'valor': '' if valor is None else valor, 'opcoes': ops, 'dica': dica, **kw}


def form(campos, acao='', metodo='get', botoes=(('', 'Buscar', True),), linha=True, arquivo=False):
    """botoes: (valor do campo 'botao', texto, primário). GET recarrega a tela com os campos no endereço;
    POST vai para /acoes/<tela>/<acao> e volta para a tela com a mensagem."""
    return {'t': 'form', 'campos': list(campos), 'acao': acao, 'metodo': metodo, 'botoes': list(botoes), 'linha': linha,
            'arquivo': arquivo}


# ------------------------------------------------------------------ filtros (sobem para o endereço e relêem o miolo)


def f_seg(nome, opcoes, valor, rotulo='', recarrega=False):
    """recarrega=True: trocar o valor recarrega a página inteira (quando muda o que aparece fora do miolo)."""
    return {'tipo': 'seg', 'nome': nome, 'rotulo': rotulo, 'valor': valor, 'recarrega': recarrega,
            'opcoes': [(o, o) if not isinstance(o, (tuple, list)) else tuple(o) for o in opcoes]}


def f_busca(nome, valor, placeholder='Buscar'):
    return {'tipo': 'busca', 'nome': nome, 'valor': valor, 'placeholder': placeholder}


def f_select(nome, opcoes, valor, rotulo='', recarrega=False):
    return {'tipo': 'select', 'nome': nome, 'rotulo': rotulo, 'valor': valor, 'recarrega': recarrega,
            'opcoes': [(o, o) if not isinstance(o, (tuple, list)) else tuple(o) for o in opcoes]}


def escolha(q, nome, opcoes, padrao):
    """Valor do filtro no endereço, só se for uma das opções."""
    v = q.get(nome, padrao)
    vals = [o[0] if isinstance(o, (tuple, list)) else o for o in opcoes]
    return v if v in vals else padrao


def _plano(blocos):
    out = []
    for b in blocos:
        if b is None or b is False:
            continue
        if isinstance(b, (list, tuple)):
            out += _plano(b)
        else:
            out.append(b)
    return out


plano = _plano
