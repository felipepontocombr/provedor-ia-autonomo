# Relatório de validação — 14/10/2026 UTC

## Resultados executados

| Verificação | Resultado | Evidência |
|---|---|---|
| Backend FastAPI em SQLite | 17 aprovados; 1 aviso de depreciação do TestClient | backend-tests.txt e test-results.xml |
| Compilação Next.js | PASS | frontend-build.txt |
| TypeScript | PASS | frontend-typecheck.txt |
| Integração HTTP local frontend/backend | 15 checks aprovados | smoke-results.json |
| npm audit de dependências de produção | 0 vulnerabilidades conhecidas retornadas | npm-audit.json |
| PostgreSQL real | BLOQUEADO antes de executar a suíte | preparação do servidor falhou; não há JUnit PostgreSQL aprovado |
| Inferência em modelo real | NÃO EXECUTADA | nenhuma chave/modelo fornecido |
| GitHub remoto | REPOSITÓRIO PRIVADO ACESSÍVEL | proprietário criou o repositório; integração confirmou visibility=private e push=true; publicação inicial preparada |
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
Sem RLS/migrações de produção; sem conciliação automática de reservas incertas; sem isolamento provado em PostgreSQL; sem custos upstream homologados; sem teste de navegador/acessibilidade/carga; sem teste de containers. Saldo e preço atuais são controles locais de produto, não garantia contra cobrança inesperada de fornecedor. Sem painel administrativo web, pagamentos, subcontas/revendedores, GPU ou geração de vídeos.
Nenhuma ausência absoluta de defeitos é afirmada. Nenhum serviço público é declarado online. Os servidores temporários dos testes foram encerrados.
