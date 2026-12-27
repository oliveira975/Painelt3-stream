# -*- coding: utf-8 -*-
"""Gráficos em SVG montados no servidor (sem biblioteca de gráficos no navegador). As cores de texto e grade vêm
do tema (classes do tema.css), então funcionam no claro e no escuro."""
from html import escape

from markupsafe import Markup

from painel import calculos as C


def _n(v):
    return C.fmt(v)


def _coluna(x, base, larg, alt, raio=6):
    """Caminho SVG de uma coluna com o topo arredondado (a base fica reta, no eixo)."""
    if alt <= 0:
        return ''
    r = min(raio, larg / 2, alt)
    y = base - alt
    return (f'M{x:.1f},{base:.1f}V{y + r:.1f}Q{x:.1f},{y:.1f} {x + r:.1f},{y:.1f}H{x + larg - r:.1f}'
            f'Q{x + larg:.1f},{y:.1f} {x + larg:.1f},{y + r:.1f}V{base:.1f}Z')


def barras_hora(horas, valores, metas=None, cor='#d40511'):
    """Barras de peças por hora + a meta ajustada de cada hora em linha tracejada."""
    w, h, base, topo = 320, 118, 98, 8
    vals = [v or 0 for v in valores]
    mets = [m for m in (metas or [])]
    maior = max([*vals, *[m for m in mets if m]] or [0]) or 1
    passo = w / max(1, len(horas))
    larg = passo * 0.52
    y = lambda v: base - (base - topo) * (v / maior)  # noqa: E731
    partes = [f'<svg class="graf" viewBox="0 0 {w} {h}" role="img" aria-label="Peças por hora">',
              f'<line class="graf-eixo" x1="0" y1="{base}" x2="{w}" y2="{base}"/>']
    for i, (hr, v) in enumerate(zip(horas, vals)):
        x = i * passo + (passo - larg) / 2
        alt = max(0.0, base - y(v))
        meta_txt = f' · meta {_n(mets[i])}' if i < len(mets) and mets[i] else ''
        partes.append(f'<g><title>{hr}h: {_n(v)} peças{meta_txt}</title>'
                      f'<path d="{_coluna(x, base, larg, alt)}" fill="{cor}"/></g>')
        partes.append(f'<text class="graf-rot" x="{i * passo + passo / 2:.1f}" y="{h - 4}" text-anchor="middle">{hr}h</text>')
    pontos = [(i * passo + passo / 2, y(m)) for i, m in enumerate(mets) if m]
    if len(pontos) > 1:
        partes.append('<polyline class="graf-meta" points="' + ' '.join(f'{x:.1f},{yy:.1f}' for x, yy in pontos) + '"/>')
    for x, yy in pontos:
        partes.append(f'<circle class="graf-meta-ponto" cx="{x:.1f}" cy="{yy:.1f}" r="2.6"/>')
    partes.append('</svg>')
    return Markup(''.join(partes))


def barras_disponivel(linhas, cores):
    """Barras empilhadas por divisão (partes do disponível) e um traço vermelho no que falta para a meta."""
    if not linhas:
        return Markup('')
    rot, w, alt_l = 92, 600, 30
    h = alt_l * len(linhas) + 8
    maior = max([sum(l[k] for k in cores) for l in linhas] + [l['falta'] or 0 for l in linhas] + [1])
    escala = (w - rot - 12) / maior
    partes = [f'<svg class="graf" viewBox="0 0 {w} {h}" role="img" aria-label="Disponível por divisão">']
    for i, l in enumerate(linhas):
        y0 = i * alt_l + 6
        partes.append(f'<text class="graf-rot graf-rot-y" x="{rot - 8}" y="{y0 + 13}" text-anchor="end">{escape(l["nome"])}</text>')
        x = rot
        for k, cor in cores.items():
            v = l[k]
            if v <= 0:
                continue
            larg = v * escala
            partes.append(f'<g><title>{escape(l["nome"])} · {k}: {_n(v)} peças</title>'
                          f'<rect x="{x:.1f}" y="{y0}" width="{larg:.1f}" height="18" fill="{cor}"/></g>')
            x += larg
        if l['falta'] is not None:
            xf = rot + l['falta'] * escala
            partes.append(f'<g><title>Falta para a meta: {_n(l["falta"])}</title>'
                          f'<rect class="graf-falta" x="{xf - 1.5:.1f}" y="{y0 - 4}" width="2" height="26" rx="1"/></g>')
    partes.append('</svg>')
    return Markup(''.join(partes))


def linhas_pct(horas, series, cores, tracejada=()):
    """Linhas do acumulado em % da meta por hora. series: {nome: [valor ou None por hora]}."""
    w, h, esq, base, topo = 640, 220, 36, 196, 10
    vals = [v for s in series.values() for v in s if v is not None]
    maior = max([100, *vals]) * 1.05
    passo = (w - esq - 8) / max(1, len(horas) - 1)
    x = lambda i: esq + i * passo  # noqa: E731
    y = lambda v: base - (base - topo) * (v / maior)  # noqa: E731
    p = [f'<svg class="graf" viewBox="0 0 {w} {h}" role="img" aria-label="Acumulado em % da meta">']
    for v in (0, 50, 100):
        p.append(f'<line class="graf-eixo" x1="{esq}" y1="{y(v):.1f}" x2="{w}" y2="{y(v):.1f}" stroke-dasharray="{"" if v == 0 else "2 4"}"/>'
                 f'<text class="graf-rot" x="{esq - 6}" y="{y(v) + 4:.1f}" text-anchor="end">{v}%</text>')
    for i, hr in enumerate(horas):
        p.append(f'<text class="graf-rot" x="{x(i):.1f}" y="{h - 4}" text-anchor="middle">{hr}h</text>')
    for nome, s in series.items():
        pts = [(x(i), y(v), v, horas[i]) for i, v in enumerate(s) if v is not None]
        if not pts:
            continue
        cor = cores.get(nome, '#888')
        traco = ' stroke-dasharray="5 4"' if nome in tracejada else ''
        p.append(f'<polyline fill="none" stroke="{cor}" stroke-width="2"{traco} points="' + ' '.join(f'{a:.1f},{b:.1f}' for a, b, _, _ in pts) + '"/>')
        if nome not in tracejada:
            for a, b, v, hr in pts:
                p.append(f'<circle cx="{a:.1f}" cy="{b:.1f}" r="3" fill="{cor}"><title>{escape(nome)} · {hr}h: {v:.0f}%</title></circle>')
    p.append('</svg>')
    return Markup(''.join(p))
