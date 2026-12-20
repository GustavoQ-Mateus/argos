# Relatório da spec 0.2.0, parte 1: CARLA e AWS

Situação: em andamento. Os testes T-01 a T-06, as sessões na AWS e os critérios CA-02 a CA-05 ainda não foram executados.

## Decisões tomadas durante a implementação
| Assunto | Decisão |
|---|---|
| Alerta de orçamento | O `argos-monthly` não tem filtro, então já cobre a conta inteira |
| Alerta por projeto, pedido na seção 11 do `AGENTS.md` | Depende de ativar a tag `project` em Billing e fica para uma próxima spec |
| Monitor de anomalia de custo | Criado pelo autor no console, como proteção da conta. Está nos pré-requisitos do runbook |
| Conta esperada, seção 7 do `AGENTS.md` | `ARGOS_AWS_ACCOUNT_ID` no `.env`, conferida pelo `argos cloud`, e `allowed_account_ids` nas duas raízes do Terraform. Os programas que rodam na máquina ficam de fora |
