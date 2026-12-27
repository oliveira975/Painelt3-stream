# -*- coding: utf-8 -*-
"""HTML (texto) da tabela do Pick cart (também Multinível, BY ORDER e Persona) e do Resource batch, como no front React:
uma linha por tarefa e os totes dois por linha (slot | planned container). Cross Reference do oLPN com contorno
tracejado, ⚠ no planned container fora do padrão, slot repetido/fora do carrinho sublinhado, coletado riscado. Usado pelo Streamlit (st.html em paginas/cartoes_html.py) e pela web (bloco html)."""
from html import escape

from painel import calculos as C
from painel.pickcart import CURTO, fora_do_padrao

COR = {'🟢': 'verde', '🟡': 'amarelo', '🔴': 'vermelho'}
CLASSE_STATUS = {'Ready For Assignment': 'ready', 'Assigned': 'assigned', 'In Progress': 'progresso'}

CSS = """
<style>
.pcx-rolagem { container-type: inline-size; max-height: 72vh; overflow: auto; border: 1px solid rgba(128,128,128,.25); border-radius: 10px; }
.pcx { width: 100%; border-collapse: collapse; font-size: 13.5px; }
.pcx th { position: sticky; top: 0; z-index: 1; padding: 9px 8px; text-align: left; white-space: nowrap; font-size: 12px;
          font-weight: 600; background: var(--sup-2, #f3f5f8);
          border-bottom: 1px solid rgba(128,128,128,.25); }
@media (prefers-color-scheme: dark) { .pcx th { background: var(--sup-2, #1a2029); } }   /* web: cor do tema; Streamlit: a do config.toml */
.pcx td { padding: 9px 8px; vertical-align: middle; border-bottom: 1px solid rgba(128,128,128,.16); }
.pcx tr:hover td { background: rgba(128,128,128,.06); }
.pcx tr.errado td { background: rgba(212,5,17,.06); }
.pcx .mono { font-family: 'JetBrains Mono', 'Cascadia Mono', Consolas, monospace; }
.pcx .forte { font-weight: 700; }
.pcx .sub { display: block; font-size: 11.5px; opacity: .6; }
.pcx .pcx-andar { font-weight: 700; white-space: nowrap; }
.pcx .aviso-andar { display: block; font-size: 11px; font-weight: 700; color: #e5484d; }
.pcx .hint { opacity: .45; }
.pcx .st { display: inline-block; padding: 2px 8px; border-radius: 5px; font-size: 12.5px; font-weight: 700; white-space: nowrap; }
.pcx .st.ready { color: #4c8fe0; background: rgba(76,143,224,.14); }
.pcx .st.assigned { color: #d29a00; background: rgba(242,194,0,.16); }
.pcx .st.progresso { color: #2fa45a; background: rgba(47,164,90,.14); }
.pcx .cart { display: inline-block; padding: 1px 8px; border-radius: 6px; font-weight: 800; color: #fff; background: #e5484d; white-space: nowrap; }
.pcx .chip { display: inline-block; margin: 1px 4px 1px 0; padding: 1px 7px; border-radius: 5px; font-size: 12px; font-weight: 700;
             border: 1px solid rgba(128,128,128,.35); }
/* totes: dois pares por linha (slot | tote | …), cada par nunca quebra; em tela estreita, um por linha */
.pcx .pcx-totes { display: grid; grid-template-columns: repeat(2, max-content); gap: 4px 18px; }
.pcx .par { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; }
.pcx .slot { min-width: 18px; text-align: right; font-weight: 700; opacity: .65; }
.pcx .slot.extra { opacity: 1; color: #e0b400; text-decoration: underline dotted; cursor: help; }
.pcx .pcx-tote { display: inline-block; padding: 1px 6px; border-radius: 5px; font-weight: 700; color: #1a1a1a; background: #f2c200; }
.pcx .pcx-tote.estranho { color: #e5484d; background: rgba(229,72,77,.12); outline: 2px solid #e5484d; outline-offset: -2px; }
.pcx .pcx-tote.xref { color: inherit; background: transparent; outline: 1.5px dashed #e0b400; outline-offset: -1.5px; cursor: help; }
.pcx .pcx-tote.coletado { text-decoration: line-through; opacity: .5; }
.pcx .pcx-tote.achado { box-shadow: 0 0 0 3px rgba(76,143,224,.6); }
.pcx .coleta { font-size: 11.5px; font-weight: 700; opacity: .65; }
.pcx .coleta.feito { color: #2fa45a; opacity: 1; }
.pcx .coleta.outro { color: #e0b400; opacity: 1; }
.pcx .hora { display: inline-block; padding: 1px 7px; border-radius: 6px; font-weight: 700; font-size: 12.5px; white-space: nowrap; }
.pcx .hora.verde { color: #2fa45a; background: rgba(47,164,90,.14); }
.pcx .hora.amarelo { color: #c99700; background: rgba(242,194,0,.2); }
.pcx .hora.vermelho { color: #e5484d; background: rgba(229,72,77,.14); }
.pcx .batches { display: grid; grid-template-columns: max-content max-content; gap: 3px 8px; align-items: center; }
.pcx .nova { display: inline-block; margin-left: 6px; padding: 0 6px; border-radius: 5px; font-size: 11px; font-weight: 700;
             color: #4c8fe0; background: rgba(76,143,224,.14); }
/* tabela estreita (janela pequena ou menu aberto): um tote por linha */
@container (max-width: 980px) { .pcx .pcx-totes { grid-template-columns: max-content; } }
</style>
"""


