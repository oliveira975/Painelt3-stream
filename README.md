# Painel T3 · Streamlit

Painel de acompanhamento dos turnos do mezanino (T1, T2 e T3), feito em [Streamlit](https://streamlit.io).
Mostra a produção por hora e por divisão contra a meta, o que está disponível para montar, o Top 10, os pick carts,
os resource batches, a consolidação no putwall, as prioridades e buscas no banco do Manhattan.

![Visão geral](docs/visao-geral.png)

- **Só leitura:** o app nunca escreve no banco do Manhattan (MySQL). Cada conexão abre em `READ ONLY`.
- **Um coletor só:** um coletor roda em segundo plano, lê o banco a cada minuto e grava tudo num SQLite local.
  As telas leem apenas esse SQLite, então abrir várias abas ou computadores não pesa no banco.
- **Não perde o produzido:** uma consulta que volta vazia ou com erro não apaga nem diminui o que já foi gravado.
- **Tema e telas:** claro e escuro, e funciona no computador, no tablet e no celular.

## Sumário

- [Como rodar](#como-rodar)
- [Versão web (React), para muitos acessos](#versão-web-react-para-muitos-acessos)
- [Configuração (.env)](#configuração-env)
- [Telas](#telas)
- [Usando o painel](#usando-o-painel)
- [Turnos](#turnos)
- [Meta](#meta)
- [Persistência](#persistência)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Segurança](#segurança)

## Como rodar

Precisa de **Python 3** (testado no 3.13).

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

## Versão web (React), para muitos acessos

Além do Streamlit, o painel tem uma versão web: o front em **React** (port do site-v2) e uma API em **FastAPI** que lê o
mesmo banco local e usa o mesmo coletor. Ela é a indicada quando várias pessoas olham ao mesmo tempo:

- **Leve para o servidor:** o navegador desenha as telas; o servidor só entrega o JSON que o coletor já calculou.
  No Streamlit, cada pessoa conectada roda o script das telas no servidor a cada 30 s.
- **Cache de 5 s:** o turno e as fotos que todos pedem são montados uma vez a cada 5 s e reaproveitados. Em teste com
  10 pessoas ao mesmo tempo, as respostas saíram em ~10 ms. Qualquer gravação limpa o cache na hora.
- **Mesmo peso no banco:** o Manhattan é lido só pelo coletor, no intervalo escolhido (1, 5 ou 10 min), não importa
  quantas pessoas estejam olhando.

```bat
pip install -r requirements.txt
rodar_web.bat               &rem abre em http://localhost:8000 (PAINEL_PORTA muda a porta)
rodar_web.bat demo          &rem dados de exemplo
```

Para outros computadores da rede: `http://<ip-do-computador>:8000`.

**Junto com o Streamlit:** dá para rodar os dois ao mesmo tempo. Só um coletor lê o banco por pasta de dados (trava em
`dados/coletor.lock`); o outro processo só mostra o que ele gravou. O intervalo escolhido num vale para o outro.

**Front:** o `frontend/dist` (já compilado) vai no repositório, então não precisa do Node para rodar. Para mudar o
front: `cd frontend`, `npm install`, `npm run dev` (com proxy para a API) e `npm run build`.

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

## Telas

| Grupo | Tela | O que mostra |
|---|---|---|
| Painel | Visão geral | Produção do turno por divisão e por hora, meta, disponível × falta para a meta, carrinhos por andar. |
| | Notificações | Situações que pedem ação agora (tarefas paradas, carrinhos antigos, sem tela…). |
| Análise | Ranking Top 10 | Cartaz do Top 10 por divisão, pronto para imprimir. |
| | Análise | Ritmo do turno contra a meta, hora a hora. |
| | Produtividade | Peças por operador em cada hora, com as cores das faixas de produtividade. |
| | Pickers por andar | Quem está bipando em cada andar. |
| | Prioridades | Lista de tarefas colada, conferida no banco a cada 3 min. |
| Ferramentas | Container, Multinível, Endereços, Caixas | Buscas no banco, carrinhos multinível, ocorrências de endereço com foto, estoque de caixas. |
| Monitoramento | Liberadas E-com, Pick cart, BY ORDER, Persona, B2B Assigned | Tarefas liberadas e carrinhos montados, com cada slot e seu planned container. |
| Putwall | Resource batch, Batchs, Consolidação, WRPICK Ready, Rastreio de tote | Batches abertos, totes de cada batch, WRPICK paradas em Ready, onde está cada tote. |
| Configurar | Meta do turno | Meta por divisão e quanto cada hora cobra da meta. |
| Configurar | Conferir efetividade | Confere se o banco tem o ponto do Labor, o tempo-padrão e as bipagens, para a futura visão de efetividade do colaborador. Só leitura. |

![Pick cart](docs/pick-cart.png)

![Batchs](docs/batchs.png)

## Usando o painel

**Barra lateral**
- **Turno:** *Automático* segue o relógio. Também dá para escolher T1, T2 ou T3 para ver o último turno deles.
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

**Pick cart:** cada slot do carrinho tem a sua coluna (Slot 01 a 09), com o tote ou cross reference inteiro.
- `*` marca slot repetido, ausente ou fora do carrinho no banco; o tote vai para o próximo slot livre.
- `✓` marca tote já coletado.
- `⚠` marca planned container fora do padrão.

**Exportar:** as tabelas têm o botão *Exportar CSV (Excel)*.

## Turnos

| Turno | Horas dos dados | Troca de tela |
|---|---|---|
| T1 | 06:00 – 14:59:59 | 06:08 |
| T2 | 15:00 – 21:59:59 | 15:08 |
| T3 | 22:00 – 05:59:59 | 22:08 |

Os 8 minutos de folga valem só para a troca de tela. Os dados de cada turno são exatamente as horas dele, então
a hora 22 é sempre do T3. O Manhattan grava em UTC; o painel mostra no horário local (UTC-3).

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
rodar.bat / rodar_web.bat   sobe o Streamlit (8501) / a versão web (8000)
frontend/               front React (src/) e o compilado (dist/)
paginas/                uma página por tela
  comum.py              barra lateral, cache, tabelas e CSV
painel/
  config.py             .env e parâmetros
  db.py                 conexões (MySQL só leitura e SQLite local)
  models_manhattan.py   tabelas do Manhattan (só leitura)
  models_local.py       tabelas do SQLite local
  manhattan/            consultas ao Manhattan
  servicos/coletor.py   lê o banco e grava o SQLite (mescla, máximo, trava)
  servicos/ciclos.py    histórico das WRPICK e das tarefas em batch
  servicos/estado.py    monta o estado do turno a partir do SQLite
  calculos.py           contas das telas (meta ajustada, disponível, sem tela, carrinhos…)
  servico.py            leitura e gravação das telas
  intervalo.py          intervalo do coletor (1, 5 ou 10 min)
  web/main.py           servidor da versão web: API, front, cache de 5 s
  web/api.py            as rotas /api/* (mesmos contratos do site-v2)
  turno.py              janelas dos turnos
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
