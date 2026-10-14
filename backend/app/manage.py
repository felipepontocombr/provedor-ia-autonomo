"""Ferramentas locais de operador. Não há endpoint público de crédito/admin."""
import argparse, time, json
from sqlalchemy import select, update
from .config import Settings
from .db import Base, Tenant, User, Ledger, Reseller, Subaccount, database

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init-db')
    migration=sub.add_parser('migrate'); migration.add_argument('--adopt-legacy',action='store_true')
    sub.add_parser('migration-sql')
    sub.add_parser('pending-reservations')
    reconciliation=sub.add_parser('reconcile')
    reconciliation.add_argument('--request-id',required=True)
    reconciliation.add_argument('--decision',choices=['refund','charge'],required=True)
    reconciliation.add_argument('--actor',required=True)
    reconciliation.add_argument('--evidence-sha256',required=True)
    reconciliation.add_argument('--tokens-used',type=int,default=0)
    reseller=sub.add_parser('enable-reseller')
    reseller.add_argument('--email',required=True)
    reseller.add_argument('--markup-bps',type=int,default=0)
    credit = sub.add_parser('credit')
    credit.add_argument('--email', required=True)
    credit.add_argument('--microbrl', type=int, required=True)
    credit.add_argument('--tokens', type=int, required=True)
    credit.add_argument('--reason', required=True)
    args = parser.parse_args()
    s = Settings(); engine, Session = database(s.database_url)
    if args.command == 'migration-sql':
        from .migrate import postgres_sql
        print(postgres_sql()); return
    if args.command == 'migrate':
        from .migrate import upgrade
        try: print('Schema:',upgrade(s.database_url,args.adopt_legacy))
        except ValueError as error: parser.error(str(error))
        return
    if args.command in {'reconcile','pending-reservations'}:
        from .reconciliation import reconcile, pending, ReconciliationError
        try:
            result=pending(Session) if args.command=='pending-reservations' else reconcile(Session,args.request_id,args.decision,args.actor,args.evidence_sha256,args.tokens_used)
        except ReconciliationError as error: parser.error(str(error))
        print(json.dumps(result,ensure_ascii=False)); return
    if args.command == 'enable-reseller':
        if not 0<=args.markup_bps<=50000:parser.error('Margem fora do limite')
        with Session.begin() as db:
            u=db.scalar(select(User).where(User.email==args.email.lower()))
            if not u or db.get(Subaccount,u.tenant_id):parser.error('Conta principal não encontrada')
            role=db.get(Reseller,u.tenant_id)
            if role:role.markup_bps=args.markup_bps;role.enabled=1
            else:db.add(Reseller(tenant_id=u.tenant_id,markup_bps=args.markup_bps,enabled=1))
            db.add(Ledger(tenant_id=u.tenant_id,amount=0,reason='operator_enable_reseller:markup='+str(args.markup_bps),created=int(time.time())))
        print('Permissão local de revendedor registrada. Não comprova direitos contratuais de revenda.'); return
    if args.command == 'init-db':
        if s.environment == 'production': parser.error('Produção exige migrações revisadas; init-db é somente desenvolvimento')
        from .migrate import upgrade
        upgrade(s.database_url); print('Banco de desenvolvimento inicializado por migrações.')
    else:
        if args.microbrl < 0 or args.tokens < 0: parser.error('Valores negativos não permitidos')
        with Session.begin() as db:
            u = db.scalar(select(User).where(User.email == args.email.lower()))
            if not u: parser.error('Conta inexistente')
            if db.get(Subaccount,u.tenant_id):parser.error('Subconta usa limite autorizado; não recebe créditos independentes')
            db.execute(update(Tenant).where(Tenant.id == u.tenant_id).values(balance=Tenant.balance+args.microbrl, token_balance=Tenant.token_balance+args.tokens))
            db.add(Ledger(tenant_id=u.tenant_id, amount=args.microbrl, reason=args.reason[:128], created=int(time.time())))
        print('Crédito registrado. Não representa pagamento recebido.')
if __name__ == '__main__': main()