def _e(v):
    return escape(str(v if v is not None else ''))


def _hint(txt='—'):
    return f'<span class="hint">{_e(txt)}</span>'


def _status(s):
    return f'<span class="st {CLASSE_STATUS.get(s, "")}">{_e(CURTO.get(s, s) or "—")}</span>'


def _cart(c):
    return f'<span class="cart">{_e(c)}</span>' if c else _hint()


def _hora(info, texto=None, titulo=''):
    """Badge de tempo com a cor da idade (info = C.tempo_desde)."""
    if not info:
        return _hint()
    return f'<span class="hora {COR.get(info["cor"], "")}" title="{_e(titulo)}">{_e(texto or info["texto"])}</span>'


def _slot(slot, manh):
    if manh:
        return f'<span class="slot mono extra" title="No banco: slot {_e(manh)} (repetido ou fora do carrinho)">{_e(slot)}</span>'
    return f'<span class="slot mono">{_e(slot)}</span>'


def _tote(c, busca=(), coletado=False):
    """c = {'tote': planned container, 'olpn': oLPN (se o tote é o Cross Reference dele)}."""
    tote, olpn = c.get('tote'), c.get('olpn')
    estranho = fora_do_padrao(c)
    xref = bool(olpn and olpn != tote)
    classes = ' '.join(x for x, sim in (('xref', xref), ('estranho', estranho), ('coletado', coletado),
                                       ('achado', busca and (C.bate(tote, busca) or C.bate(olpn, busca)))) if sim)
    titulo = ' · '.join(x for x in (f'⚠ {estranho}' if estranho else '', f'Cross Reference do oLPN {olpn}' if xref else '',
                                    'já coletado' if coletado else '') if x)
    return f'<span class="pcx-tote mono {classes}" title="{_e(titulo)}">{"⚠ " if estranho else ""}{_e(tote)}</span>'


def _mostra(corpo, cabecalho):
    return (CSS + '<div class="pcx-rolagem"><table class="pcx"><thead><tr>' + ''.join(f'<th>{_e(h)}</th>' for h in cabecalho)
            + '</tr></thead><tbody>' + ''.join(corpo) + '</tbody></table></div>')


