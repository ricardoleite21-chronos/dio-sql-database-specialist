<div align="center">

# PartsOps — DatabaseOps Lab

**SQL Database Specialist · MySQL · Data Reliability**

Laboratório de modelagem relacional, administração, performance, segurança, concorrência e recuperação de bancos de dados.

[![DIO](https://img.shields.io/badge/DIO-Formação%20SQL%2072h-5B2C91?style=flat-square)](docs/certificates/certificate-dio.pdf)
[![MySQL](https://img.shields.io/badge/MySQL-8.4.13-4479A1?style=flat-square&logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![SQL](https://img.shields.io/badge/SQL-InnoDB-00758F?style=flat-square)](sql/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat-square&logo=docker&logoColor=white)](compose.yaml)
[![Quality](https://img.shields.io/badge/Native%20checks-36%2F36-16803D?style=flat-square)](evidence/native-validation.json)
[![Pytest](https://img.shields.io/badge/Pytest-9%20passed-16803D?style=flat-square)](evidence/pytest-report.txt)
[![Ruff](https://img.shields.io/badge/Ruff-Passed-D7FF64?style=flat-square&logo=ruff)](evidence/lint-report.txt)
[![MIT](https://img.shields.io/badge/License-MIT-2EA44F?style=flat-square)](LICENSE)

</div>

## Visão geral

O PartsOps é um laboratório educacional de um **marketplace de peças automotivas e gestão de ordens de serviço**, com foco na administração confiável de bases MySQL. Sua finalidade é demonstrar, com execução reproduzível, competências de modelagem e SQL, correção transacional sob concorrência, segurança, diagnóstico de consultas, backup e recovery.

Ao contrário de um repositório apenas de exercícios SQL, este laboratório provisiona dois schemas temporários, executa o modelo e a carga, simula operações concorrentes, verifica privilégios com uma conta real, mede planos de execução, realiza backup nativo e restaura os dados em outra base. Nenhum dado de cliente, empresa ou trabalho real é utilizado.

## Certificação

| Informação | Descrição |
|---|---|
| Titular | Ricardo Oliveira Junqueira Leite |
| Instituição | Digital Innovation One (DIO) |
| Formação | SQL Database Specialist |
| Conclusão | 14/01/2023 |
| Carga horária | 72 horas |
| Código | F09233D1 |

[Certificado original (PDF)](docs/certificates/certificate-dio.pdf) · [Matriz de rastreabilidade](docs/course-alignment.md)

A formação tem cinco módulos; este projeto foi reconstruído em dezembro de 2026, com assistência de IA e aprofundamentos de engenharia, e não é uma alegação de que estes arquivos foram entregues em 2023. A distribuição histórica exata de horas por aula não foi localizada.

## Competências demonstradas

| Módulo | Implementação |
|---|---|
| 1. Fundamentos de banco de dados | InnoDB, arquitetura relacional, DDL, constraints, integridade referencial |
| 2. Modelo entidade-relacionamento | Marketplace e oficina, normalização, chaves e cardinalidades |
| 3. Linguagem SQL | CRUD, joins, agregações, subconsultas, CTE e window functions |
| 4. Técnicas avançadas | Views, índices compostos, EXPLAIN ANALYZE, procedures, SQL dinâmico com allowlist, trigger, RBAC |
| 5. Transações e gerenciamento | ACID, SAVEPOINT, rollback, transações concorrentes, níveis de isolamento, backup/recovery |
| Complemento de engenharia | PyMySQL, pytest, Ruff, Docker Compose, GitHub Actions e evidências de reconciliação |

## Arquitetura

```mermaid
flowchart LR
  A[SQL DDL e dados sintéticos] --> B[(MySQL 8.4 / InnoDB)]
  C[Pedidos e estoque] --> D[Procedure e locking reads]
  D --> B
  B --> E[Trigger de auditoria]
  B --> F[Views financeiras e operacionais]
  B --> G[EXPLAIN antes e depois do índice]
  B --> H[mysqldump nativo]
  H --> I[(Schema de recuperação)]
  B --> J[Hash SHA-256 por tabela]
  I --> J
  J --> K[Relatório de reconciliação]
```

[Modelo ER, lógico, físico e dicionário de dados](docs/data-model.md)

## Evidências reais

### Otimização de consulta

![Linhas lidas antes e depois do índice composto, medidas no MySQL](docs/assets/index-performance.png)

Com 50.000 eventos sintéticos, a consulta seletiva inicialmente percorreu o índice primário completo (50.000 linhas lidas). Após aplicar `idx_event_type_time`, o otimizador escolheu uma leitura por intervalo de 7 linhas. Os 7 resultados foram idênticos. O gráfico mostra linhas efetivamente lidas, não estimativas de produção. [Planos completos](evidence/query-plans.json).

### Integridade operacional

| Verificação | Resultado local |
|---|---|
| MySQL Community Server | 8.4.13 / InnoDB |
| Checks SQL e de integração | 36/36 aprovados |
| Pytest | 9/9 testes aprovados, incluindo teste nativo completo |
| Tabelas restauradas | 15/15, igualdade de hashes |
| Registros reconciliados | 50.065 |
| Concorrência com estoque de 5 | 1 pedido confirmado (4 unidades), 1 bloqueado; saldo 1 |
| Idempotência concorrente de pedido | Dois clientes recebem o mesmo ID, estoque descontado uma só vez |
| READ COMMITTED / REPEATABLE READ | Comportamento comprovado em duas conexões |
| Permissões | SELECT agregado permitido; leitura de tabela, UPDATE e acesso após REVOKE bloqueados |
| Backup recovery | Dados, constraints, views, índices, procedures e trigger restaurados |

- [Relatório nativo](evidence/native-validation.json)
- [Resultados de 12 consultas analíticas](evidence/query-results.json)
- [Reconciliação após backup e recovery](evidence/restore-reconciliation.json)
- [Dump lógico sintético compactado](evidence/native-backup.sql.gz)
- [Avaliação técnica e limites](docs/quality.md)

## Executar

### Pré-requisitos

Python 3.12+, MySQL Community Server 8.4, clientes oficiais `mysql` e `mysqldump` disponíveis no PATH, ou definidos em `MYSQL_CLIENT` e `MYSQLDUMP`. O servidor deve ser **dedicado e descartável**. Não execute com credenciais de produção. O validador cria e apaga apenas schemas e contas temporários exclusivos.

### Instalar dependências

```bash
python -m venv .venv
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
```

### Opção A — MySQL via Docker (configuração preparada)

Copie `.env.example` para `.env` e troque a senha de exemplo por uma senha forte. A porta é publicada no loopback local.

```bash
docker compose up -d mysql
docker compose ps
```

Defina a senha do servidor na sessão de terminal. O validador não lê automaticamente o arquivo Compose `.env`.

```bash
export MYSQL_HOST=127.0.0.1
export MYSQL_PORT=3306
export MYSQL_USER=root
read -rs -p "Senha MySQL: " MYSQL_PASSWORD; export MYSQL_PASSWORD; echo
python -m scripts.validate --output output --events 50000
```

No Windows PowerShell, configure `$env:MYSQL_HOST`, `$env:MYSQL_PORT`, `$env:MYSQL_USER` e `$env:MYSQL_PASSWORD` na sessão (não versione a senha). Os clientes MySQL oficiais precisam estar instalados no host, mesmo quando o servidor estiver em um container.

```bash
docker compose down
```

Esse comando preserva o volume. A rotina de validação não exige dados preexistentes. Após mudar a senha no `.env`, lembre-se de que ela só altera a inicialização de um volume novo; não remova um volume com dados importantes.

### Opção B — MySQL nativo

Inicie um servidor MySQL 8.4 próprio e dedicado, configure as mesmas variáveis e rode o validador. O servidor nativo usado durante a preparação foi MySQL Community 8.4.13, em um diretório isolado com conexão exclusivamente TCP local.

### Testes

```bash
python -m pytest -q
# Ativar integração (servidor MySQL e clientes acessíveis)
PARTSOPS_NATIVE_TEST=1 python -m pytest -q
ruff check .
ruff format --check .
```

No PowerShell, use `$env:PARTSOPS_NATIVE_TEST = "1"` antes do pytest. Sem essa variável, os oito casos unitários executam e a integração é ignorada de propósito.

### Modo manual (cliente MySQL Workbench/CLI)

Crie um schema vazio exclusivo e selecione-o. Execute na ordem:

1. `sql/01_schema.sql` — DDL.
2. `sql/02_programmability.sql` — views, procedures e trigger.
3. `sql/03_seed.sql` — dados demonstrativos.
4. `sql/04_queries.sql` — consultas (a view de eventos estará vazia sem a carga).
5. `sql/05_index.sql` — índice de operação (aplique após capturar o plano inicial; o validador cria a carga).
6. `sql/06_transactions.sql` e `sql/08_crud.sql` — exemplos reversíveis.
7. `sql/07_permissions.sql` — template comentado de privilégios; a validação automatizada aplica o teste de role com credenciais aleatórias.

Não execute o arquivo de backup sobre a base original. Confira o [runbook](docs/runbook.md).

## Estrutura

```text
.
├── sql/                     # DDL, seed, consultas, views, routines e transações
├── scripts/                 # Validação e clientes MySQL
├── tests/                   # Testes unitários e integração opt-in
├── docs/                    # Certificação, arquitetura, matriz, runbook
├── evidence/                # Resultados reais, plano, backup e reconciliação
├── .github/workflows/ci.yml  # CI configurada com serviço MySQL
├── compose.yaml
├── requirements.txt
└── requirements-dev.txt
```

## Limites e qualidade

A execução local foi nativa; Docker Compose e GitHub Actions estão configurados, mas não foram executados remotamente nesta entrega. O benchmark é ilustrativo, sem garantia de desempenho de produção, e o backup é lógico, não PITR. Não há auditoria completa de dependências, TLS de produção, cancelamento de estoque, pagamentos reais ou processamento de dados pessoais.

O código é original, elaborado para o laboratório sem copiar os repositórios consultados. A licença [MIT](LICENSE) aplica-se apenas ao código do projeto; o certificado e marcas de terceiros não são abrangidos. Recomenda-se ao titular revisar o certificado e a licença antes de publicação.
