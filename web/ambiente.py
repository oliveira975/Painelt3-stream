# -*- coding: utf-8 -*-
"""O que os servidores da web usam em comum, sem depender de qual é (FastAPI em web/main.py, Flask em web_flask/): menu,
turno escolhido, filtros dos templates e o que cada tela precisa."""
import os
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlparse

from painel import calculos as C
from painel import config, intervalo, servico
from painel import produtividade_app as PA
from painel.db import local
from painel.manhattan.consultas import agora_local
from painel.models_local import BaseLocal
from painel.turno import rotulo_horario

from . import dados as D
from . import paginas as P
from .icones import icone

PASTA = Path(__file__).resolve().parent
PORTA_STREAMLIT = int(os.environ.get('PAINEL_PORTA_STREAMLIT') or 8501)


def iniciar():
    """Igual ao iniciar() do app.py: tabelas locais, dados de exemplo (demo), coletor e histórico das WRPICK."""
    BaseLocal.metadata.create_all(local)
    if config.DEMO:
        from painel.demo import semear
        semear.garantir()
    if os.environ.get('PAINEL_SEM_COLETOR') != '1':
        from painel.servicos import coletor
        coletor.iniciar()   # se outro processo já coleta nesta pasta de dados, este só lê o banco local
    from painel.servicos import ciclos
    ciclos.iniciar()


# Menu: (nome, chave, ícone). As telas que já estão na web abrem nelas (PRONTAS); as outras abrem a página "em breve"
# deste painel, com um link para a mesma tela no Streamlit. A chave é o endereço da tela no Streamlit.
MENU = [
    ('Painel', [('Visão geral', 'visao', 'casa'), ('Notificações', 'notificacoes', 'sino')]),
    ('Análise', [('Ranking Top 10', 'ranking', 'trofeu'), ('Análise', 'analise', 'grafico'), ('Produtividade', 'produtividade', 'pessoas'),
                 ('Pickers por andar', 'andares', 'camadas'), ('Prioridades', 'prioridades', 'estrela')]),
    ('Ferramentas', [('Container', 'container', 'busca'), ('Multinível', 'multinivel', 'escada'), ('Endereços', 'enderecos', 'pino'),
                     ('Caixas', 'caixas', 'caixa')]),
    ('Monitoramento', [('Liberadas E-com', 'liberadas', 'lista'), ('Pick cart', 'pickcart', 'carrinho'), ('BY ORDER', 'byorder', 'recibo'),
                       ('Persona', 'persona', 'pessoa'), ('B2B Assigned', 'b2bassigned', 'prancheta')]),
    ('Putwall', [('Resource batch', 'batch', 'cesto'), ('Batchs', 'batchs', 'pastas'), ('Consolidação', 'consolidacao', 'grade'),
                 ('WRPICK Ready', 'wrready', 'check'), ('Rastreio de tote', 'rastreio', 'radar')]),
    ('Configurar', [('Meta do turno', 'meta', 'ajuste'), ('Teste', 'teste', 'pulso'),
                    ('Produtividade por transação', 'produtividade-transacao', 'pessoas')]),
]
@dataclass(frozen=True)
class Site:
    """Um menu com as suas telas: o painel inteiro ou só a Produtividade."""
    titulo: str
    menu: list
    cookie: str      # turno escolhido: cada site guarda o seu
    raiz: str = ''   # começo dos endereços

    @property
    def nomes(self):
        return {k: n for _, itens in self.menu for n, k, _ in itens}

    @property
    def inicio(self):
        return f'{self.raiz}/{self.menu[0][1][0][1]}'


PAINEL = Site('Painel T3', MENU, 'turno')
# Só a Produtividade, com o menu dela, na rota /prod
PROD = Site(PA.TITULO, [('PRODUTIVIDADE', [(nome, chave, ic) for chave, nome, _, ic, _ in PA.PICKING] + [(pg.nome, pg.chave, pg.icone) for pg in PA.PAGINAS])],
            'turno_prod', '/' + PA.ROTA)
PRONTAS = {'visao', 'batchs'} | set(P.TELAS)
URL_STREAMLIT = {'visao': 'inicio', 'batchs': 'batches'}   # chave daqui -> endereço no Streamlit, quando é diferente


