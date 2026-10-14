# Arquitetura e decisões — 0.3.0

## Escopo inicial
Projeto independente criado do zero. Nenhum repositório existente foi modificado.
As nove funções solicitadas são responsabilidades deste fluxo de trabalho, não processos independentes.

Next.js → proxy de rotas permitidas → FastAPI → livro financeiro SQL → adaptador OpenAI-compatible → fornecedor autorizado.

## ADR 001 — Gateway mínimo próprio, substituível por LiteLLM
Alternativa open source implementada neste repositório. O primeiro contrato é estritamente limitado a texto não streaming, um alias de modelo e endpoints upstream compatíveis. Evita dependências e configuração de um proxy adicional na primeira execução. O adaptador pode apontar para LiteLLM, Ollama ou outro servidor compatível. Não há integração nativa validada com fornecedores proprietários.
A evolução recomendada é LiteLLM para catálogo, roteamento por custo/latência e fornecedores heterogêneos; o livro financeiro da aplicação permanece separado. Configurar um orçamento em proxy não substitui persistência e reserva financeira. Referência: https://docs.litellm.ai/docs/proxy/docker_quick_start

## ADR 002 — PostgreSQL de produção; SQLite em desenvolvimento
SQLAlchemy com psycopg para PostgreSQL. Configuração de produção rejeita SQLite. SQLite foi efetivamente testado. Tentativas de PostgreSQL temporário falharam na preparação do processo sem privilégios: criação de usuário indisponível e chown com EINVAL. Nenhuma aprovação PostgreSQL é declarada. O script opcional permite retomar em Linux compatível; pgserver não é dependência de produção.
Startup não cria tabelas. `app.manage init-db` só funciona em desenvolvimento e usa migrações; upgrade explícito por `app.manage migrate`. Alembic com revisões 0001/0002, testadas em SQLite e compiladas offline para PostgreSQL. Execução PostgreSQL e RLS ainda pendentes. O isolamento atual ocorre por filtros de tenant na aplicação, com testes de acesso cruzado.

## ADR 003 — Preço fixo por requisição
1 BRL = 1.000.000 microBRL. Valores inteiros, sem floats monetários.
A conta nova começa com saldo e tokens zero. Um UPDATE condicional atômico reserva saldo e cota antes da chamada. A reserva e o registro idempotente estão na mesma transação. UNIQUE(tenant_id, idem) impede duplicatas, inclusive concorrentes.
O preço é comercial fixo por chamada, não medição do custo real do fornecedor. Deve ser calibrado por modelo, margem e contrato antes de venda. A cota usa bytes UTF-8 + margem de envelope; não substitui tokenizador específico validado. Não há garantia de teto de gasto upstream sem limites e preços homologados no fornecedor.
429 permite failover sequencial entre endpoints configurados do mesmo modelo. 4xx conhecidos rejeitados liberam reserva. Timeout, 5xx, resposta malformada ou uso acima da reserva mantêm saldo e tokens reservados, com estado uncertain. Nenhum retry automático nesses casos. Queda de processo pode deixar pending: a ferramenta local de conciliação exige decisão do operador, hash da evidência e atualização financeira única; não libera reservas por idade. Ver docs/reconciliation.md.

## ADR 004 — Autenticação e dados
Argon2id para senhas. Tokens aleatórios de 256 bits, somente SHA-256 persistido. Sessão com expiração e revogação. Cookie HttpOnly/SameSite=Strict na interface; Secure em produção. FRONTEND_ORIGIN obrigatória para mutações de produção. Chaves API não podem criar outras chaves; login é necessário.
Limite de corpo recebido 32 KiB e limites por mensagem. Limites financeiros e de chamadas são persistentes por conta, incluindo múltiplas instâncias. Tentativas de autenticação limitadas por IP direto; proxy confiável e proteção de borda ainda pendentes. Nenhuma senha, chave, prompt ou resposta é gravada no histórico. Histórico contém metadados. Não há endpoint público administrativo nem de concessão de créditos.

## ADR 005 — Desenvolvimento sem custo contratado
Sem compra de tokens, contratação ou implantação pública. Simulação é identificada na resposta e vedada em produção. Inferência real exige fornecedor autorizado e credenciais, ou modelo local com licença e hardware adequados. Modelo local tem custo de computação/energia e não representa capacidade ilimitada.
Redis adiado: os limites atuais usam SQL. Vídeos ficam após homologação do gateway e exigem fila com workers, orçamento por job e limites de GPU.

## Referências técnicas consultadas
- https://nextjs.org/docs/app/api-reference/file-conventions/route
- https://nextjs.org/docs/app/api-reference/functions/next-request
- https://github.com/ollama/ollama/blob/main/docs/api/openai-compatibility.mdx
- https://www.postgresql.org/docs/current/app-initdb.html
- https://github.com/orm011/pgserver

## ADR 006 — Migrações e conciliação controladas
Revisões congeladas, sem importar o modelo atual no código da revisão inicial. Banco não versionado é recusado, salvo adoção explícita de schema legado verificado. Novo schema acrescenta auditoria com UNIQUE(request_id), CHECKs e FKs. SQLite agora ativa foreign_keys=ON em cada conexão. A conciliação usa compare-and-set de estado na transação financeira; o gateway também exige estado pending antes de liquidar/rejeitar. Evidência é fornecida pelo operador; integração automática e identidade administrativa forte ainda pendentes.

## ADR 007 — Revenda de um nível com carteira compartilhada
Reseller habilitado somente pelo operador local; API de gestão exige sessão principal e papel atual ativo. Subconta de API com orçamento autorizado separado da carteira principal. Reserva atômica em ambas as contas e limite agregado da carteira. RequestFunding guarda carteira e preço base originais, preservando conciliação quando preços mudam. Relatórios mostram somente margem projetada, não lucro/recebimento verificado. Ver docs/resellers.md. Migração 0003 somente acrescenta tabelas.
