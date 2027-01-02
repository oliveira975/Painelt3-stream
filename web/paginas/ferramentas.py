# -*- coding: utf-8 -*-
"""Ferramentas e Configurar: Container, Endereços, Caixas, Meta do turno, Teste e Produtividade por transação."""
from painel import calculos as C
from painel import config, servico
from painel import efetividade as EF
from painel import enderecos as EN
from painel import produtividade as PD
from painel import produtividade_html as PH
from painel import produtividade_transacao as PT
from painel.manhattan.consultas import agora_local
from painel.manhattan.ranking import horas_entre
from painel.turno import ESCALAS, rotulo_horario, turno_da_meta

from .. import blocos as B
from .. import dados as D
from . import acao, tela
from .analise import MOSTRAR, linhas_cores

# ------------------------------------------------------------------ Container

MAX_CONT = 20


@tela('container', 'Buscar container', cada=0, coletor=False)
def t_container(p):
    txt = p.get('c')[:600]
    status = B.escolha(p.q, 'status', ['Ready For Assignment', 'Todos'], 'Ready For Assignment')
    form = B.form([B.campo('search', 'c', 'Planned container / tote (vários: espaço ou vírgula)', txt, placeholder='T00006767, T00006768'),
                   B.campo('select', 'status', 'Status', status, ['Ready For Assignment', 'Todos'])])
    blocos = [B.secao('', form, sub='Consulta na hora no banco.')]
    lista = C.termos(txt)
    if not txt:
        return {'blocos': blocos}
    if not lista:
        return {'blocos': blocos + [B.aviso('Digite pelo menos um container.', 'aviso')]}
    if len(lista) > MAX_CONT:
        blocos.append(B.aviso(f'Busquei só os {MAX_CONT} primeiros (de {len(lista)}).', 'aviso'))
    for c in lista[:MAX_CONT]:
        try:
            d = servico.buscar_container(c, todos=status == 'Todos')
        except servico.ErroEntrada as e:
            blocos.append(B.secao(c, B.aviso(str(e), 'ruim')))
            continue
        except Exception as e:  # noqa: BLE001
            blocos.append(B.secao(c, B.aviso(f'Erro ao consultar o banco: {e}', 'ruim')))
            continue
        nome = d.get('container', c)
        sec = []
        if not d.get('tem_tarefa_pendente'):
            sec.append(B.aviso(f'Nenhuma tarefa com esse status no container **{nome}**.', 'ok'))
        else:
            sec.append(B.aviso(f'{len(d["tarefas"])} tarefa(s) no container **{nome}**', 'aviso'))
            for t in d['tarefas']:
                sec += [B.titulo(f'`{t["tarefa"]}`', f'{t.get("status")} · andar {t.get("andar")} · origem {t.get("origem") or "—"}'),
                        B.tabela([{'Item': i.get('item'), 'Qtd': i.get('quantidade'), 'Origem': i.get('origem') or '—', 'Pedido': i.get('pedido') or '—'}
                                  for i in t.get('itens') or []], compacta=True)]
        if d.get('itens_sem_tarefa'):
            sec.append(B.tabela([{'Tipo': i.get('tipo'), 'Status': i.get('status'), 'Item': i.get('item'), 'Qtd': i.get('quantidade'), 'Pedido': i.get('pedido') or '—'}
                                 for i in d['itens_sem_tarefa']], titulo=f'**{len(d["itens_sem_tarefa"])} item(ns) em aberto sem tarefa** (ainda não viraram tarefa)',
                                compacta=True))
        blocos.append(B.secao(nome, *sec, hora=f'banco às {agora_local().strftime("%H:%M:%S")}'))
    return {'blocos': blocos}


# ------------------------------------------------------------------ Endereços


