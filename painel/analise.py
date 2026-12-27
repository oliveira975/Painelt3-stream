# -*- coding: utf-8 -*-
"""Análise do turno: projeção de fechamento, ritmo, meta ajustada e horas batidas de cada divisão. Usado pelo
Streamlit (paginas/analise.py) e pela web."""
from painel import calculos as C
from painel.turno import ESCALAS


def ao_vivo(esc, est, producao, horas, peso, divs, agora):
    """{divisão: {hd, meta, produzido, falta, ritmo, proj, proj_pct, aj, atual, base_atual, hit, fechadas, ops, slot}}."""
    janta = C.JANTA[esc]
    trabalho = [h for h in horas if h != janta]
    agora_h = f'{agora.hour:02d}'
    fechada = lambda h: C.hora_fechada(h, agora_h, horas)  # noqa: E731
    metas = {d: C.num((est.get('meta') or {}).get(d)) for d in C.DIVS}
    live = {}
    for d in divs:
        hd = {h: C.num((producao.get(d) or {}).get(h)) for h in horas}
        meta = metas[d]
        produzido = sum(hd.values())
        fechadas = [h for h in trabalho if fechada(h)]
        abertas = [h for h in trabalho if not fechada(h)]
        ritmo = sum(hd[h] for h in fechadas) / len(fechadas) if fechadas else None
        proj = None
        if ritmo is not None:
            proj = sum(hd[h] if fechada(h) or h == janta else max(hd[h], ritmo) for h in horas)
        aj = C.meta_ajustada(hd, meta, peso, agora_h)
        base = C.meta_base(meta, peso)
        atual = aj.get(abertas[0]) if abertas else None
        base_atual = base.get(abertas[0]) if abertas else None
        hit = len([h for h in fechadas if hd[h] >= aj.get(h, 0)]) if meta > 0 else None
        ops, slot = C.operadores_agora(est.get('meiaHora') or {}, d, agora)
        live[d] = dict(hd=hd, meta=meta, produzido=produzido, falta=max(meta - produzido, 0), ritmo=ritmo, proj=proj,
                       proj_pct=proj / meta * 100 if meta > 0 and proj is not None else None, aj=aj, atual=atual, base_atual=base_atual,
                       hit=hit, fechadas=len(fechadas), ops=ops, slot=slot)

    return live


def horas_trabalho(esc):
    return [h for h in ESCALAS[esc]['horas'] if h != C.JANTA[esc]]
