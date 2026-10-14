# Checkpoint — Provedor IA Autônomo 0.1.0

## Estado
Primeira implementação independente concluída para desenvolvimento local. Fase 0 técnica com arquivos e documentação; repositório GitHub privado criado e acesso liberado; publicação inicial preparada. Fases 1/2/3 possuem entregas parciais verificadas. Demais fases não concluídas. Não apto a receber clientes pagantes.

## Arquivos
backend/app: config, modelos SQLAlchemy, autenticação, adaptador upstream, gateway, limite de corpo e CLI de operador.
backend/tests: 17 testes. frontend/app: Next.js App Router, proxy com cookie HttpOnly e página comercial/painel.
scripts: inicialização local, smoke HTTP e tentativa reproduzível de PostgreSQL temporário.
infra: Dockerfile backend e compose PostgreSQL de desenvolvimento, não executados.
docs: decisões, fases, resultados JUnit/HTTP/build/typecheck/audit e limitações.

## Evidências
17 testes backend PASS; 15 checks HTTP PASS; Next.js build e TypeScript PASS; auditoria npm produção sem vulnerabilidades conhecidas retornadas.
Banco utilizado nos testes: SQLite temporário. Inferência: mock explícito. Tentativas de PostgreSQL: bloqueadas na preparação do processo. Nenhum pagamento, fornecedor pago, infraestrutura paga ou produção acionados.

## GitHub
Conta verificada: felipepontocombr. Repositório novo: https://github.com/felipepontocombr/provedor-ia-autonomo, privado, com acesso push confirmado. O proprietário resolveu a criação e concedeu acesso. Publicação inicial via API preserva o commit inicial do README (7692ff92593b27453a33729bb76b5f9c7347cff1) como pai. Fonte original local: d18a39f. Verificar branch e hashes dos arquivos após publicação. Não alterar outros repositórios.

## Retomada exata
“Retome o projeto do arquivo provedor-ia-autonomo-v0.1.0.zip. Leia README.md, docs/CHECKPOINT.md, docs/VALIDATION.md e docs/roadmap.md. Preserve a independência do projeto e não altere repositórios existentes. Verifique primeiro o HEAD do novo repositório privado felipepontocombr/provedor-ia-autonomo e preserve o histórico remoto. Valide PostgreSQL em ambiente descartável compatível, depois implemente migrações e conciliação de reservas. Não declare inferência real, pagamentos nem produção aprovados sem executar os respectivos testes. Não contrate serviços nem compre tokens.”

## Dados externos futuros
Fornecedor autorizado e segredos em mecanismo seguro; conta/processador de pagamento com sandbox; domínio exato e acesso DNS; direitos de revenda; capacidade de computação. Não pedir nem colocar segredos em arquivos versionados.
