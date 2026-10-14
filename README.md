# Provedor IA Autônomo — 0.3.0

Projeto independente iniciado do zero. Gateway FastAPI e interface Next.js funcionais em desenvolvimento local. **Não está homologado para clientes pagantes nem publicado na internet.**

## O que funciona e foi executado
- Autenticação Argon2id, sessões expirantes/revogáveis e chaves API com hash.
- Chat OpenAI-compatible não streaming, alias permitido, timeout e failover restrito.
- Saldo inteiro em microBRL, cota de tokens e reserva atômica antes da chamada.
- Idempotência e concorrência: sem saldo negativo nos testes executados.
- Isolamento de chaves/histórico por cliente, revogação e suspensão.
- Interface em português com site, login, chat, consumo, chaves e histórico.
- 50 testes backend; 28 checks HTTP integrados com inferência explicitamente simulada.

- Migrações Alembic versionadas, adoção validada de schema legado e conciliação auditável de reservas.

- Revendedores habilitados pelo operador, subcontas de API, carteira compartilhada, cotas e margem projetada.

## Rodar em desenvolvimento
Pré-requisitos: Python 3.12 e Node.js 20.9+ com npm. Servidores limitados a localhost.

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci --prefix frontend
python scripts/dev.py --simulate
```

Abra http://127.0.0.1:3000. Documentação API: http://127.0.0.1:8000/docs.
`--simulate` retorna texto fixo identificado, sem executar modelo. Sem essa opção, o fornecedor fica desabilitado se não configurado no ambiente. Nenhuma conta ganha créditos automaticamente.

Crédito **somente de desenvolvimento**, sem representar pagamento recebido:

```bash
cd backend
python -m app.manage credit --email seu-email@example.com --microbrl 1000000 --tokens 100000 --reason teste_local
```

A interface exibe o preço fixo por requisição. 1.000.000 microBRL = R$ 1. Cadastro/login feitos pela interface; nenhuma chave é incluída no repositório.

## Reproduzir a validação

```bash
cd backend
python -m pytest -q --junitxml=../docs/test-results.xml
cd ..
npm run build --prefix frontend
npm run typecheck --prefix frontend
python scripts/smoke_local.py
```

O smoke inicia ambos os servidores em portas locais temporárias, cadastra dados fictícios, concede crédito fictício e encerra os processos. O teste utiliza SQLite temporário e não chama fornecedor externo. Não é teste de navegador.

`python scripts/test_postgres.py` é uma ferramenta opcional Linux que requer `pgserver==0.1.4`. **Não passou neste ambiente**, que não permite a preparação do usuário/processo PostgreSQL via mecanismos tentados. Não execute contra um banco existente. Suíte aceita IA_TEST_POSTGRES_URL apenas para servidor de teste descartável: cria schemas isolados.

## Conectar inferência real
Configuração pelo ambiente do operador, nunca pela entrada do cliente:

- `IA_PROVIDER_MODE=compatible`
- `IA_PROVIDER_URLS`: URLs base `/v1`, separadas por vírgula, ordenadas por preferência.
- `IA_PROVIDER_MODEL`: identificador autorizado do modelo.
- `IA_PROVIDER_KEY`: segredo do fornecedor; não compartilhar no chat nem versionar.
- `IA_MODEL_ALIAS=chat-basic`: alias exposto aos clientes.

O adaptador aceita contrato `/chat/completions` e requer usage na resposta. Pode apontar para LiteLLM ou servidor local compatível. Nenhum desses serviços foi instalado/acionado como modelo real nesta entrega. Não configurar endpoint pago antes de autorização e teto de gasto upstream. Endpoints de fallback devem aceitar a mesma credencial/modelo e ter semântica de 429 validada.

## Condições antes de produção
PostgreSQL real testado; migrações homologadas nesse banco e backup/restauração; catálogo/preços/limites do fornecedor homologados; conciliação com evidência real do fornecedor; verificação e recuperação de e-mail; RBAC/MFA administrativo; pagamentos reais em sandbox e produção; limites de borda; auditoria; LGPD e contratos de revenda. `IA_ENVIRONMENT=production` rejeita SQLite e mock, mas isso **não significa aprovação comercial de produção**.

No frontend de produção, configure `FRONTEND_ORIGIN=https://seu-dominio` e `BACKEND_URL` interno. Backend exige HTTPS upstream em produção; um modelo local futuro precisará de configuração própria de rede segura. Dockerfiles/compose estão preparados, mas não foram executados.

Para bancos da versão 0.1.0, a atualização exige backup e adoção explícita do schema. Consulte [migrações e conciliação](docs/reconciliation.md). Nenhuma alteração foi executada na sua pasta local do Windows.

Consulte [revendedores e subcontas](docs/resellers.md) para ativação local e limites operacionais.

## Documentação e evidências
- [Arquitetura e decisões](docs/architecture.md)
- [Estado por fase e bloqueios](docs/roadmap.md)
- [Checkpoint de retomada](docs/CHECKPOINT.md)
- [Relatório verificável](docs/VALIDATION.md)
- [Testes backend](docs/backend-tests.txt) / [JUnit](docs/test-results.xml)
- [Checks HTTP](docs/smoke-results.json)
- [Build frontend](docs/frontend-build.txt)
- [TypeScript](docs/frontend-typecheck.txt)
- [Auditoria npm](docs/npm-audit.json)

GitHub: https://github.com/felipepontocombr/provedor-ia-autonomo — novo repositório privado criado pelo proprietário e acesso da integração verificado. Publicação inicial confirmada no commit remoto 1bbf310. Evoluções 0.2.0/0.3.0 mantêm esse histórico; nenhum outro repositório foi alterado.
