# -*- coding: utf-8 -*-
"""Confere se o banco tem o que a visão de efetividade do colaborador precisa: o ponto do Labor (lmc_employee_day),
os eventos com tempo-padrão (lmc_event_summary_header) e as bipagens (tsk_activity_tracking). Só leitura."""
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pandas as pd
import streamlit as st
from sqlalchemy import text

from painel import config, db

from . import comum

LIMITE = '/*+ MAX_EXECUTION_TIME(60000) */'   # nenhuma consulta desta tela passa de 1 min

PONTO = f"""
SELECT {LIMITE}
       COUNT(*) AS registros, COUNT(DISTINCT USER_ID) AS pessoas,
       SUM(CLOCK_IN_DATETIME IS NOT NULL) AS com_entrada, SUM(CLOCK_OUT_DATETIME IS NOT NULL) AS com_saida,
       SUM(ACTUAL_WORK_TIME > 0) AS com_tempo_trabalhado, SUM(ACCUMULATED_BREAK_TIME > 0) AS com_pausa,
       SUM(IS_TARDY = 1) AS atrasados, SUM(SHIFT_ID IS NOT NULL AND SHIFT_ID <> '') AS com_turno,
       MIN(CLOCK_IN_DATETIME) AS primeira_entrada, MAX(CLOCK_IN_DATETIME) AS ultima_entrada,
       AVG(ACTUAL_WORK_TIME) AS media_tempo_trabalhado, AVG(ACCUMULATED_BREAK_TIME) AS media_pausa,
       AVG(TIMESTAMPDIFF(MINUTE, CLOCK_IN_DATETIME, CLOCK_OUT_DATETIME)) AS media_min_entrada_saida
FROM default_lmcore.lmc_employee_day
WHERE ORG_ID = :org AND CLOCK_IN_DATETIME >= :desde"""

PONTO_AMOSTRA = f"""
SELECT {LIMITE}
       USER_ID, CLOCK_IN_DATETIME, CLOCK_OUT_DATETIME,
       TIMESTAMPDIFF(MINUTE, CLOCK_IN_DATETIME, CLOCK_OUT_DATETIME) AS min_entrada_saida,
       ACTUAL_WORK_TIME, ACCUMULATED_BREAK_TIME, IS_TARDY, SHIFT_ID, LAST_KNOWN_ZONE, LAST_EVENT_DATETIME
FROM default_lmcore.lmc_employee_day
WHERE ORG_ID = :org AND CLOCK_IN_DATETIME >= :desde
ORDER BY CLOCK_IN_DATETIME DESC
LIMIT 15"""

EVENTOS = f"""
SELECT {LIMITE}
       COUNT(*) AS registros, COUNT(DISTINCT USER_ID) AS pessoas,
       SUM(END_DATETIME IS NOT NULL) AS com_fim, SUM(STANDARD_ALLOWABLE_MINUTES > 0) AS com_tempo_padrao,
       SUM(PERFORMANCE_ALLOWABLE_MINUTES > 0) AS com_minutos_performance, SUM(TASK_ID IS NOT NULL AND TASK_ID <> '') AS com_tarefa,
       MIN(START_DATETIME) AS primeiro, MAX(START_DATETIME) AS ultimo
FROM default_lmcore.lmc_event_summary_header
WHERE ORG_ID = :org AND START_DATETIME >= :desde"""

EVENTOS_TIPO = f"""
SELECT {LIMITE}
       EVENT_TYPE_ID AS tipo_evento, LABOR_TYPE_ID AS tipo_labor, COUNT(*) AS eventos, COUNT(DISTINCT USER_ID) AS pessoas,
       ROUND(SUM(TIMESTAMPDIFF(SECOND, START_DATETIME, END_DATETIME)) / 60) AS minutos_reais,
       ROUND(SUM(STANDARD_ALLOWABLE_MINUTES)) AS minutos_padrao, ROUND(SUM(QUANTITY)) AS quantidade
FROM default_lmcore.lmc_event_summary_header
WHERE ORG_ID = :org AND START_DATETIME >= :desde
GROUP BY EVENT_TYPE_ID, LABOR_TYPE_ID
ORDER BY eventos DESC
LIMIT 30"""