@tela('enderecos', 'Endereços', cada=0, coletor=False)
def t_enderecos(p):
    andar = B.escolha(p.q, 'andar', ['Sem andar'] + C.ANDARES, 'Sem andar')
    campo = p.get('e')[:600]
    andar_v = '' if andar == 'Sem andar' else andar
    form = B.form([B.campo('radio', 'andar', 'Andar', andar, ['Sem andar'] + C.ANDARES),
                   B.campo('search', 'e', 'Endereços separados por espaço ou vírgula (até 20)', campo, placeholder='101-01-A-1 102-01-B-2')])
    blocos = [B.secao('', form)]
    lista = EN.previa(campo, andar_v)
    pk = servico.pickers()
    novo = B.form([B.campo('text', 'nome', 'Nome completo'), B.campo('text', 'login', 'Login (opcional)')],
                  acao='/acoes/enderecos/picker', metodo='post', botoes=[('', 'Cadastrar picker', False)])
    registros = B.detalhes('Ocorrências registradas', B.tabela([{**r, 'criado_em': C.dia_hora(C.ler_data(r['criado_em']))} for r in servico.registros_posicao()],
                                                              csv='ocorrencias_posicao', compacta=True),
                           B.titulo('Cadastrar picker que não está na lista'), novo, id='registros')
    if not lista:
        return {'blocos': blocos + [registros]}
    blocos.append(B.nota('Vai buscar: ' + ', '.join(lista)))
    try:
        resp = servico.buscar_enderecos(' '.join(lista), andar_v)
    except servico.ErroEntrada as e:
        return {'blocos': blocos + [B.aviso(str(e), 'ruim'), registros]}
    except Exception as e:  # noqa: BLE001
        return {'blocos': blocos + [B.aviso(f'Erro ao consultar o banco: {e}', 'ruim'), registros]}
    lido = agora_local().strftime('%d/%m/%Y %H:%M')
    locais = resp.get('locais') or []
    achou = {str(l.get('DisplayLocation') or '').strip().upper() for l in locais}
    nao = [b for b in resp.get('busca') or [] if str(b).upper() not in achou]
    if not locais:
        return {'blocos': blocos + [B.aviso('Nada encontrado.' + (' Escolha o andar ou digite o endereço completo (ex.: M3-101-01-A-1).'
                                                                  if resp.get('faltou_andar') else ''), 'aviso'), registros]}
    if nao:
        blocos.append(B.nota('Não encontrado: ' + ', '.join(nao)))
    ops_pk = [('', 'Escolha o picker')] + [(x['name'], f'{x["name"]} ({x["login"]})' if x.get('login') else x['name']) for x in pk]
    for loc in locais:
        nome = loc.get('DisplayLocation')
        est = EN.estoque(loc)
        at = loc.get('Atividades') or {}
        sec = [B.nota(f'{EN.txt(loc.get("LocationTypeId"))} · {len(loc.get("Items") or [])} item(ns) · {C.fmt(sum(C.num(e["Count"]) for e in est))} peças'),
               B.tabela(est, vazio='Endereço vazio.', compacta=True),
               B.titulo('Atividades desde o último reab' if at.get('reab') else 'Últimas atividades', 'Activity Tracking, 30 dias')]
        if at.get('erro'):
            sec.append(B.aviso(f'Não consegui ler o Activity Tracking: {at["erro"]}', 'ruim'))
        elif not at.get('lista'):
            sec.append(B.nota('Nenhuma atividade nesse endereço nos últimos 30 dias.'))
        else:
            if not at.get('reab'):
                sec.append(B.nota('Nenhum reab (entrada no endereço) nos últimos 30 dias: estas são só as mais recentes.'))
            sec.append(B.tabela(EN.atividades(loc), compacta=True))
            if at.get('cortado'):
                sec.append(B.nota('Mostrando as 200 mais recentes.'))
        sec.append(B.detalhes('Registrar ocorrência de posição', B.form([
            B.campo('hidden', 'endereco', valor=nome), B.campo('hidden', 'volta', valor=f'/enderecos?andar={andar}&e={campo}'),
            B.campo('select', 'picker', 'Picker', '', ops_pk),
            B.campo('checks', 'obs', 'Observação', [], servico.OBS),
            B.campo('text', 'outros', 'Descreva (Outros)'),
            B.campo('file', 'foto', 'Print / foto da posição', aceita='image/png,image/jpeg,image/webp')],
            acao='/acoes/enderecos/ocorrencia', metodo='post', botoes=[('', 'Salvar ocorrência', True)], linha=False, arquivo=True), id='oc-' + str(nome)))
        blocos.append(B.secao(f'`{nome}`', *sec, hora=f'banco · {lido}'))
    return {'blocos': blocos + [registros]}


