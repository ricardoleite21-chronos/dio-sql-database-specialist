# Modelagem relacional — PartsOps

## Cenário

Marketplace fictício de peças automotivas, com clientes PF/PJ, catálogo de fornecedores, reserva transacional de estoque, pagamentos e entregas. O braço de oficina possui veículos fictícios, equipes, catálogo de serviços e ordens de serviço. Todos os códigos e nomes são sintéticos; não há CPF, CNPJ, placas, endereço ou dados reais de pagamentos.

## Modelo conceitual

```mermaid
erDiagram
  CUSTOMERS ||--o{ SALES_ORDERS : places
  SUPPLIERS ||--o{ PRODUCTS : supplies
  PRODUCTS ||--|| INVENTORY : holds
  SALES_ORDERS ||--o{ ORDER_ITEMS : contains
  PRODUCTS ||--o{ ORDER_ITEMS : references
  SALES_ORDERS ||--o{ PAYMENTS : receives
  SALES_ORDERS ||--o| SHIPMENTS : tracks
  PRODUCTS ||--o{ STOCK_AUDIT : logs
  SALES_ORDERS ||--o{ OPS_EVENTS : emits
  CUSTOMERS ||--o{ VEHICLES : owns
  VEHICLES ||--o{ WORK_ORDERS : services
  SERVICE_TEAMS ||--o{ WORK_ORDERS : executes
  WORK_ORDERS ||--o{ WORK_ORDER_LINES : contains
  SERVICE_CATALOG ||--o{ WORK_ORDER_LINES : defines
```

## Modelo lógico e dicionário resumido

| Tabela | Chave primária | Finalidade |
|---|---|---|
| customers | customer_id | PF/PJ, código de cliente único |
| suppliers | supplier_id | Fornecedor |
| products | product_id | Produto, SKU único, preço atual |
| inventory | product_id (FK) | Quantidade disponível (não negativa) |
| sales_orders | order_id | Pedido e chave de idempotência global |
| order_items | order_id + product_id | Quantidade e preço histórico |
| payments | payment_id | Eventos de pagamento e devolução |
| shipments | shipment_id | Rastreio, relação opcional de 1:1 com pedido |
| stock_audit | audit_id | Antes/depois de alteração de estoque |
| vehicles | vehicle_id | Veículo sintético pertencente ao cliente |
| service_teams | team_id | Equipe e especialidade |
| service_catalog | service_id | Serviços e preço padrão |
| work_orders | work_order_id | OS, equipe, autorização por status e datas |
| work_order_lines | work_order_id + service_id | Serviço e preço histórico |
| ops_events | event_id | Eventos sintéticos de operação e desempenho |

**Normalização:** as tabelas de junção resolvem N:N. Dados do fornecedor não são duplicados no produto; dados de cliente não são replicados no pedido. A quantidade de estoque é separada do catálogo. O preço unitário histórico é mantido nas linhas do pedido/OS para não depender de alterações futuras do preço de catálogo. Views calculam totais em vez de persistir valores derivados. Um cliente PF não possui razão social; PJ a exige. O protótipo não guarda documentos pessoais.

## Decisões

- A procedure de pedido implementa um produto por chamada; o modelo físico admite N itens, mas carrinho multi-item transacional não foi implementado.
- Oferta de estoque é decrementada na confirmação; cancelamento/reembolso de estoque é uma extensão futura. O status CANCELLED está no domínio, mas não há procedure de cancelamento.
- Pagamentos e devoluções são registros sintéticos de fluxo financeiro, não transações de meios de pagamento. O líquido considera PAID menos REFUNDED, sem somar PENDING; não há garantia de que total pago não exceda pedido (regra futura).
- O estoque auditado captura apenas alterações de quantidade, não cada alteração cadastral.
- A OS inclui mão de obra/serviço; consumo de peças da oficina não está integrado ao marketplace.
- A amostra de desempenho contém eventos repetíveis, não logs históricos reais. Não representa estimativa de performance em produção.

## Modelo físico

O DDL executável está em [01_schema.sql](../sql/01_schema.sql), seguido de [views, procedures e trigger](../sql/02_programmability.sql). Todos usam InnoDB com chaves estrangeiras, unicidade, CHECK e montantes DECIMAL.