def pick_cart(tarefas, slots_de, com_coleta=False, com_aviso=False, busca=()):
    """tarefas: lista do pick_cart; slots_de(t) -> [(slot, tote, manh)]."""
    corpo = []
    for t in tarefas:
        aviso = C.aviso_byorder(t) if com_aviso else None
        tt = C.tempo_desde((t.get('tempo') or {}).get('desde'))
        pares = []
        for s, c, manh in slots_de(t):
            col = ''
            if com_coleta:
                col = (f'<span class="coleta feito">✓</span>' if c.get('coletado')
                       else f'<span class="coleta">{_e("/".join(c.get("andares") or []) or "—")}</span>')
            pares.append(f'<span class="par">{_slot(s, manh)}{_tote(c, busca, c.get("coletado"))}{col}</span>')
        sub = ' · '.join(x for x in (t.get('transacao'), t.get('origem')) if x)
        corpo.append(
            f'<tr class="{"errado" if aviso else ""}">'
            f'<td class="pcx-andar">{_e(t.get("andar") or "—")}'
            + (f'<span class="aviso-andar" title="Montado no {_e(aviso["montado"])}, mas tem coleta no {_e(aviso["comeca"])}">⚠ começar no {_e(aviso["comeca"])}</span>' if aviso else '')
            + f'</td><td><span class="mono forte">{_e(t.get("tarefa"))}</span>' + (f'<span class="sub">{_e(sub)}</span>' if sub else '') + '</td>'
            f'<td>{_status(t.get("status"))}</td><td>{_e(t.get("usuario") or "—")}</td><td>{_e(t.get("montou") or "—")}</td>'
            f'<td>{_cart(t.get("carrinho"))}</td>'
            f'<td>{"".join(f"<span class=chip>{_e(a)}</span>" for a in t.get("andares") or []) or _hint()}</td>'
            f'<td>{("<div class=pcx-totes>" + "".join(pares) + "</div>") if pares else _hint("sem tote")}</td>'
            f'<td>{_hora(tt, titulo="PICK: desde a última atualização; as outras: desde a criação da oLPN mais velha")}</td></tr>')
    return _mostra(corpo, ['Andar', 'Tarefa', 'Status', 'Current user', 'Montou', 'Pick cart', 'Andares',
                    'Slot · planned container' + (' · coleta' if com_coleta else ''), 'Tempo'])


def resource_batch(linhas, busca=()):
    """linhas: dicts com andar, t (tarefa), batches [(id, desde)], novas [(id, hhmm)], totes [(slot, c, manh, desde, cc, outros)]."""
    corpo = []
    for x in linhas:
        t = x['t']
        bts = ''.join(f'<span class="mono">{_e(b)}</span>{_hora(C.tempo_desde(d), C.hhmm(d), "batch criado " + C.dia_hora(C.ler_utc(d)))}'
                      for b, d in x['batches'])
        pares = []
        for s, c, manh, desde, cc, outros in x['totes']:
            col = cc.get('coletado')
            info = C.tempo_desde(desde)
            coleta = ('<span class="coleta feito">terminado</span>' if col else
                      f'<span class="coleta outro" title="Ainda coleta em outro andar">+{_e("/".join(outros))}</span>' if outros else '')
            pares.append(f'<span class="par">{_slot(s, manh)}{_tote({"tote": c, "olpn": cc.get("olpn")}, busca, col)}'
                         f'{_hora(info, C.hhmm(desde), "batch do tote criado") if info else ""}{coleta}</span>')
        corpo.append(
            f'<tr><td class="pcx-andar">{_e(x["andar"] or "—")}</td>'
            f'<td><span class="mono forte">{_e(t.get("tarefa"))}</span>'
            + ''.join(f'<span class="nova" title="Liberada no batch depois de o carrinho começar">nova {_e(b)} {_e(h)}</span>' for b, h in x['novas'])
            + f'</td><td>{_status(t.get("status"))}</td><td>{_e(t.get("usuario") or "—")}</td><td>{_cart(t.get("carrinho"))}</td>'
            f'<td>{("<div class=batches>" + bts + "</div>") if bts else _hint()}</td>'
            f'<td>{("<div class=pcx-totes>" + "".join(pares) + "</div>") if pares else _hint("sem tote")}</td></tr>')
    return _mostra(corpo, ['Andar', 'Tarefa', 'Status', 'Current user', 'Pick cart', 'Batches', 'Slot · tote · batch criado'])
