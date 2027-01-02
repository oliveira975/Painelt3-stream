# Painel T3

Painel de acompanhamento dos turnos do mezanino (T1, T2, T3 e Marshall), em Python.
Mostra a produção por hora e por divisão contra a meta, o que está disponível para montar, o Top 10, os pick carts,
os resource batches, a consolidação no putwall, as prioridades e buscas no banco do Manhattan.

![Visão geral](docs/visao-geral.png)

- **Só leitura:** o app nunca escreve no banco do Manhattan (MySQL). Cada conexão abre em `READ ONLY`.
- **Um coletor só:** um coletor roda em segundo plano, lê o banco a cada minuto e grava tudo num SQLite local.
  As telas leem apenas esse SQLite, então abrir várias abas ou computadores não pesa no banco.
- **Não perde o produzido:** uma consulta que volta vazia ou com erro não apaga nem diminui o que já foi gravado.
- **Só Produtividade:** o endereço com `/prod` no fim abre a Produtividade com um menu só dela.
- **Tema e telas:** claro e escuro, e funciona no computador, no tablet e no celular.

O painel tem três versões, com as mesmas telas e as mesmas contas. Use a que preferir; podem rodar juntas na mesma pasta:

| Versão | Como abrir | Endereço | Dados de exemplo |
|---|---|---|---|
| Streamlit | `rodar.bat` | `http://localhost:8501` | `rodar_demo.bat` (8502) |
| Web (FastAPI) | `rodar_web.bat` | `http://localhost:3012` | `rodar_web_demo.bat` (3013) |
| Flask | `rodar_flask.bat` | `http://localhost:3016` | `rodar_flask.bat demo` (3017) |

## Sumário

