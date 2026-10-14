# Critérios por fase

| Fase | Estado comprovado | Aceitação restante |
|---|---|---|
| 0 — Estrutura | Código, decisões, plano, evidências e publicação privada confirmados | Base técnica entregue; evolução contínua |
| 1 — Gateway | API funcional com provedor simulado; contrato HTTP upstream testado com interceptação | Inferência real autorizada, catálogo e roteamento por custo/latência homologados |
| 2 — Autenticação/cotas | Cadastro/login/chaves, isolamento, livro financeiro, concorrência, migrações e conciliação local testados em SQLite | PostgreSQL executado, tokenização/preços específicos e conciliação integrada ao fornecedor |
| 3 — Frontend | Next.js compilado; site, login, chat, consumo, chaves e histórico com checks HTTP | Testes de navegador, acessibilidade, recuperação/verificação de e-mail e painel administrativo com RBAC/MFA; painel de revendedor básico já implementado |
| 4 — Pagamentos | Requisitos definidos; pagamentos desabilitados | Credenciais de sandbox, Pix/cartão, assinaturas, pré-pago, verificação de evento consultando API oficial, idempotência, estorno e suspensão |
| 5 — Revendedores | Papéis de cliente/revendedor/subconta, painel, carteira compartilhada e relatórios projetados testados em SQLite | PostgreSQL, cobrança real, MFA administrativo, login próprio de subconta, white-label e homologação comercial |
| 6 — Segurança/operação | Testes de abuso básicos; auditoria npm executada | Auditoria Python, backups/restauração, carga, observabilidade, alertas, LGPD e revisão independente |
| 7 — Domínio/homologação | Não implantado | Domínio informado, DNS/hosting autorizado, TLS, smoke público, pagamentos reais autorizados, checklist operacional |
| 8 — Modelos/vídeo | Adaptador compatível extensível | Modelo local real validado, licenças, capacidade, fila/GPU, orçamento de jobs e cancelamento |

## Próximas tarefas técnicas sem gasto contratado
1. Viabilizar PostgreSQL temporário em ambiente compatível e repetir suíte.
2. Homologar migrações existentes em PostgreSQL e adicionar backup/restauração; integrar evidências reais à conciliação.
3. Adicionar administração forte com MFA; papéis de revendedor/subconta já são validados no servidor.
4. Implementar preços por modelo e tokenizadores homologados, preservando bloqueio financeiro.
5. Integrar processador em sandbox, depois de confirmar conta e obter credenciais por mecanismo seguro.
6. Adicionar testes Playwright e carga em banco PostgreSQL isolado.

## Bloqueios externos
- GitHub: bloqueio de criação resolvido pelo proprietário; repositório privado felipepontocombr/provedor-ia-autonomo com acesso de gravação verificado. Publicação inicial verificada no commit 1bbf310; evolução pela mesma branch.
- Nenhuma chave de inferência fornecida; nenhum modelo local disponível.
- Nenhuma conta de pagamento/credenciais sandbox fornecidas.
- Domínio próprio mencionado, mas nome e acesso DNS não informados.
