# Revendedores e subcontas — 0.3.0

## Modelo de acesso

Papéis definidos no servidor: customer, reseller e subaccount. Cadastro público não aceita role nem permite autoativação. Somente o operador com acesso local ao banco pode habilitar uma conta principal como revendedor:

```bash
cd backend
python -m app.manage enable-reseller --email EMAIL_DA_CONTA --markup-bps 2000
```

2000 pontos-base = acréscimo de 20% ao preço base. Intervalo permitido: 0 a 50000. O comando registra lançamento de auditoria com valor zero e não movimenta saldo. Não comprova direito contratual de revenda, recebimento ou aprovação comercial.

A ativação atual é por CLI e acesso operacional ao banco, sem MFA/RBAC de administrador web. Isso não deve ser exposto aos clientes. A sessão de login da conta principal pode gerenciar suas subcontas; uma chave API principal não tem essa permissão. Subcontas são de API, sem login individual ou painel próprio nesta etapa. Não há revenda aninhada.

## Gestão

O painel Next.js de contas habilitadas permite criar subcontas de API, ver cotas disponíveis, suspender/reativar, trocar chaves e consultar margem projetada. Troca de chave revoga todas as chaves API anteriores daquela subconta. As chaves aparecem somente uma vez e só o hash é persistido.

API documentada no OpenAPI:

- GET/POST /reseller/subaccounts
- PATCH /reseller/subaccounts/{id}: cota disponível em microBRL, tokens e suspensão.
- POST /reseller/subaccounts/{id}/keys: rotação da chave.
- GET /reseller/report: metadados agregados de solicitações concluídas.

Alterar cota define o **novo valor disponível**, não um orçamento vitalício nem um limite mensal. Reservas anteriores continuam vinculadas ao pedido original; liberações futuras podem devolver a cota previamente reservada. Isso deve ser considerado ao alterar limites durante processamento. Ajustes são registrados no livro da subconta, incluindo identificador da sessão de gerenciamento e valores de tokens/suspensão. Criação limitada a 1000 subcontas por revendedor, serializada pela carteira principal; listagem retorna no máximo 1000.

## Carteira compartilhada e margens

A carteira do revendedor guarda saldo/cota principais. A subconta guarda um limite autorizado de consumo separado, não dinheiro recebido. Criar ou ampliar a cota de uma subconta não aumenta o saldo da carteira.

Antes da chamada, uma única transação reserva:

1. Preço com acréscimo e tokens na cota da subconta.
2. Preço base e tokens na carteira do revendedor.
3. Limite de requisições da subconta e limite agregado da carteira.
4. Solicitação idempotente e vínculo permanente à carteira financiadora.

Exemplo: preço base R$ 0,01 e acréscimo de 20% → R$ 0,012 reservado na cota da subconta, R$ 0,01 debitado da carteira e R$ 0,002 de margem projetada. O preço base é tarifa interna fixa, **não custo real verificado do fornecedor**.

Falha explícita devolve os dois valores e as duas cotas de tokens. Timeout mantém ambas as reservas. Conciliação local libera exatamente os valores originais, mesmo se o acréscimo mudar depois. Uma solicitação direta da conta principal debita a carteira uma única vez. Solicitações legadas sem vínculo request_funding preservam o comportamento de carteira própria.

Suspender a conta principal ou desabilitar o papel de revendedor bloqueia todas as subcontas. Suspender uma subconta bloqueia somente ela. Clientes não recebem acesso às chaves, saldos, solicitações ou relatórios de outro revendedor/subconta.

## Limitações de homologação

Testes executados em SQLite, com inferência simulada ou interceptada. PostgreSQL real e concorrência nesse servidor continuam pendentes. Relatórios somam somente completed/reconciled_charged; não incluem lucro realizado, cobrança de clientes ou extrato de fornecedor. Campos payments_received_verified e upstream_cost_verified retornam false.

Sem white-label, revenda em múltiplos níveis, assinatura/recebimento, MFA administrativo ou login próprio de subconta. RLS, limites de carga e testes completos de navegador ainda pendentes. A interface foi compilada e os fluxos de API/proxy foram exercitados por HTTP local; isso não substitui testes de interação de navegador.