@acao('enderecos', 'ocorrencia')
def a_ocorrencia(p, form):
    foto = form.get('foto')
    dados, ext = None, 'png'
    if foto is not None and getattr(foto, 'filename', ''):
        dados = (foto.file if hasattr(foto, 'file') else foto.stream).read()   # FastAPI ou Flask
        ext = foto.filename.rsplit('.', 1)[-1].lower().replace('jpeg', 'jpg')
        if len(dados) > 8 * 1024 * 1024:
            raise servico.ErroEntrada('A foto passa de 8 MB.')
    servico.registrar_posicao(form.get('picker') or None, form.get('endereco'), form.getlist('obs'), form.get('outros') or '', dados or None, ext)
    return 'Ocorrência registrada.'


@acao('enderecos', 'picker')
def a_picker(p, form):
    servico.novo_picker(form.get('nome') or '', form.get('login') or '')
    return 'Picker cadastrado. Escolha na lista da ocorrência.'


# ------------------------------------------------------------------ Caixas


@tela('caixas', 'Caixas', cada=0)
def t_caixas(p):
    cs = D.foto('container_size')
    tamanhos = list((cs or {}).get('tamanhos') or C.CAIXAS_CARRINHO)
    est = servico.estoque()
    nomes = [e['nome'] for e in est]
    ps = B.escolha(p.q, 'ps', ['(novo)'] + nomes, nomes[0] if nomes else '(novo)')
    meu = next((e for e in est if e['nome'] == ps), None)
    topo = [B.nota('Escolha o andar que você está cuidando e coloque quantas caixas de cada tamanho tem lá. Se alguma ficar abaixo de 50% do que o '
                   'Container size pede no andar, ela aparece em vermelho. Quando chegar caixa nova, coloque o total e salve.'
                   + (f' Container size atualizado às {C.hhmm((cs or {}).get("atualizado_em") or D.foto_quando("container_size"))}.' if cs else ''))]
    filtros = [B.f_select('ps', ['(novo)'] + nomes, ps, 'Seu nome', recarrega=True)]
    blocos = []
    if cs is None:
        blocos.append(B.aviso('Aguardando o coletor (Container size).'))
    andar = (meu or {}).get('andar') or 'Nenhum'
    campos = [B.campo('text', 'nome', 'Nome', placeholder='Seu nome', obrigatorio=True) if ps == '(novo)' else B.campo('hidden', 'nome', valor=ps),
              B.campo('radio', 'andar', 'Andar', andar, ['Nenhum'] + C.ANDARES)]
    for t in tamanhos:
        campos.append(B.campo('number', 'cx_' + t, f'Caixa {C.nome_caixa(t)}', ((meu or {}).get('caixas') or {}).get(t), min=0, passo=1, placeholder='—'))
    blocos.append(B.secao('Meu andar' + (f' · {ps}' if ps != '(novo)' else ''),
                          B.form(campos, acao='/acoes/caixas/salvar', metodo='post', botoes=[('', 'Salvar', True)]),
                          B.nota(f'Você informou às {C.hhmm(meu["informado_em"])}') if meu and meu.get('informado_em') else None))
    pede = [{'Andar': a, **{'Caixa ' + C.nome_caixa(t): C.caixas_do_andar(cs, a).get(t, 0) for t in tamanhos}} for a in C.ANDARES] if cs else []
    linhas = []
    for e in est:
        if not e.get('andar'):
            continue
        pd_ = C.caixas_do_andar(cs, e['andar'])
        l = {'PS': e['nome'], 'Andar': e['andar']}
        for t in tamanhos:
            tem, q = (e.get('caixas') or {}).get(t), pd_.get(t, 0)
            usadas = (e.get('usadas') or {}).get(t, 0)
            l['Caixa ' + C.nome_caixa(t)] = '—' if tem is None else B.cel(f'{C.fmt(tem)} / {C.fmt(q)}', 'ruim' if q > 0 and tem < q * C.LIMITE_CAIXA else '',
                                                                           f'usadas {C.fmt(usadas)}' if usadas else '')
        l['Informado'] = C.hhmm(e.get('informado_em'))
        linhas.append(l)
    blocos.append(B.secao('Andares dos PS', B.tabela(linhas, vazio='Ninguém informou caixas ainda.'),
                          sub='Caixas que cada PS tem (já sem as usadas) / o que o Container size pede no andar. Vermelho = abaixo de 50%.'))
    if pede:
        blocos.append(B.secao('O que o Container size pede por andar', B.tabela(pede, compacta=True)))
    return {'topo': topo, 'filtros': filtros, 'blocos': blocos}