def md(txt):
    """Texto com **negrito** e `código` (o resto escapado)."""
    import re
    from markupsafe import Markup, escape as esc
    t = str(esc(txt if txt is not None else ''))
    t = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', t)
    t = re.sub(r'`(.+?)`', r'<code>\1</code>', t)
    t = re.sub(r'(?<![\w*])\*([^*]+?)\*(?![\w*])', r'<i>\1</i>', t)
    return Markup(t)


def preparar(env):
    """Filtros e variáveis dos templates, no ambiente Jinja2 do servidor."""
    env.filters.update(fmt=C.fmt, pct=C.fmt_pct, hhmm=C.hhmm, duracao=C.duracao, md=md)
    env.globals.update(ANDARES=C.ANDARES, ATUALIZA_S=D.ATUALIZA_S, icone=icone, PRONTAS=PRONTAS)


def logo():
    """Logo da empresa, se alguém colocar o arquivo em web/static/ (logo.svg ou logo.png)."""
    for nome in ('logo.svg', 'logo.png'):
        if (PASTA / 'static' / nome).is_file():
            return f'/static/{nome}'
    return None


def escala(cookies, site=PAINEL):
    escolhida = cookies.get(site.cookie, 'Automático')
    return escolhida if escolhida in D.OPCOES_ESCALA else 'Automático', D.escala(escolhida)


def base(cookies, host, ativa, site=PAINEL):
    escolhida, esc = escala(cookies, site)
    ok, texto, aviso = D.coletor_info()
    return {
        'ativa': ativa, 'menu': site.menu, 'TITULO': site.titulo, 'COOKIE_TURNO': site.cookie, 'raiz': site.raiz, 'inicio': site.inicio,
        'logo': logo(), 'demo': config.DEMO,
        'streamlit': f'http://{host}:{PORTA_STREAMLIT}',
        'turnos': D.OPCOES_ESCALA, 'turno_escolhido': escolhida, 'esc': esc,
        'faixa': rotulo_horario(esc), 'agora': agora_local().strftime('%d/%m %H:%M'),
        'coletor_ok': ok, 'coletor_texto': texto, 'coletor_aviso': aviso,
        'intervalos': intervalo.OPCOES_MIN, 'intervalo': intervalo.minutos(),
    }


def pedido(multi, cookies, host, site=PAINEL):
    """multi: parâmetros do endereço, {nome: [valores]}."""
    return P.Pedido(q={k: v[-1] for k, v in multi.items()}, esc=escala(cookies, site)[1], multi=multi, host=host or '')


def contexto_tela(chave, p):
    t = P.TELAS[chave]
    r = t.fn(p) or {}
    return {'chave': chave, 'titulo': t.titulo, 'cada': r.get('cada', t.cada), 'blocos': r.get('blocos') or [],
            'filtros': r.get('filtros') or [], 'topo': r.get('topo') or [], 'usa_coletor': r.get('usa_coletor', t.coletor),
            'msg': p.get('msg')[:400], 'msg_tom': p.get('tom', 'ok')}


def filtros_batchs(q):
    return {'andar': q.get('andar', 'Todos'), 'situacao': q.get('situacao', 'Todos'), 'busca': q.get('busca', '')[:300]}


def executar(chave, nome, p, form, origem):
    """Formulário das telas: roda a ação e devolve o endereço para onde voltar, com a mensagem."""
    fn = P.ACOES.get((chave, nome))
    if not fn:
        return PAINEL.inicio
    volta = urlparse(form.get('volta') or origem or f'/{chave}')
    q = {k: v for k, v in parse_qsl(volta.query) if k not in ('msg', 'tom')}
    try:
        r = fn(p, form)
        msg, extra = (r if isinstance(r, tuple) else (r, {}))
        q.update(extra or {})
        q.update(msg=msg or 'Feito.', tom='ok')
    except servico.ErroEntrada as e:
        q.update(msg=str(e), tom='ruim')
    except Exception as e:  # noqa: BLE001
        q.update(msg=f'Erro: {e}', tom='ruim')
    caminho = volta.path if volta.path.startswith('/') and not volta.path.startswith('//') else f'/{chave}'
    return caminho + '?' + urlencode(q)
