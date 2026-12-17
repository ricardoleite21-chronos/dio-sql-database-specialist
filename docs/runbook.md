# Runbook — validação, performance e recuperação

A execução exige uma instância MySQL 8.4 **dedicada e descartável**, com privilégios para criar/remover schemas e contas temporárias. Nunca aponte o laboratório para produção ou para um servidor que contenha dados sensíveis.

## Operação

O validador cria nomes de schema aleatórios (origem e recuperação), carrega SQL pelo cliente MySQL, executa os testes em PyMySQL, gera JSON e um dump lógico, restaura em outro schema, reconcilia todas as tabelas e objetos e elimina apenas os schemas que criou. Uma falha encerra a execução com erro; o relatório parcial é gravado. O código não elimina bancos de usuário por nome fixo.

## Backup/recovery

A ferramenta nativa usa `mysqldump --single-transaction --routines --triggers --no-tablespaces --set-gtid-purged=OFF --column-statistics=0`. O arquivo não contém instruções CREATE/DROP DATABASE; restauração somente em schema separado. Não execute a evidência em um banco existente. O dump inclui definições com DEFINER do ambiente de teste — em outra instalação, recrie o backup com o próprio usuário autorizado. Não contém contas MySQL globais nem senhas.

Reconciliação: ordena cada tabela pela PK e calcula SHA-256 de todas as colunas e registros; compara número de linhas, views, routines, triggers, índices e constraints. Após restaurar, testa a view, procedure e trigger e verifica que a origem não mudou.

O tempo medido é apenas duração local do dump/restauração, não RPO/RTO industrial. Backup lógico não substitui estratégia de PITR, versionamento, criptografia, binlogs nem recuperação de desastre de produção.

## Concorrência

A procedure inicia e encerra sua própria transação. Invocar a partir de conexão autocommit, nunca dentro de transação externa. Uma chave de pedido única serializa tentativas repetidas. A leitura do pedido e dos itens usa locking read; reserva de estoque faz SELECT FOR UPDATE e atualiza a quantidade atomicamente. Falhas causam rollback, incluindo o registro da trigger. O ambiente testou dois clientes simultâneos (não um benchmark de carga).

Os testes de isolamento com duas conexões demonstram READ COMMITTED e REPEATABLE READ; alterações de teste são compensadas. Uma aplicação real deveria ter timeout, retry com backoff para deadlocks, autenticação, autorização por operação, observabilidade e regras de cancelamento.

## Segurança

A conta temporária tem acesso ao agregado `v_ops_summary` por role, sem SELECT em clientes ou UPDATE em estoque. O teste confirma bloqueio de acesso após REVOKE. As contas e role são removidas ao final. O acesso administrativo existe exclusivamente para provisionar o laboratório. A configuração temporária de teste nativa escutou localmente em TCP, não em rede pública. A implementação usa arquivo de opções privado temporário no cliente MySQL; nunca versiona senha.

Docker Compose expõe a porta no loopback do host; o usuário root remoto é aceito somente no cenário local isolado com senha forte definida pelo operador. Não publicar porta nem reutilizar senha. O SQL do script `07_permissions.sql` é um template de leitura, não comandos com senha de exemplo operacional.

## Performance

A consulta seletiva procura eventos FAILED em 01/02/2025. A primeira execução utiliza o plano sem índice composto; a segunda usa `idx_event_type_time (event_type, occurred_at)`. Resultado ordenado, hash igual. EXPLAIN ANALYZE registra quantidade efetivamente lida. O tempo é uma observação individual, afetada por cache e ambiente; não é promessa de SLA ou ganho geral.
