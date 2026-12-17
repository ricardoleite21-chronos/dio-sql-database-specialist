# Avaliação de qualidade — 17/12/2026

Validação executada em **MySQL Community 8.4.13 (InnoDB)** e Python 3.12, usando o servidor nativo, não SQLite, MariaDB ou emulador. Servidor dedicado e temporário em loopback, encerrado ao final, com dados sintéticos. Fixamos o problema de socket Unix com configuração TCP local e usamos E/S não nativa porque o ambiente é restrito; isso limita comparações de desempenho de infraestrutura.

| Critério | Resultado | Evidência |
|---|---|---|
| Verificações funcionais SQL e integração | 36/36 aprovadas | [JSON](../evidence/native-validation.json) |
| Pytest | 9/9 aprovados; inclui um teste nativo end-to-end independente | [Log](../evidence/pytest-report.txt) |
| Ruff | Aprovado | [Log](../evidence/lint-report.txt) |
| Modelo físico, PF/PJ, FK e CHECK | 15 tabelas InnoDB, constraints testadas | [JSON](../evidence/native-validation.json) |
| DDL/DML, consultas, views e SQL dinâmico | 12 consultas + CRUD e procedures aprovados | [Consultas](../evidence/query-results.json) |
| Concorrência e prevenção de estoque negativo | 1 sucesso, 1 recusa; saldo 1 | [JSON](../evidence/native-validation.json) |
| Idempotência simultânea e rollback | Chave única e desconto único; auditoria revertida com transação | [JSON](../evidence/native-validation.json) |
| READ COMMITTED e REPEATABLE READ | Ambas as semânticas comprovadas em duas conexões | [JSON](../evidence/native-validation.json) |
| Segurança | Role de leitura de view, bloqueios e REVOKE verificados | [JSON](../evidence/native-validation.json) |
| Performance | 50.000 → 7 linhas lidas; 7 resultados idênticos | [EXPLAIN](../evidence/query-plans.json) |
| Backup nativo | Dump MySQL de 2.713.596 bytes, SHA-256 conferido | [Dump gzip](../evidence/native-backup.sql.gz) |
| Recovery | 15 tabelas; 50.065 registros com hashes idênticos; objetos comparados | [Reconciliação](../evidence/restore-reconciliation.json) |
| Objetos restaurados | 3 views, 2 procedures, 1 trigger; índice e constraints presentes | [JSON](../evidence/native-validation.json) |
| Integridade após restore | View/routines/trigger restabelecidos e origem inalterada | [JSON](../evidence/native-validation.json) |
| Docker Compose | YAML validado estaticamente; runtime não executado | [Compose](../compose.yaml) |
| GitHub Actions | Workflow configurado (não rodado no GitHub nesta entrega) | [CI](../.github/workflows/ci.yml) |

## Medição pontual

- Backup: 0.0854 segundos; restauração: 0.8453 segundos.
- EXPLAIN ANALYZE registrou as linhas reais de entrada no operador de leitura: 50.000 no scan do índice primário e 7 no range scan do índice composto. Redução observada de 99,986% em linhas lidas (1 − 7/50.000).
- O resultado das consultas é idêntico por comparação direta das tuplas ordenadas e SHA-256. Os tempos são uma observação no ambiente local, não representam garantia de performance ou SLA.

## Limites

O laboratório não é um sistema de produção: não utiliza dados reais, não executa MySQL em cluster, réplica, failover ou cloud, não valida recuperação point-in-time nem desempenho em grande escala, não implementa todas as regras de pagamento/cancelamento de um marketplace. A cobertura de código não foi medida. As 36 verificações de integração são asserções documentadas do script de validação; os 9 testes Pytest são contagem separada (8 casos unitários e 1 integração de ponta a ponta, que repete as verificações nativas). Não somar os dois números como testes independentes. Docker e GitHub Actions ainda devem ser executados no ambiente alvo. Certificado preservado; o titular deve conferir se deseja disponibilizá-lo publicamente.