ATIV_LABOR = f"""
SELECT {LIMITE}
       COUNT(*) AS registros, COUNT(DISTINCT USER_ID) AS pessoas, MIN(EVENT_TIME) AS primeiro, MAX(EVENT_TIME) AS ultimo
FROM default_lmcore.lmc_employee_activity_tracking
WHERE ORG_ID = :org AND EVENT_TIME >= :desde"""

BIPAGENS = f"""
SELECT {LIMITE}
       TRANSACTION_TYPE_ID AS tipo_transacao, COUNT(*) AS registros, COUNT(DISTINCT USER_ID) AS pessoas,
       ROUND(SUM(QUANTITY)) AS quantidade, MIN(ACTIVITY_DATE_TIME) AS primeiro, MAX(ACTIVITY_DATE_TIME) AS ultimo
FROM default_task.tsk_activity_tracking
WHERE ORG_ID = :org AND ACTIVITY_DATE_TIME >= :desde
GROUP BY TRANSACTION_TYPE_ID
ORDER BY registros DESC
LIMIT 30"""

USUARIOS_PONTO = f"""SELECT {LIMITE} DISTINCT USER_ID FROM default_lmcore.lmc_employee_day
WHERE ORG_ID = :org AND CLOCK_IN_DATETIME >= :desde"""
USUARIOS_BIPAGEM = f"""SELECT {LIMITE} DISTINCT USER_ID FROM default_task.tsk_activity_tracking
WHERE ORG_ID = :org AND ACTIVITY_DATE_TIME >= :desde AND QUANTITY > 0"""


def _valor(v):
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.strftime('%d/%m %H:%M')   # UTC, como está no banco
    return v


def consultar(sql, desde):
    with db.manhattan.connect() as con:
        res = con.execute(text(sql), {'org': config.ORG, 'desde': desde})
        return [{k: _valor(v) for k, v in r._mapping.items()} for r in res]


def rodar(dias):
    desde = (datetime.now(timezone.utc) - timedelta(days=dias)).replace(tzinfo=None, microsecond=0)
    etapas = [('ponto', 'Ponto do Labor (lmc_employee_day)', PONTO), ('ponto_amostra', 'Ponto: últimos 15 registros', PONTO_AMOSTRA),
              ('eventos', 'Eventos do Labor (lmc_event_summary_header)', EVENTOS), ('eventos_tipo', 'Eventos por tipo', EVENTOS_TIPO),
              ('ativ_labor', 'Atividades do Labor (lmc_employee_activity_tracking)', ATIV_LABOR),
              ('bipagens', 'Bipagens (tsk_activity_tracking)', BIPAGENS),
              ('u_ponto', 'Usuários no ponto', USUARIOS_PONTO), ('u_bip', 'Usuários com bipagem', USUARIOS_BIPAGEM)]
    out, tempos = {}, []
    barra = st.progress(0.0)
    for i, (k, nome, sql) in enumerate(etapas):
        t0 = time.time()
        try:
            out[k] = consultar(sql, desde)
            tempos.append({'Consulta': nome, 'Linhas': len(out[k]), 'Segundos': round(time.time() - t0, 1), 'Erro': ''})
        except Exception as e:  # noqa: BLE001  (tabela sem permissão, inexistente ou lenta: as outras seguem)
            out[k] = None
            tempos.append({'Consulta': nome, 'Linhas': None, 'Segundos': round(time.time() - t0, 1), 'Erro': str(e).split('\n')[0][:200]})
        barra.progress((i + 1) / len(etapas))
    barra.empty()
    return {'dias': dias, 'em': datetime.now().strftime('%d/%m %H:%M'), 'dados': out, 'tempos': tempos}


def _n(x):
    return int(x or 0)


