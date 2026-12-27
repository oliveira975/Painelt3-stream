# -*- coding: utf-8 -*-
"""Disponível × falta para a meta em "barra que enche até a meta" (fácil de ler): a barra inteira é o que falta bipar
para bater a meta; ela enche com o disponível, cada status com a sua cor. Número grande: quanto da falta o disponível
cobre. Sem SVG (o st.html tira): funciona igual no Streamlit (st.html) e na web (bloco html)."""
from html import escape

from . import calculos as C
from . import visao as V

CSS = """
<style>
.dispx { display: grid; gap: 12px; font-family: inherit; }
.dispx .dx-card { padding: 12px 14px; border: 1px solid rgba(128,128,128,.28); border-radius: 10px; border-left-width: 5px; }
.dispx .dx-card.ok { border-left-color: #2fa45a; }
.dispx .dx-card.ruim { border-left-color: #e5484d; }
.dispx .dx-topo { display: flex; justify-content: space-between; align-items: baseline; gap: 10px; flex-wrap: wrap; }
.dispx .dx-topo b { font-size: 15px; }
.dispx .dx-pct { font-size: 26px; font-weight: 800; line-height: 1; white-space: nowrap; }
.dispx .dx-pct small { font-size: 12px; font-weight: 600; opacity: .7; margin-left: 4px; }
.dispx .ok .dx-pct { color: #2fa45a; }
.dispx .ruim .dx-pct { color: #e5484d; }
.dispx .dx-frase { margin: 4px 0 10px; font-size: 13px; font-weight: 600; }
.dispx .ok .dx-frase { color: #2fa45a; }
.dispx .ruim .dx-frase { color: #e5484d; }
/* trilho = 100% do que falta (ou do disponível, quando sobra); a linha preta marca a meta */
.dispx .dx-trilho { position: relative; margin-top: 22px; display: flex; gap: 3px; height: 30px; border-radius: 9px; overflow: visible;
                 background: repeating-linear-gradient(-45deg, rgba(128,128,128,.14) 0 6px, rgba(128,128,128,.24) 6px 12px); }
.dispx .dx-parte { position: relative; height: 100%; display: flex; align-items: center; justify-content: center; overflow: hidden; color: #fff;
                font-size: 11.5px; font-weight: 700; white-space: nowrap; border-radius: 9px; padding: 0 6px; box-sizing: border-box; }
.dispx .dx-parte.claro { color: #1f2328; }
.dispx .dx-sobra { height: 100%; }   /* o pedaço vazio do trilho (o que ainda falta) */
.dispx .dx-meta { position: absolute; top: -6px; bottom: -6px; width: 3px; margin-left: -1.5px; border-radius: 2px; background: currentColor; }
.dispx .dx-meta span { position: absolute; top: -19px; transform: translateX(-50%); font-size: 11px; font-weight: 700; white-space: nowrap; }
.dispx .dx-regua { display: flex; justify-content: space-between; margin-top: 4px; font-size: 11px; opacity: .65; }
.dispx .dx-itens { display: flex; flex-wrap: wrap; gap: 6px 14px; margin-top: 8px; font-size: 12.5px; }
.dispx .dx-itens span { display: inline-flex; align-items: center; gap: 6px; }
.dispx .dx-itens i { width: 11px; height: 11px; border-radius: 3px; display: inline-block; }
.dispx .dx-itens b { font-weight: 800; }
.dispx .dx-itens .dx-zero { opacity: .45; }
</style>
"""


def _clara(cor):
    """Cor de fundo clara (número em escuro para ler)."""
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    return 0.299 * r + 0.587 * g + 0.114 * b > 170


def _card(l):
    tom, frase = V.frase_disponivel(l)
    disp, falta = l['disp'], l['falta']
    partes = [(k, l[k], cor) for k, cor in V.CORES_DISP.items()]
    tem_meta = falta is not None and falta > 0
    total = max(disp, falta if tem_meta else 0, 1)     # o trilho vai até o maior dos dois
    # cada parte cresce na proporção das peças (flex-grow) e nunca fica menor que o seu número (min-width);
    # o pedaço vazio (o que ainda falta) entra como mais uma parte, sem cor
    barras = ''.join(
        f'<div class="dx-parte{" claro" if _clara(cor) else ""}" style="flex:{v} 1 0;min-width:calc({len(C.fmt(v))}ch + 12px);'
        f'background:{cor}" title="{escape(k)}: {C.fmt(v)} peças">{C.fmt(v)}</div>'
        for k, v, cor in partes if v > 0)
    if total > disp:
        barras += f'<div class="dx-sobra" style="flex:{total - disp} 1 0"></div>'
    marca = ''
    if tem_meta:
        x = 100 * falta / total
        marca = f'<div class="dx-meta" style="left:{x:.2f}%"><span>meta</span></div>'
        pct = 100 * disp / falta
        topo = f'<span class="dx-pct">{C.fmt(round(pct))}%<small>do que falta</small></span>'
        regua = f'<div class="dx-regua"><span>0</span><span>falta para a meta: {C.fmt(falta)}</span></div>'
    else:
        topo = f'<span class="dx-pct">{C.fmt(disp)}<small>peças</small></span>'
        regua = ''
    itens = ''.join(f'<span class="{"dx-zero" if v <= 0 else ""}"><i style="background:{cor}"></i>{escape(k)} <b>{C.fmt(v)}</b></span>'
                    for k, v, cor in partes)
    itens += f'<span>= Total disponível <b>{C.fmt(disp)}</b></span>'
    return (f'<div class="dx-card {tom}"><div class="dx-topo"><b>{escape(l["nome"])}</b>{topo}</div>'
            f'<p class="dx-frase">{escape(frase)}</p>'
            f'<div class="dx-trilho">{barras}{marca}</div>{regua}<div class="dx-itens">{itens}</div></div>')


def html(linhas):
    """Um cartão por divisão (BY ORDER e Persona também)."""
    if not linhas:
        return ''
    return CSS + '<div class="dispx">' + ''.join(_card(l) for l in linhas) + '</div>'
