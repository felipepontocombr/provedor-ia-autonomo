# Checkpoint — Provedor IA Autônomo 0.3.0

## Estado
Repositório privado felipepontocombr/provedor-ia-autonomo. Base publicada em 1bbf310, versão 0.2.0 publicada em 48acafd. Evolução 0.3.0 acrescenta revendedores/subcontas e painel correspondente. Código de desenvolvimento funcional; não homologado para clientes pagantes.

## Implementação nova
Reseller ativado somente por CLI local de operador. Gestão exige sessão de login principal com papel ativo, nunca chave API ou autoativação. Subcontas de API com saldo autorizado separado da carteira principal, um nível, até 1000 por revendedor. Painel Next.js: criar, listar cotas, suspender/reativar, trocar chave e relatório de margem projetada.
Reserva financeira em duas contas na mesma transação. Limite agregado da carteira, vínculos de funding por solicitação e preço original preservado. Falhas e conciliação devolvem os valores corretos em ambas as contas. Conta principal suspensa ou reseller desabilitado bloqueia subcontas. Dados isolados, sem compartilhamento de chaves/histórico de terceiros. Margem projetada não significa pagamento ou lucro real.

## Migrações
0001_initial, 0002_reconciliation, 0003_resellers. Upgrade explícito, sem alterações no startup. Schema legado sem versão continua recusado por padrão; adoção só de 0.1.0 verificado e após backup. Atualização de 0.2.0 preserva reservas antigas sem funding, conciliadas como carteira própria. SQLite ativa FKs. SQL PostgreSQL compilado offline, não executado.

## Evidências
50 testes backend PASS; docs/backend-tests.txt/test-results.xml.
28 checks HTTP locais PASS; docs/smoke-results.json.
Next.js build e TypeScript PASS reexecutados com painel de revendedor.
Auditoria npm sem vulnerabilidades conhecidas no relatório anterior; dependências frontend não alteradas nesta evolução.
Inferência mock/interceptada; nenhum modelo real, pagamento, infraestrutura paga ou produção acionados. Nenhuma alteração feita na pasta extraída do Windows do usuário.

## Bloqueios e limites
PostgreSQL real indisponível neste ambiente; não contornar restrições de usuário/permissão. Sem RLS/homologação concorrente nesse banco. CLI de operador depende de acesso local ao banco, sem MFA web. Sem login individual de subconta, cobrança/assinaturas, white-label ou lucro verificado. Preços internos e cota estimada não substituem teto/custos upstream homologados.
Sem credenciais seguras de inferência/pagamentos ou domínio exato/DNS informado. Não contratar nem comprar tokens.

## Próximas tarefas
1. Reforçar administração e recuperação/verificação de contas com mecanismos locais testáveis.
2. Observabilidade, auditoria de dependências Python, backups/restauração e testes de navegador.
3. Homologar PostgreSQL real e concorrência/migrações quando houver ambiente compatível.
4. Integrar catálogo/preços/tokenizadores e processador autorizado em sandbox, sem transações reais.

## Retomada
“Continue pelo HEAD do repositório privado felipepontocombr/provedor-ia-autonomo. Leia README.md, docs/CHECKPOINT.md, docs/roadmap.md e docs/resellers.md. Preserve histórico e isolamento dos clientes. Avance autonomamente nos itens locais testáveis. Não assuma sincronização da pasta do Windows. Só declare PostgreSQL, fornecedor real, pagamentos ou produção aprovados após executar suas validações. Não compre serviços ou tokens.”
