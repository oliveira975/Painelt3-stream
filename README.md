# Painel T3 · Streamlit

Painel do turno do mezanino (T1, T2 e T3) em Streamlit: produção por hora e por divisão contra a meta,
o que está disponível para montar, Top 10, sem tela, pick carts, resource batches, consolidação no putwall,
prioridades e buscas no banco.

O app **só lê** o banco do Manhattan (MySQL, sessão `READ ONLY`). Um coletor roda em segundo plano dentro do
processo do Streamlit: a cada minuto lê o banco e grava num SQLite local (`dados/painel.db`). As páginas leem só
o que está gravado, então abrir várias abas não pesa no banco.

## Como rodar

```bat
pip install -r requirements.txt
copy .env.example .env      &rem preencha os dados do banco
rodar.bat                   &rem http://localhost:8501
```

Sem acesso ao banco, o modo demo gera dados de exemplo:

```bat
rodar_demo.bat              &rem http://localhost:8502
```

## Telas

| Grupo | Telas |
|---|---|
| Painel | Visão geral, Notificações |
| Análise | Ranking Top 10 (cartaz), Análise, Produtividade, Pickers por andar, Prioridades |
| Ferramentas | Buscar container, Multinível, Endereços, Caixas |
| Monitoramento | Liberadas E-com, Pick cart, BY ORDER, Persona, B2B Assigned |
| Putwall | Resource batch, Batchs, Consolidação, WRPICK Ready, Rastreio de tote |
| Configurar | Meta do turno (por divisão e % por hora) |

Na barra lateral: o turno mostrado (automático pelo relógio, ou T1/T2/T3), o estado do coletor e o botão
"Ler o banco agora".

## Turnos

| Turno | Dados | Troca de tela |
|---|---|---|
| T1 | 06:00 – 14:59:59 | 06:08 |
| T2 | 15:00 – 21:59:59 | 15:08 |
| T3 | 22:00 – 05:59:59 | 22:08 |

Os 8 minutos de folga valem só para a troca de tela; os dados de cada turno são exatamente as horas dele.

## Persistência

O que o coletor grava nunca é apagado nem diminuído por uma leitura ruim:

- produção por hora, peças por operador/hora, blocos de 30 min e último bip são **mesclados**: chave nova entra,
  chave existente fica com o **maior** valor (uma consulta que volta vazia ou menor não zera o produzido);
- se a consulta de produção falha, o valor anterior é mantido e o erro aparece na barra lateral;
- o banco local fica sempre em `dados/` (caminho absoluto), então reiniciar o app mostra o que já foi gravado;
- o histórico das WRPICK (Ready → Held → Ready) e das tarefas novas em batch fica em `dados/ciclos.json`.

## Estrutura

```
app.py                 navegação e inicialização (coletor e histórico, uma vez por processo)
paginas/               uma página por tela (comum.py: barra lateral, cache e tabelas)
painel/config.py       .env e parâmetros
painel/db.py           conexões (MySQL só leitura e SQLite local)
painel/manhattan/      consultas ao Manhattan
painel/servicos/       coletor (grava o SQLite) e ciclos (histórico das WRPICK)
painel/calculos.py     contas das telas (meta ajustada, disponível, sem tela, carrinhos…)
painel/servico.py      leitura e gravação das telas no SQLite local
static/cartaz.html     cartaz do Ranking Top 10
```

## Segurança

- O `.env` (senha do banco), certificados (`*.pem`, `certs/`) e a pasta `dados/` estão no `.gitignore`.
- Use um usuário do MySQL só com `SELECT`; o app ainda abre cada conexão em `SET SESSION TRANSACTION READ ONLY`.
