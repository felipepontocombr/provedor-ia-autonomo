# Relatório de validação — 14/10/2026 UTC

## Resultados executados

| Verificação | Resultado | Evidência |
|---|---|---|
| Backend FastAPI em SQLite | 50 aprovados; 1 aviso de depreciação do TestClient | backend-tests.txt e test-results.xml |
| Compilação Next.js | PASS | frontend-build.txt |
| TypeScript | PASS | frontend-typecheck.txt |
| Integração HTTP local frontend/backend | 28 checks aprovados | smoke-results.json |
| npm audit de dependências de produção | 0 vulnerabilidades conhecidas retornadas | npm-audit.json |
| PostgreSQL real | BLOQUEADO antes de executar a suíte | preparação do servidor falhou; não há JUnit PostgreSQL aprovado |
| Inferência em modelo real | NÃO EXECUTADA | nenhuma chave/modelo fornecido |
| GitHub remoto | REPOSITÓRIO PRIVADO ACESSÍVEL | proprietário criou o repositório; integração confirmou visibility=private e push=true; commit inicial publicado e conferido: 1bbf310 |
| Pagamentos / domínio público | NÃO EXECUTADOS | integrações e credenciais pendentes |

Os testes de contrato upstream usam httpx.MockTransport. O teste HTTP usa processos reais de Next.js/FastAPI, mas resposta de IA simulada. Não mede qualidade de modelo nem conectividade de fornecedor externo.

## Cobertura relevante
Autenticação e hashes; credenciais expiradas/revogadas; API key sem permissão de criar chaves; cliente sem saldo/cota; saldo exato sob 8 solicitações concorrentes; idempotência concorrente; isolamento entre contas; suspensão; limites de chamadas/entrada/saída/corpo; falha explícita reembolsada; timeout sem reenvio/reserva preservada; failover após 429; usage ausente com reserva preservada; configuração de produção falhando de forma fechada.

## Falhas encontradas e tratamento
1. Cliente de teste HTTP herdava proxy SOCKS sem dependência: corrigido para conexão direta exclusivamente a localhost; smoke reexecutado.
2. Comparação de origem pelo nextUrl não correspondia à origem servida: substituída por FRONTEND_ORIGIN explícita, obrigatória em mutações de produção; smoke passou e continua rejeitando origem ausente.
3. pgserver tentava criar usuário do sistema indisponível. Alternativa sem criação de usuário também foi bloqueada por chown com EINVAL. Não houve tentativa de contornar autorização; script e bloqueio documentados para ambiente compatível.
4. Aviso de depreciação httpx/TestClient permanece. Não é falha de teste; revisar mudança para transporte recomendado antes de atualizar dependências novamente.

## Limites práticos
Migrações executadas somente em SQLite; sem RLS; conciliação manual de operador testada, sem busca automática de evidências; sem isolamento provado em PostgreSQL; sem custos upstream homologados; sem teste de navegador/acessibilidade/carga; sem teste de containers. Saldo e preço atuais são controles locais de produto, não garantia contra cobrança inesperada de fornecedor. Painel de revendedor e subcontas de API implementados; sem administração global web, pagamentos reais, GPU ou geração de vídeos.
Nenhuma ausência absoluta de defeitos é afirmada. Nenhum serviço público é declarado online. Os servidores temporários dos testes foram encerrados.

## Evolução 0.2.0
34 testes backend aprovados. As 15 verificações HTTP foram reexecutadas com inicialização Alembic. Foram testados: upgrade repetido sem efeitos adicionais, schema migrado igual ao ORM, adoção legada com preservação de saldos, recusa de tabelas desconhecidas e drift, prontidão recusando revisão antiga, SQL PostgreSQL gerado offline, FKs SQLite ativas, devolução/consumo idempotentes, concorrência de conciliação, rollback de saldo quando auditoria falha e três respostas tardias do fornecedor incapazes de sobrescrever conciliação.
A compilação inicial da revisão 0001 encontrou mutação de coleção ao copiar constraints; corrigida para compilar DDL a partir de metadata congelado e retestada. Não há resultados PostgreSQL reais nesta etapa.
Frontend funcional não foi alterado; evidências de build/typecheck anteriores continuam válidas para essa fonte.

## Evolução 0.3.0
50 testes backend e 28 checks HTTP locais aprovados; Next.js build e TypeScript reexecutados. Novos cenários: gestão negada a clientes/chaves/subcontas, isolamento de revendedores, cotas sem criação de saldo principal, acréscimo de preço com vínculo à carteira, consumo concorrente do último saldo compartilhado, rate limit agregado, falta de tokens em qualquer carteira com rollback integral, suspensão principal/subconta, rotação de chaves, falha explícita devolvendo ambas as reservas, timeout conciliado uma vez, preservação de preços originais após mudança de margem, auditoria de ajustes e upgrade de 0.2.0 com reserva antiga conciliada. O smoke exercitou gestão pela rota proxy Next.js e chamadas de subconta por HTTP direto local. Sem interação real de navegador nem fornecedor externo.
