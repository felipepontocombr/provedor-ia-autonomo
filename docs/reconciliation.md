# Operação de reservas e migrações — 0.2.0

## Migrações

O servidor não altera o banco ao iniciar. `init-db` e os scripts de desenvolvimento agora usam Alembic para bancos novos. Revisões:

- `0001_initial`: esquema congelado da versão 0.1.0.
- `0002_reconciliation`: tabela de auditoria com uma conciliação por solicitação e constraints financeiras.
- `0003_resellers`: revendedores, subcontas e carteira financiadora por solicitação; ver docs/resellers.md.

Upgrade explícito, no diretório backend e no ambiente correto:

```bash
python -m app.manage migrate
```

Banco já criado com 0.1.0 e sem alembic_version é recusado por padrão. Depois de fazer e verificar backup, o operador pode usar:

```bash
python -m app.manage migrate --adopt-legacy
```

O comando só adota bancos cujo conjunto de tabelas, tipos, colunas, índices, referências, PKs e CHECKs corresponda ao esquema legado reconhecido. Divergências exigem investigação. Nunca usar stamp manual para contornar a verificação. Os testes comprovaram preservação de saldos em SQLite. Concorrência de operadores executando migrações não foi homologada: parar workers e executar por um único operador. Não há downgrade automatizado destrutivo. Backup e restauração de produção ainda exigem validação própria; não assumir que DDL SQLite tenha todas as garantias transacionais do PostgreSQL.

`docs/postgres-migrations.sql` foi gerado no modo offline, sem conexão PostgreSQL. É código para revisão, **não evidência de execução PostgreSQL**. A prontidão HTTP recusa schema sem a revisão esperada.

## Conciliação

Estados pending e uncertain mantêm reserva de saldo e tokens. Não há liberação automática por idade. O operador precisa primeiro conferir dados de uso/faturamento do fornecedor e guardar essa evidência fora do repositório, em local com acesso controlado.

Listar solicitações sem resultado definitivo com pelo menos uma hora:

```bash
python -m app.manage pending-reservations
```

O comando mostra no máximo 100 registros antigos por chamada; não é um worker de processamento. Solicitações uncertain recentes também podem ser conciliadas diretamente quando há evidência conclusiva. Pending com menos de uma hora é recusado para proteger chamadas em execução.

Exemplo de devolução, **somente se a evidência confirmar que não houve consumo**:

```bash
python -m app.manage reconcile --request-id ID_DA_SOLICITACAO --decision refund --actor operador.local --evidence-sha256 HASH_SHA256_DA_EVIDENCIA
```

Exemplo de confirmação de consumo, com quantidade real verificada:

```bash
python -m app.manage reconcile --request-id ID_DA_SOLICITACAO --decision charge --tokens-used 120 --actor operador.local --evidence-sha256 HASH_SHA256_DA_EVIDENCIA
```

Não executar exemplos sem conferir os dados. O hash deve ser 64 caracteres hexadecimais minúsculos, calculado sobre a evidência real. Não inserir senhas, tokens, cookies, respostas privadas ou documentos do fornecedor nos argumentos ou no repositório. O código valida o formato, **não verifica a veracidade da evidência**.

Para subcontas, o vínculo de funding também libera saldo/tokens da carteira principal, usando valores originais. Refund devolve o preço fixo reservado e toda a cota reservada; charge mantém o preço fixo e devolve somente tokens não usados. Uso acima da reserva é recusado e requer investigação. Não há ajuste automático de preço ou conciliação com extrato externo implementada.

A atualização do estado, saldo, cota, lançamento financeiro e registro de auditoria ocorre na mesma transação. Repetição exata não aplica novo efeito. Mudança de decisão, operador, hash ou uso após conciliação é recusada. Uma resposta tardia do gateway também não pode reaplicar saldo/cota nem sobrescrever o estado conciliado.

## Acesso e limites

Ferramenta somente local, sem endpoint público de administração. Exige acesso operacional ao banco. O campo actor é identificador informado pelo operador, não identidade autenticada/assinada nem MFA; governança de acesso do sistema operacional e banco é responsabilidade do ambiente. RLS, RBAC administrativo, trilha externa imutável e conciliação automatizada com o fornecedor continuam pendentes. Credenciais de cliente não dão acesso a esta ferramenta pela API.

Referências: https://alembic.sqlalchemy.org/en/latest/offline.html e https://alembic.sqlalchemy.org/en/latest/api/autogenerate.html
