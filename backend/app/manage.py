"""Ferramentas locais de operador. Não há endpoint público de crédito/admin."""
import argparse, time
from sqlalchemy import select, update
from .config import Settings
from .db import Base, Tenant, User, Ledger, database

def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('init-db')
    credit = sub.add_parser('credit')
    credit.add_argument('--email', required=True)
    credit.add_argument('--microbrl', type=int, required=True)
    credit.add_argument('--tokens', type=int, required=True)
    credit.add_argument('--reason', required=True)
    args = parser.parse_args()
    s = Settings(); engine, Session = database(s.database_url)
    if args.command == 'init-db':
        if s.environment == 'production': parser.error('Produção exige migrações revisadas; init-db é somente desenvolvimento')
        Base.metadata.create_all(engine); print('Banco de desenvolvimento inicializado.')
    else:
        if args.microbrl < 0 or args.tokens < 0: parser.error('Valores negativos não permitidos')
        with Session.begin() as db:
            u = db.scalar(select(User).where(User.email == args.email.lower()))
            if not u: parser.error('Conta inexistente')
            db.execute(update(Tenant).where(Tenant.id == u.tenant_id).values(balance=Tenant.balance+args.microbrl, token_balance=Tenant.token_balance+args.tokens))
            db.add(Ledger(tenant_id=u.tenant_id, amount=args.microbrl, reason=args.reason[:128], created=int(time.time())))
        print('Crédito registrado. Não representa pagamento recebido.')
if __name__ == '__main__': main()