@acao('caixas', 'salvar')
def a_caixas(p, form):
    nome = (form.get('nome') or '').strip()
    if not nome:
        raise servico.ErroEntrada('Escreva o seu nome.')
    andar = form.get('andar')
    andar = None if andar in (None, '', 'Nenhum') else andar
    caixas = {}
    for k, v in form.items():
        if k.startswith('cx_') and str(v).strip() != '':
            try:
                caixas[k[3:]] = max(0, int(float(v)))
            except ValueError:
                raise servico.ErroEntrada(f'Número inválido em {k[3:]}.')
    servico.salvar_estoque(nome, andar, caixas if andar else {})
    D.limpar()
    return ('Salvo.' if andar else 'Salvo: você não está responsável por nenhum andar.'), {'ps': nome}


# ------------------------------------------------------------------ Meta do turno


def _dm(t):
    return f'{t[8:10]}/{t[5:7]}'


@tela('meta', 'Meta do turno', cada=0, coletor=False)
def t_meta(p):
    esc = p.esc
    horas = ESCALAS[esc]['horas']
    na_tela = D.estado(esc)['turno']
    proximo = turno_da_meta(esc)
    filtros, alvo = [], na_tela
    if proximo != na_tela:
        ops = [(na_tela, f'{ESCALAS[esc]["nome"]} de {_dm(na_tela)} (o que está na tela)'), (proximo, f'{ESCALAS[esc]["nome"]} de {_dm(proximo)} (próximo, começa às {rotulo_horario(esc).split("–")[0]})')]
        alvo = B.escolha(p.q, 'alvo', ops, na_tela)
        filtros = [B.f_seg('alvo', ops, alvo, 'Meta para qual turno?', recarrega=True)]
    turno, metas = servico.metas_do_turno(esc, alvo)
    form = B.form([B.campo('hidden', 'turno', valor=turno)] +
                  [B.campo('number', 'm_' + d, C.NOME.get(d, 'BY ORDER (controle)'), metas.get(d), min=0, max=1_000_000, passo=100, placeholder='—')
                   for d in C.DIVS + ['BYORDER']], acao='/acoes/meta/salvar', metodo='post', botoes=[('', 'Salvar meta', True)])
    cfg = servico.meta_horas(esc)
    fixas = cfg.get('pcts') if cfg.get('pcts') is not None else C.PCTS_PADRAO[esc]
    form_h = B.form([B.campo('number', 'h_' + h, f'{h}h (%)', fixas.get(h), min=0, max=400, passo=5, placeholder='auto') for h in horas],
                    acao='/acoes/meta/horas', metodo='post', botoes=[('salvar', 'Salvar % por hora', True), ('padrao', 'Voltar ao padrão', False)])
    efet = C.pcts_efetivas(fixas, horas)
    linhas = [{'Hora': h + 'h', '%': f'{efet[h]:.0f}%' + ('' if h in fixas else ' (auto)'),
               **{C.NOME[d]: metas[d] / len(horas) * efet[h] / 100 for d in C.DIVS if metas.get(d)}} for h in horas]
    blocos = [B.secao(f'Turno {_dm(turno)} · {ESCALAS[esc]["nome"]} ({rotulo_horario(esc)})', form),
              B.secao('Meta por hora', form_h, B.tabela(linhas, compacta=True),
                      sub=f'Quanto cada hora cobra da meta. 100% = meta do turno ÷ {len(horas)} horas. Deixe em branco para a hora ser automática '
                          '(divide por igual o que sobra).' + (f' Última mudança {C.dia_hora(C.ler_data(cfg["atualizado_em"]))}.' if cfg.get('atualizado_em') else ''))]
    return {'filtros': filtros, 'blocos': blocos}


def _num(v, nome):
    if v is None or str(v).strip() == '':
        return None
    try:
        return float(str(v).replace(',', '.'))
    except ValueError:
        raise servico.ErroEntrada(f'Número inválido em {nome}.')


