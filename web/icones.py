# -*- coding: utf-8 -*-
"""Ícones de linha do painel (SVG 24×24, traço na cor do texto). Desenhados aqui, sem biblioteca."""
from markupsafe import Markup

_C = lambda x, y, r: f'<circle cx="{x}" cy="{y}" r="{r}"/>'  # noqa: E731
_P = lambda d: f'<path d="{d}"/>'  # noqa: E731
_R = lambda x, y, w, h, r=1.5: f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}"/>'  # noqa: E731

ICONES = {
    'casa': _P('M4 10.5 12 4l8 6.5V19a1 1 0 0 1-1 1h-4.5v-5.5h-5V20H5a1 1 0 0 1-1-1z'),
    'sino': _P('M6.5 16.5V11a5.5 5.5 0 0 1 11 0v5.5l1.5 1.5H5z') + _P('M10 20.5a2 2 0 0 0 4 0'),
    'trofeu': _P('M8 4h8v5.5a4 4 0 0 1-8 0z') + _P('M8 6H5.5a2.5 2.5 0 0 0 2.6 3.8M16 6h2.5a2.5 2.5 0 0 1-2.6 3.8M12 13.5V17M8.5 20h7M10 17h4'),
    'grafico': _P('M4 4v16h16M8 16v-4M12 16V8M16 16v-6'),
    'pessoas': _C(9, 8, 3) + _P('M3.5 19.5a5.5 5.5 0 0 1 11 0M15.5 5.2a3 3 0 0 1 0 5.6M17 14a5 5 0 0 1 3.5 5.5'),
    'camadas': _P('M12 4 20.5 8.5 12 13 3.5 8.5z') + _P('M3.5 12.5 12 17l8.5-4.5M3.5 16.5 12 21l8.5-4.5'),
    'estrela': _P('m12 3.8 2.5 5.2 5.6.8-4.1 3.9 1 5.6-5-2.7-5 2.7 1-5.6-4.1-3.9 5.6-.8z'),
    'busca': _C(11, 11, 6) + _P('m20 20-4.6-4.6'),
    'escada': _P('M4 20h4.5v-4.5H13V11h4.5V6.5H20'),
    'pino': _P('M12 21s-6.5-5.6-6.5-11a6.5 6.5 0 0 1 13 0c0 5.4-6.5 11-6.5 11z') + _C(12, 10, 2.2),
    'caixa': _P('M3.5 7.5 12 3.5l8.5 4v9L12 20.5l-8.5-4z') + _P('M3.5 7.5 12 11.5l8.5-4M12 11.5v9'),
    'carrinho': _P('M3 4.5h2.2l2.3 10.5h10l2-7.5H6.3') + _C(9, 19, 1.4) + _C(16.5, 19, 1.4),
    'recibo': _P('M6 3.5h12v17l-3-2-3 2-3-2-3 2z') + _P('M9 8.5h6M9 12.5h6'),
    'pessoa': _C(12, 8, 3.8) + _P('M4.5 20.5a7.5 7.5 0 0 1 15 0'),
    'prancheta': _R(5.5, 4.5, 13, 16, 2) + _P('M9 4.5V3.5h6v1M9 11h6M9 15h4'),
    'cesto': _P('M4 9.5h16l-1.6 10H5.6z') + _P('m8 9.5 4-6 4 6M9.5 13.5v3M14.5 13.5v3'),
    'pastas': _P('M3.5 7a1.5 1.5 0 0 1 1.5-1.5h4l2 2h8a1.5 1.5 0 0 1 1.5 1.5v8.5a1.5 1.5 0 0 1-1.5 1.5H5A1.5 1.5 0 0 1 3.5 17.5z'),
    'grade': _R(4, 4, 7, 7) + _R(13, 4, 7, 7) + _R(4, 13, 7, 7) + _R(13, 13, 7, 7),
    'check': _C(12, 12, 8.5) + _P('m8.5 12.2 2.4 2.4 4.6-5'),
    'radar': _C(12, 12, 8.5) + _C(12, 12, 4.5) + _P('m12 12 5.5-5.5'),
    'ajuste': _P('M4 7h9M17 7h3M4 17h3M11 17h9M4 12h5M13 12h7') + _C(15, 7, 2) + _C(9, 17, 2) + _C(11, 12, 2),
    'pulso': _P('M3 12h4l2.5-6.5 5 13 2.5-6.5h4'),
    'externo': _P('M14 4.5h5.5V10M19.5 4.5 11 13M17.5 14v4.5a1 1 0 0 1-1 1h-11a1 1 0 0 1-1-1v-11a1 1 0 0 1 1-1H10'),
    'atualizar': _P('M19.5 11.5A7.5 7.5 0 1 1 17.3 6.3M19.5 4v5h-5'),
    'lua': _P('M19.5 14.5A7.5 7.5 0 0 1 9.5 4.5a7.5 7.5 0 1 0 10 10z'),
    'menu': _P('M4 7h16M4 12h16M4 17h16'),
    'recolher': _P('M11 7l-5 5 5 5M18 7l-5 5 5 5'),
    'info': _C(12, 12, 8.5) + _P('M12 11v5M12 8h.01'),
    'relogio': _C(12, 12, 8.5) + _P('M12 7.5V12l3 2'),
}


def icone(nome, tam=18, classe='ic'):
    corpo = ICONES.get(nome) or ICONES['grade']
    return Markup(f'<svg class="{classe}" width="{tam}" height="{tam}" viewBox="0 0 24 24" fill="none" stroke="currentColor" '
                  f'stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">{corpo}</svg>')