- [Como rodar](#como-rodar)
- [Versão web (FastAPI)](#versão-web-fastapi)
- [Só Produtividade (/prod)](#só-produtividade-prod)
- [Adicionar uma produtividade pela transaction](#adicionar-uma-produtividade-pela-transaction)
- [Versão Flask](#versão-flask)
- [Gerar o .exe](#gerar-o-exe)
- [Configuração (.env)](#configuração-env)
- [Telas](#telas)
- [Usando o painel](#usando-o-painel)
- [Turnos](#turnos)
- [Meta](#meta)
- [Persistência](#persistência)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Segurança](#segurança)

## Como rodar

Precisa de **Python 3.12** ou mais novo (testado no 3.13).

```bat
git clone https://github.com/oliveira975/Painelt3-stream.git
cd Painelt3-stream
pip install -r requirements.txt
copy .env.example .env      &rem e preencha os dados do banco
rodar.bat                   &rem abre em http://localhost:8501
```

### Modo demo (sem banco)

Para conhecer o painel sem acesso ao banco, o modo demo gera dados de exemplo:

```bat
rodar_demo.bat              &rem abre em http://localhost:8502
```

O modo demo grava em `dados_demo/`, separado dos dados reais.

### Em outro sistema (Linux/macOS)

```bash
pip install -r requirements.txt
cp .env.example .env
python -m streamlit run app.py --server.port 8501
# demo:
PAINEL_DEMO=1 PAINEL_DADOS=dados_demo python -m streamlit run app.py --server.port 8502
```

Para acessar de outros computadores ou celulares da rede, abra `http://<ip-do-computador>:8501`.

## Versão web (FastAPI)

O painel tem uma versão web leve, com o tema nas cores da DHL. As páginas são montadas no servidor
(FastAPI + Jinja2) e o navegador relê só o miolo de cada tela a cada 30 s. **Não precisa de Node nem de npm**, só Python.

- **Leve com muita gente olhando:** o estado do turno e as fotos são lidos do banco local no máximo uma vez a cada 5 s
  e reaproveitados para todos. O Manhattan continua sendo lido só pelo coletor.
- **Mesmas contas do Streamlit:** as regras de cada tela ficam em `painel/` (`calculos.py`, `visao.py`, `batchs.py`, `pickcart.py`, `notificacoes.py`, `prioridades.py`, `analise.py` e outras), e as duas versões usam os mesmos arquivos.
- **Todas as telas estão na web.** Cada tela é uma função curta em `web/paginas/`, que monta blocos (cartões, tabelas com exportação em CSV, avisos e formulários) desenhados por `web/templates/_blocos.html`.
- **Logo:** coloque o arquivo da logo em `web/static/logo.svg` (ou `logo.png`) e ela aparece no topo.
- **Menu lateral recolhível:** o botão « no topo do menu deixa só os ícones (» expande de novo); o navegador lembra a
  escolha. No celular o menu abre pelo ☰.
- **Abrir em janela (web):** o botão no topo abre a tela numa janela à parte, sem menu nem filtros, que se ajusta ao tamanho dela.
  Ctrl + / − / 0 mudam só o zoom dessa janela e as setas ← → trocam a divisão.
- **Mesmos quadros nas duas versões:** o Pick cart, o Resource batch, o cartaz de Produtividade e a barra
  Disponível × falta são HTML gerado em `painel/` (`cartoes_html.py`, `produtividade_html.py`, `disponivel_html.py`).

```bat
pip install -r requirements.txt
rodar_web.bat               &rem abre em http://localhost:3012 (PAINEL_PORTA muda a porta)
rodar_web_demo.bat          &rem dados de exemplo, em http://localhost:3013
```

Para outros computadores da rede: `http://<ip-do-computador>:3012`. Dá para rodar junto com o Streamlit: só um
coletor lê o banco por pasta de dados (trava em `dados/coletor.lock`).

## Só Produtividade (/prod)

O endereço do painel com **/prod** no fim abre a Produtividade separada, com o menu lateral só dela. Vale nas três versões:
`http://localhost:8501/prod` (Streamlit), `http://localhost:3012/prod` (web) e `http://localhost:3016/prod` (Flask).

| Página | Transaction | Conta |
|---|---|---|
| Apparel, Footwear, E-commerce | as do picking | peças, iguais às da Produtividade do painel, e a Efetividade de cada operador (estimada pelos bipes) |
| Ressuprimento operador | `Adidas_Replen_LPN` | LPNs distintas (`CONTAINER_ID`), cada uma uma vez no turno |
| Ressuprimento Mezanino | `Adidas_Putaway_LPN` | LPNs distintas (`CONTAINER_ID`), cada uma uma vez no turno |
| Auditoria | `Adidas_Pack_oLPN` | soma da Quantity, separada em Apparel e Footwear pelo tipo do item, com uma aba Total (os dois juntos) |
| Reversa guarda mezanino | `Adidas_Cart_Putaway_REV_Mezz` | LPNs distintas (`CONTAINER_ID`), cada uma uma vez no turno |
| Reversa guarda HS | `Putaway_MIX` | LPNs distintas (`CONTAINER_ID`), cada uma uma vez no turno |

As divisões do picking vêm do banco local; as outras páginas consultam o Manhattan na hora, só leitura. Uma LPN repetida conta para
quem bipou primeiro; registro sem `CONTAINER_ID` conta um a um. Na Auditoria, item misto ou sem tipo no cadastro fica fora das
abas, e a tela mostra quantas peças foram. O `/prod` só muda o menu: não é uma trava de acesso.

## Adicionar uma produtividade pela transaction

Cada página do `/prod` é **uma linha** na lista `PAGINAS`, em `painel/produtividade_app.py`. Ela aparece no Streamlit, na web e
no Flask, com turno, Top 10/20, cartaz hora a hora e CSV.

**1. Descubra o nome exato da transaction.** Esta consulta no banco do Manhattan lista as das últimas 24 h, com a quantidade
de registros. Copie igual, com maiúsculas e `_`:

```sql
SELECT TRANSACTION_ID, COUNT(*) AS registros
FROM default_task.tsk_activity_tracking
WHERE ACTIVITY_DATE_TIME >= UTC_TIMESTAMP() - INTERVAL 1 DAY
GROUP BY TRANSACTION_ID
ORDER BY registros DESC;
```

**2. Acrescente a linha** no fim de `PAGINAS`, antes do `]`. A ordem da lista é a ordem do menu:

```python
PAGINAS = [
    ...
    Pagina('reversa-hs', 'Reversa guarda HS', 'Putaway_MIX', 'caixa', '📦'),
    Pagina('recebimento', 'Recebimento', 'Adidas_Receive_LPN', 'prancheta', '📋'),   # nova (nome de exemplo)
]
```

| Campo | O que é | No exemplo |
|---|---|---|
| chave | O endereço (`/prod/recebimento`). Minúsculas, sem acento nem espaço, e diferente das chaves das outras telas (`visao`, `meta`, `container`…). | `'recebimento'` |
| nome | O texto do menu e do título. | `'Recebimento'` |
| transacao | A `TRANSACTION_ID` do passo 1. | `'Adidas_Receive_LPN'` |
| icone | Ícone do menu na web e no Flask: um nome de `web/icones.py` (`caixa`, `carrinho`, `camadas`, `check`, `prancheta`, `recibo`…). Nome que não existe vira a grade. | `'prancheta'` |
| emoji | Ícone do menu no Streamlit: um emoji só. | `'📋'` |
| pecas | Como contar (opcional, veja abaixo). | sem ele: conta LPNs |

**3. Escolha como contar:**

| Para contar | Escreva | Resultado |
|---|---|---|
| LPNs | nada (é o padrão) | Cada LPN (`CONTAINER_ID`) conta uma vez no turno. |
| Peças | `pecas=True` no fim | Soma a Quantity, com as abas Total, Apparel e Footwear, como a Auditoria. |

```python
    Pagina('conferencia', 'Conferência', 'NOME_DA_TRANSACTION', 'check', '🔍', pecas=True),
```

**4. Reinicie o painel** (Ctrl+C na janela e abra o `.bat` de novo) e entre em `/prod`.

**Se não aparecer nada:**
- *Nenhum registro desta transaction neste turno*: confira o nome do passo 1 e troque o turno ou o dia.
- Contagem menor que a esperada: a transaction pode gravar no `CONTAINER_ID` o carrinho, e não a LPN. Confira no Manhattan.
- Para **tirar** uma página, apague a linha dela e reinicie. Nada é apagado do banco.

Os símbolos de faixa (◆ ▲ ●) valem só para as divisões do picking, que têm meta por hora.

## Versão Flask

O painel inteiro em Flask, com as mesmas telas da versão web e **sem precisar do Streamlit nem do FastAPI**:

```bat
pip install -r requirements-flask.txt
rodar_flask.bat             &rem abre em http://localhost:3016 (PAINEL_PORTA muda a porta)
rodar_flask.bat demo        &rem dados de exemplo, em http://localhost:3017
```

Para levar só o Flask a outra pasta ou computador, copie `painel/`, `web/`, `web_flask/`, `static/`, `rodar_flask.bat`,
`requirements-flask.txt`, o `.env` e os certificados. Para manter o histórico e as metas, copie também `dados/` com o painel
parado. Em pastas separadas, cada um tem o seu coletor e os seus dados locais. Num servidor WSGI, use
`web_flask.app:criar_app()` com **um processo só** e várias threads.

## Gerar o .exe

O `gerar_exe.bat` usa o PyInstaller para juntar a versão Flask num arquivo só, `dist\PainelT3.exe`. O computador que vai
usar não precisa de Python. Rode de novo sempre que o código mudar.

**O computador que gera** precisa de Windows, [Python 3.12 ou mais novo](https://www.python.org/downloads/) (64 bits, com *Add
python.exe to PATH*) e internet para baixar os pacotes. Não precisa de acesso ao Manhattan. Leve o projeto com `git clone`, ou copie
`painel/`, `web/`, `web_flask/`, `static/`, `painel_exe.py`, `gerar_exe.bat`, `requirements-flask.txt` e `.env.example`. Não copie
`.venv-exe/`, `build/` nem `dist/`: são criados lá.

```bat
gerar_exe.bat               &rem só gera; não inicia o painel
dist\PainelT3.exe demo     &rem testa com dados de exemplo, em http://localhost:3017
```

Para usar com o banco, ponha na mesma pasta do `PainelT3.exe` o `.env` e os certificados (`.pem`), se houver, e abra com dois
cliques: o navegador abre sozinho em `http://localhost:3016`. A pasta `dados/` é criada ao lado do `.exe`; para manter o histórico
e as metas, copie a `dados/` atual com o painel parado. Ponha numa pasta em que dê para gravar (não em *Arquivos de Programas*).

- **O `.env` não vai dentro do `.exe`**, porque tem a senha do banco. Quem recebe a pasta com o `.env` recebe a senha.
- Para mudar a porta, ponha `PAINEL_PORTA=3020` no `.env`. Para não abrir o navegador, `PAINEL_SEM_NAVEGADOR=1`.
- O Windows ou o antivírus pode avisar na primeira vez, porque o `.exe` não é assinado.

## Configuração (.env)

Copie o `.env.example` para `.env` e preencha. O `.env` **nunca** vai para o git.

| Variável | Para que serve |
|---|---|
| `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME` | Banco do Manhattan (MySQL). Use um usuário só com `SELECT`. |
| `DB_SSL_CA`, `DB_SSL_CERT`, `DB_SSL_KEY` | SSL (opcional). Caminho do `.pem`, relativo à pasta do projeto ou absoluto. |
| `DB_SSL_VERIFY_IDENTITY` | `1` para conferir o nome do servidor no certificado. |
| `PAINEL_DEMO` | `1` gera dados de exemplo, sem banco. |
| `PAINEL_ORG` | ORG_ID do Manhattan. |
| `PAINEL_CACHE_S` | Intervalo inicial do coletor em segundos (padrão 60 = 1 min). Depois vale o escolhido na barra lateral. |
| `PAINEL_SEM_COLETOR` | `1` só mostra o que já está gravado, sem ler o banco. |
| `PAINEL_DADOS` | Pasta dos dados locais (padrão `dados/`). |
| `PAINEL_DB_LOCAL` | URL SQLAlchemy do banco local, se quiser trocar o SQLite. |
| `PAINEL_PORTA` | Porta da versão web (3012) ou da Flask (3016). Defina antes de abrir o `.bat`: `set PAINEL_PORTA=3020`. |

## Telas

| Grupo | Tela | O que mostra |
|---|---|---|
| Painel | Visão geral | Produção do turno por divisão e por hora, meta, disponível × falta para a meta (barra que enche até a meta, com a frase "dá / não dá para bater a meta"), carrinhos por andar. |
| | Notificações | Situações que pedem ação agora (tarefas paradas, carrinhos antigos, sem tela…). |
| Análise | Ranking Top 10 | Cartaz do Top 10 por divisão, pronto para imprimir. |
| | Análise | Ritmo do turno contra a meta, hora a hora. |
| | Produtividade | Cartaz hora a hora por divisão: peças no turno, pickers, média H/h, melhor hora, medalhas e o símbolo da faixa de cada hora. |
| | Pickers por andar | Quem está bipando em cada andar. |
| | Prioridades | Lista de tarefas colada, conferida no banco a cada 3 min. Montada a WRPICK, segue a oLPN até a PICK: mostra a PICK, o pick cart number, o usuário e o status da PICK. |
| Ferramentas | Container, Multinível, Endereços, Caixas | Buscas no banco, carrinhos multinível, ocorrências de endereço com foto, estoque de caixas. |
| Monitoramento | Liberadas E-com, Pick cart, BY ORDER, Persona, B2B Assigned | Tarefas liberadas e carrinhos montados, com cada slot e seu planned container. |
| Putwall | Resource batch, Batchs, Consolidação, WRPICK Ready, Rastreio de tote | Batches abertos, totes de cada batch, WRPICK paradas em Ready, onde está cada tote. |
| Configurar | Meta do turno | Meta por divisão e quanto cada hora cobra da meta. |
| Configurar | Teste de consolidação de batch | Um batch lido do banco na hora: o Current Location que a query volta para a oLPN de cada tote, ao lado do FLW da chegada, e a situação do batch pela regra da Consolidação. Só leitura. |

![Pick cart](docs/pick-cart.png)

![Batchs](docs/batchs.png)

## Usando o painel

**Barra lateral**
- **Turno:** *Automático* segue o relógio. Também dá para escolher T1, T2, T3 ou Marshall para ver o último turno deles
  (o Marshall só aparece escolhendo).
- **Coletor:** mostra quando o banco foi lido pela última vez, ou o erro da leitura.
- **Ler o banco a cada:** 1, 5 ou 10 min. É o intervalo do coletor, vale para todos e fica gravado. Intervalo maior
  pesa menos no banco; a tela continua se redesenhando a cada 30 s com o que já foi lido.
- **Ler o banco agora:** lê o banco na hora, espera terminar e já mostra os números novos.
  Sem clicar, as telas se atualizam sozinhas a cada 30 s e o coletor lê o banco a cada minuto.

**Tema claro e escuro:** segue o tema do Windows ou do celular. Para trocar, use o menu **⋮** (canto superior
direito) › **Settings** › **Theme**.

**Celular e tablet:** as colunas se reorganizam conforme a largura da tela, e os cartões ficam 2 por linha no celular.
As tabelas largas, como a do Pick cart com até 9 slots, rolam para o lado com as colunas Tarefa e Pick cart fixas.

<img src="docs/celular.png" alt="Pick cart no celular" width="260">

**Pick cart e Resource batch:** os totes aparecem dois por linha (slot | tote), com o pick cart em vermelho e o
status e o tempo coloridos.
- Tote em amarelo; cross reference com contorno amarelo tracejado.
- Slot sublinhado em amarelo: slot extra (repetido, ausente ou fora do carrinho no banco; o tote vai para o próximo slot livre).
- `✓` / riscado: tote já coletado.
- `⚠` em vermelho: planned container fora do padrão.
- A tabela com uma coluna por slot (Slot 01 a 09) continua para exportar em CSV.

**Prioridades:** cole a tabela Status / Task / Source location do Manhattan, ou só as WRPICK separadas por vírgula.
A WRPICK aberta é conferida a cada 3 min. Depois de montada (Completed), ela continua sendo seguida pela oLPN até a
PICK, até todas as PICK terminarem (ou 12 h depois de montada). As colunas PICK, Pick cart, Usuário e Status PICK
passam a mostrar a PICK; a busca acha também pela oLPN.

**Exportar:** as tabelas têm o botão *Exportar CSV (Excel)*.

## Turnos

Escala 5x2:

| Turno | Horas dos dados | Troca de tela (Automático) |
|---|---|---|
| T1 | 06:00 – 14:59:59 | 06:08 |
| T2 | 15:00 – 21:59:59 | 15:08 |
| T3 | 21:36 – 05:59:59 | 22:08 |
| Marshall | 19:00 – 05:59:59 | só escolhendo |

Do T2 em diante, a peça conta para o turno **da pessoa**, e o turno sai da primeira coleta dela desde as 15h:

| 1ª coleta | É do | Conta para |
|---|---|---|
| antes das 19:00 | T2 | meta do T2 até 21:59:59 |
| 19:00 – 21:35 | Marshall | meta do T2 até 21:59:59; meta do T3 a partir das 22:00; e o turno Marshall (19h–06h) |
| a partir das 21:36 | T3 | meta do T3 desde 21:36 |

A partir das 22:00 toda peça conta para o T3. O T3 tem as horas 21 a 05 (a hora 21 cobra 40% por padrão, só tem
24 min). O Marshall tem meta, Top 10, produtividade e hora a hora próprios; a janta dele fica à 00h, como a do T3
(mude em Configurar › Meta do turno). A regra está em `painel/turno.py` (`CLASSES`, `conta_no_turno`).

Os 8 minutos de folga valem só para a troca de tela. O Manhattan grava em UTC; o painel mostra no horário local
(UTC-3). BY ORDER, Bulk e Persona (E-commerce) contam o T3 a partir das 22:00, sem separar por pessoa.

## Meta

Em **Configurar › Meta do turno**:
- **Meta por divisão:** Footwear, Apparel, E-commerce, mais o BY ORDER de controle.
- **BY ORDER:** igual ao Agente T3. A WRPICK entra pela Assignable task group, só os grupos fixos:
  `B2C_MZ1R_BYOrder`, `B2C_MZ2R_BYOrder`, `B2C_MZ3R_BYOrder`, `B2C_MZTR_BYOrder` e, no multinível,
  `BY_ORD_M2_MULTI`, `BY_ORD_M3_MULTI`, `BY_Multi`. O carrinho (PICK) em progresso ou montado é BYOrder
  quando o resource group das linhas tem *BYOrder*.
  Na tela BY ORDER, **Conferir no banco** lista tudo que tem cara de BYOrder em aberto (mais largo que a contagem).
- **% por hora:** quanto cada hora cobra da meta. A hora deixada em branco divide por igual o que sobra.

Durante o turno, a meta vale para o turno que está rodando. Fora do horário, a tela pergunta se a meta é
**do turno que está na tela** ou **do próximo**, para deixar a meta pronta antes de o turno começar.

## Persistência

O que o coletor grava nunca é apagado nem diminuído por uma leitura ruim:

- **Mescla dos contadores:** produção por hora, peças por operador e por hora, blocos de 30 min e último bip são
  mesclados. Chave nova entra, e chave que já existe fica com o **maior** valor. Uma consulta que volta vazia ou
  menor não zera o produzido.
- **Consulta com erro:** se a consulta de produção falha, o valor anterior fica e o erro aparece na barra lateral.
- **Leituras em sequência:** uma leitura do banco espera a outra terminar, então a automática e a do botão nunca
  gravam ao mesmo tempo.
- **Reinício:** o banco local fica sempre em `dados/` (caminho absoluto), então reiniciar o app mostra o que já
  foi gravado.
- **Histórico das WRPICK:** os ciclos Ready → Held → Ready e as tarefas novas em batch ficam em `dados/ciclos.json`.

## Estrutura do projeto

```
app.py                  navegação e inicialização (coletor e histórico, uma vez por processo)
rodar.bat / rodar_demo.bat  sobe o Streamlit (8501) / o modo demo (8502)
rodar_web.bat               sobe a versão web (3012; demo em 3013)
rodar_flask.bat             sobe a versão Flask (3016; com demo no fim: 3017)
gerar_exe.bat               gera o dist/PainelT3.exe (painel_exe.py é a entrada dele)
web/                    versão web: main.py (rotas), telas.py (Visão geral, Batchs), paginas/ (as outras telas),
                        blocos.py + templates/_blocos.html (peças das telas), svg.py (gráficos), static/ (tema, app.js)
                        ambiente.py (menu, turno e contexto das telas, comum ao FastAPI e ao Flask)
web_flask/              o painel em Flask (rotas); usa as telas e os templates de web/
paginas/                uma página por tela
  comum.py              barra lateral, cache, tabelas e CSV
painel/
  config.py             .env e parâmetros
  rede.py               IP desta máquina, mostrado ao iniciar
  db.py                 conexões (MySQL só leitura e SQLite local)
  models_manhattan.py   tabelas do Manhattan (só leitura)
  models_local.py       tabelas do SQLite local
  manhattan/            consultas ao Manhattan
  servicos/coletor.py   lê o banco e grava o SQLite (mescla, máximo, trava)
  servicos/ciclos.py    histórico das WRPICK e das tarefas em batch
  servicos/estado.py    monta o estado do turno a partir do SQLite
  visao.py, batchs.py   contas da Visão geral e da Batchs (Streamlit e web)
  prioridades.py        lista de prioridades e o rastreio WRPICK -> oLPN -> PICK -> pick cart
  cartoes_html.py       quadros do Pick cart e do Resource batch (totes e cross reference)
  produtividade_html.py cartaz da Produtividade
  produtividade_app.py  páginas do /prod (lista PAGINAS: uma linha por transaction)
  disponivel_html.py    barra Disponível × falta para a meta
  calculos.py           contas das telas (meta ajustada, disponível, sem tela, carrinhos…)
  servico.py            leitura e gravação das telas
  intervalo.py          intervalo do coletor (1, 5 ou 10 min)
  turno.py              janelas dos turnos e a regra de quem é T2, Marshall ou T3
  demo/                 gerador dos dados de exemplo
static/
  cartaz.html           cartaz do Ranking Top 10
  responsivo.css        ajustes para tablet e celular
.streamlit/config.toml  tema claro e escuro
```

## Segurança

- **Fora do git:** o `.env` (senha do banco), os certificados (`*.pem`, `*.key`, `certs/`) e as pastas `dados/` e
  `dados_demo/` estão no `.gitignore`. O `.env.example` tem só exemplos.
- **Usuário do banco:** use um usuário do MySQL só com `SELECT`. O app ainda abre cada conexão em
  `SET SESSION TRANSACTION READ ONLY`.
- **Rede:** o painel não tem login. Deixe-o acessível só na rede interna.

## Créditos

O cartaz do Ranking usa as fontes Kalam, Nunito, Oswald e Permanent Marker (Google Fonts, licença SIL OFL).