@acao('meta', 'salvar')
def a_meta(p, form):
    turno = form.get('turno')
    vals = {d: _num(form.get('m_' + d), C.NOME.get(d, 'BY ORDER')) for d in C.DIVS + ['BYORDER']}
    servico.salvar_meta(p.esc, {k: int(v) for k, v in vals.items() if v is not None}, turno)
    D.limpar()
    return f'Meta salva para o {ESCALAS[p.esc]["nome"]} de {_dm(turno)}.'


@acao('meta', 'horas')
def a_meta_horas(p, form):
    horas = ESCALAS[p.esc]['horas']
    if form.get('botao') == 'padrao':
        servico.salvar_meta_horas(p.esc, C.PCTS_PADRAO[p.esc])
    else:
        vals = {h: _num(form.get('h_' + h), f'{h}h') for h in horas}
        servico.salvar_meta_horas(p.esc, {h: v for h, v in vals.items() if v is not None})
    D.limpar()
    return '% por hora salva.'


# ------------------------------------------------------------------ Teste: o que ainda está sendo avaliado

DIVS_TELA = [(d, C.NOME[d]) for d in ['APP/HDW', 'FTW', 'ECOM']]


def _conferir_banco(p):
    """O banco tem o ponto e o tempo-padrão para trocar a estimativa da efetividade pelas horas reais?"""
    topo = B.nota('Confere se o banco tem o ponto, o tempo-padrão e as bipagens, para trocar a estimativa pelas horas reais. '
                  'Só leitura; cada consulta tem limite de 1 minuto.')
    if config.DEMO:
        return [B.detalhes('Conferir ponto e tempo-padrão no banco', topo,
                           B.aviso('No modo demo não há as tabelas do Labor. Rode com o banco do Manhattan.'), id='conferir')]
    try:
        dias = max(1, min(7, int(p.get('dias') or 1)))
    except ValueError:
        dias = 1
    form = B.form([B.campo('number', 'dias', 'Últimos (dias)', dias, min=1, max=7, dica='Comece com 1 dia: a tabela de bipagens é grande.'),
                   B.campo('hidden', 'rodar', valor='1')], botoes=[('', 'Verificar', True)])
    if not p.get('rodar'):
        return [B.detalhes('Conferir ponto e tempo-padrão no banco', topo, form, B.nota('Clique em **Verificar**. Nada é gravado no banco.'), id='conferir')]
    r = EF.rodar(dias)
    d = r['dados']
    blocos = [B.secao('Conferir ponto e tempo-padrão no banco', topo, form),
              B.nota(f"Verificado às {r['em']} · últimos {r['dias']} dia(s) · ORG {config.ORG} · horários em UTC, como no banco"),
               B.secao('Resultado', B.tabela([{'': a, 'Parte da visão': b, 'Resultado': c} for a, b, c in EF.diagnostico_linhas(d)])),
               B.secao('Consultas', B.tabela(r['tempos'], csv='conferir_efetividade_consultas'))]
    for k, tit in [('ponto', 'Ponto (resumo)'), ('ponto_amostra', 'Ponto: últimos registros'), ('eventos', 'Eventos do Labor (resumo)'),
                   ('eventos_tipo', 'Eventos do Labor por tipo'), ('ativ_labor', 'Atividades do Labor'), ('bipagens', 'Bipagens por tipo de transação')]:
        if d.get(k):
            blocos.append(B.secao(tit, B.tabela(d[k], csv='efetividade_' + k, compacta=True)))
    blocos.append(B.nota('Mande uma captura desta tela (ou os CSV) para definir a visão de efetividade com o que existe no banco.'))
    return blocos