def diagnostico(d):
    """Uma linha por pergunta: dá para fazer esta parte da visão?"""
    p = (d.get('ponto') or [{}])[0] if d.get('ponto') else None
    e = (d.get('eventos') or [{}])[0] if d.get('eventos') else None
    linhas = []
    if p is None:
        linhas.append(('❌', 'Ponto (entrada e saída)', 'A consulta falhou; veja o erro na tabela de consultas.'))
    elif _n(p['registros']) == 0:
        linhas.append(('⚠️', 'Ponto (entrada e saída)', 'Vazio: o site não usa o ponto do Manhattan. O tempo presente sai da 1ª e da última bipagem.'))
    else:
        saida = _n(p['com_saida']) / _n(p['registros'])
        linhas.append(('✅' if saida > .5 else '⚠️', 'Ponto (entrada e saída)',
                       f"{_n(p['pessoas'])} pessoas, {_n(p['registros'])} registros; {saida:.0%} com saída."))
        trab = _n(p['com_tempo_trabalhado']) / _n(p['registros'])
        linhas.append(('✅' if trab > .5 else '⚠️', 'Tempo trabalhado e pausas',
                       f"{trab:.0%} com tempo trabalhado, {_n(p['com_pausa']) / _n(p['registros']):.0%} com pausa. "
                       f"Média: {p['media_tempo_trabalhado'] or 0:.1f} (unidade a confirmar) × {p['media_min_entrada_saida'] or 0:.0f} min entre entrada e saída."))
    if e is None:
        linhas.append(('❌', 'Tempo-padrão (performance %)', 'A consulta falhou; veja o erro na tabela de consultas.'))
    elif _n(e['registros']) == 0:
        linhas.append(('⚠️', 'Tempo-padrão (performance %)', 'Sem eventos do Labor: performance contra o padrão não dá para fazer.'))
    else:
        pad = _n(e['com_tempo_padrao']) / _n(e['registros'])
        linhas.append(('✅' if pad > .5 else '⚠️', 'Tempo-padrão (performance %)',
                       f"{_n(e['registros'])} eventos de {_n(e['pessoas'])} pessoas; {pad:.0%} com tempo-padrão."))
    up, ub = d.get('u_ponto'), d.get('u_bip')
    if up and ub:
        a, b = {r['USER_ID'] for r in up}, {r['USER_ID'] for r in ub}
        comum_ = len(a & b)
        linhas.append(('✅' if b and comum_ / len(b) > .7 else '⚠️', 'Mesmo usuário no ponto e na bipagem',
                       f'{comum_} de {len(b)} usuários que biparam estão no ponto.'))
    elif ub:
        linhas.append(('ℹ️', 'Bipagens', f'{len(ub)} usuários biparam no período; é a base do tempo ativo e da produtividade.'))
    return pd.DataFrame(linhas, columns=['', 'Parte da visão', 'Resultado'])


def pagina():
    comum.titulo('Conferir efetividade',
                 'Confere se o banco tem o que a visão de efetividade do colaborador precisa: ponto, tempo-padrão e bipagens. '
                 'Só leitura; cada consulta tem limite de 1 minuto.')
    if config.DEMO:
        st.info('No modo demo não há as tabelas do Labor. Rode esta tela com o banco do Manhattan.')
        return
    c1, c2 = st.columns([1, 3], vertical_alignment='bottom')
    dias = c1.number_input('Últimos (dias)', 1, 7, value=1, help='Comece com 1 dia: a tabela de bipagens é grande.')
    if c2.button('Verificar', type='primary'):
        st.session_state['efet_res'] = rodar(int(dias))
    r = st.session_state.get('efet_res')
    if not r:
        st.caption('Clique em **Verificar**. Nada é gravado no banco.')
        return
    d = r['dados']
    st.caption(f"Verificado às {r['em']} · últimos {r['dias']} dia(s) · ORG {config.ORG} · horários em UTC, como no banco")

    st.markdown('#### Resultado')
    comum.tabela(diagnostico(d))
    st.markdown('#### Consultas')
    comum.tabela(r['tempos'])
    for k, titulo in [('ponto', 'Ponto (resumo)'), ('ponto_amostra', 'Ponto: últimos registros'), ('eventos', 'Eventos do Labor (resumo)'),
                      ('eventos_tipo', 'Eventos do Labor por tipo'), ('ativ_labor', 'Atividades do Labor'), ('bipagens', 'Bipagens por tipo de transação')]:
        if d.get(k):
            st.markdown(f'#### {titulo}')
            comum.tabela(d[k])
    st.caption('Mande uma captura desta tela (ou o CSV abaixo) para definir a visão de efetividade com o que existe no banco.')
    todas = pd.concat([pd.DataFrame(d[k]).assign(consulta=k) for k in d if d.get(k) and k not in ('u_ponto', 'u_bip')], ignore_index=True) \
        if any(d.get(k) for k in d) else None
    if todas is not None:
        comum.baixar_csv(todas, 'conferir_efetividade')