@tela('teste', 'Teste', cada=60, coletor=False)
def t_teste(p):
    esc = p.esc
    datas = servico.turnos_gravados(esc, 30)
    atual = D.estado(esc).get('turno')
    if atual and atual not in datas:
        datas = [atual] + datas
    conferir = _conferir_banco(p)
    cada = 0 if p.get('rodar') else 60   # a verificação do banco não se repete sozinha
    if not datas:
        return {'cada': cada, 'blocos': [B.aviso('Nenhum turno gravado ainda.')] + conferir}
    ops_data = [(d, f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == atual else '')) for d in datas]
    data = B.escolha(p.q, 'data', ops_data, datas[0])
    div = B.escolha(p.q, 'div', DIVS_TELA, 'APP/HDW')
    so = B.escolha(p.q, 'top', MOSTRAR, 'Todos')
    filtros = [B.f_select('data', ops_data, data, 'Turno'), B.f_seg('div', DIVS_TELA, div), B.f_seg('top', MOSTRAR, so)]
    mh = servico.manhattan_hora(esc, data)
    todos = PD.com_efetividade(PD.tabela_div(div, mh, ESCALAS[esc]['horas']), PD.efetividade(mh, servico.tempo_operador(esc, data), esc, data))
    if todos is None:
        return {'cada': cada, 'filtros': filtros, 'blocos': [B.aviso('Sem dados deste turno.')] + conferir}
    df = todos if so == 'Todos' else todos.head(int(so))
    blocos = [B.html(PH.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}', sub='Efetividade do operador')),
              B.nota(PD.NOTA_EFET if 'Efetividade %' in df.columns else PD.SEM_EFET),
              B.detalhes('Tabela com as cores (exportar CSV)',
                         B.tabela(linhas_cores(div, df), csv=f'efetividade_{div.replace("/", "-")}_{data}', compacta=True), id='teste_tabela')]
    return {'cada': cada, 'filtros': filtros, 'blocos': blocos + conferir}


# ------------------------------------------------------------------ Produtividade por transação


@tela('produtividade-transacao', 'Produtividade por transação', cada=0, coletor=False)
def t_produtividade_transacao(p):
    esc = p.esc
    datas = PT.datas(esc)
    ops_data = [(d, f'{d[8:10]}/{d[5:7]}/{d[:4]}' + (' (atual)' if d == datas[0] else '')) for d in datas]
    data = B.escolha(p.q, 'data', ops_data, datas[0])
    div = B.escolha(p.q, 'div', PT.DIVISOES, PT.TODAS)
    so = B.escolha(p.q, 'top', MOSTRAR, 'Todos')
    das, ate = B.escolha(p.q, 'das', PT.HORAS, ''), B.escolha(p.q, 'ate', PT.HORAS, '')
    inicio, fim, livre = PT.periodo(esc, data, das, ate)
    f_data = B.f_select('data', ops_data, data, 'Dia', recarrega=True)   # a lista de transactions muda com o dia
    try:
        ops, tr = PT.opcoes(PT.transacoes(data), p.get('tr')[:100])
        linhas = PT.operador_hora(esc, data, tr, das, ate) if tr else []
    except Exception as e:  # noqa: BLE001
        return {'filtros': [f_data], 'blocos': [B.aviso(f'Erro ao consultar o banco: {e}', 'ruim')]}
    if not ops:
        return {'filtros': [f_data], 'blocos': [B.aviso('Nenhuma transaction neste dia.')]}
    filtros = [f_data, B.f_select('das', PT.HORAS, das, 'Das'), B.f_select('ate', PT.HORAS, ate, 'Até'),
               B.f_select('tr', ops, tr, 'Transaction'), B.f_seg('div', PT.DIVISOES, div), B.f_seg('top', MOSTRAR, so)]
    blocos = [B.nota('Peças por operador em cada hora na transaction escolhida. Consulta o banco na hora, só leitura. "Todas" soma tudo, '
                     'inclusive peças sem pedido ou sem divisão. Os símbolos das divisões são as faixas do picking. Com horário escolhido, conta todo '
                     'mundo que trabalhou nele, de qualquer turno; antes das 06h é a madrugada do dia seguinte.')]
    todos = PD.tabela_div(div, linhas, horas_entre(inicio, fim))
    if todos is None:
        return {'filtros': filtros, 'blocos': blocos + [B.aviso(PT.sem_pecas(inicio))]}
    df = todos if so == 'Todos' else todos.head(int(so))
    csv = f'produtividade_{tr}_{div.replace("/", "-")}_{data}'.replace(' ', '_')
    blocos += [B.html(PH.cartaz(div, todos, df, f'{data[8:10]}/{data[5:7]}/{data[:4]}', titulo=dict(PT.DIVISOES)[div], sub=tr,
                             periodo=PT.rotulo(inicio, fim) if livre else '')),
               B.detalhes('Tabela com as cores (exportar CSV)', B.tabela(linhas_cores(div, df), csv=csv, compacta=True), id='ptr_tabela')]
    return {'filtros': filtros, 'blocos': blocos}
